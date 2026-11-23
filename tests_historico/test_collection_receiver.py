"""PostgreSQL receipt semantics, independent persistence, HTTP and UNIQUE races."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import re
import threading
import time
import unittest
from unittest.mock import patch
import sqlalchemy as sa
from sqlalchemy.orm import Session
from app import create_app
from app.domain.enums import (PerfilUsuario, OperationalStatus, CollectionAttemptResult, CollectionProcessingStatus)
from app.domain.models import Usuario, ComputerCase, Laboratory, Collection, CollectionAttempt
from app.domain.collection_json import parse_report, MAX_UPLOAD_BYTES
from app.extensions import db
from app.repositories.collection_repository import CollectionRepository
from app.services.collection_service import CollectionService
from tests.test_collection_contract import fixture, raw, numeric_raw
from tests.test_service_order_structures import snapshot


class CollectionReceiverTestCase(unittest.TestCase):
    def setUp(self):
        self.app=create_app('testing',env_file=None)
        self.context=self.app.app_context(); self.context.push(); self.addCleanup(self.context.pop)
        if db.engine.dialect.name!='postgresql': self.skipTest('PostgreSQL is required for receipt JSONB and native UNIQUE races.')
        db.create_all(); self.addCleanup(self.cleanup)
        users=[Usuario(nome='Synthetic receiver '+str(i),email=f'receiver-{i}@example.invalid',senha_hash='unused',perfil=role,ativo=active)
            for i,(role,active) in enumerate(((PerfilUsuario.TECNICO,True),(PerfilUsuario.COORDENADOR,True),
                (PerfilUsuario.PROFESSOR,True),(PerfilUsuario.TECNICO,False)))]
        case=ComputerCase(asset_tag='0000123',manufacturer='Synthetic',model='Existing case',operational_status=OperationalStatus.FUNCIONAL_DESALOCADO)
        db.session.add_all([*users,case]); db.session.commit()
        self.users=[user.id for user in users]; self.case_id=case.id
        self.service=CollectionService(); self.observations=[]
        db.session.remove()

    def cleanup(self):
        directory=os.environ.get('VITTAL_STRUCTURE_EVIDENCE')
        if directory:
            (Path(directory)/(self._testMethodName+'.json')).write_text(json.dumps(self.observations,default=str,indent=2),encoding='utf-8')
        db.session.remove(); db.drop_all()

    def actor(self,index=0): return db.session.get(Usuario,self.users[index])
    def receive(self,value=None): return self.service.receive_report(raw(value or fixture()),self.actor())
    def counts(self):
        with Session(db.engine) as reader:
            return tuple(reader.scalar(sa.select(sa.func.count()).select_from(model)) for model in (Collection,CollectionAttempt))
    def row(self,identity):
        with Session(db.engine) as reader:
            row=reader.get(Collection,identity)
            return {column.key:deepcopy(getattr(row,column.key)) for column in sa.inspect(Collection).column_attrs}
    def assert_only_receipt_tables_changed(self,before):
        after=snapshot()
        for table in before:
            if table not in ('coleta','tentativa_coleta'): self.assertEqual(before[table],after[table],table)
    def client(self,index=0):
        from flask import g
        g.pop('_login_user',None); g.pop('csrf_token',None)
        client=self.app.test_client(); response=client.get('/auth/login')
        self.assertEqual(200,response.status_code)
        token=re.search(r'name="csrf_token"[^>]*value="([^"]+)"',response.get_data(as_text=True)).group(1)
        if index is not None:
            with client.session_transaction() as browser: browser['_user_id']=str(self.users[index]); browser['_fresh']=True
        g.pop('_login_user',None)
        return client,token
    def upload(self,client,token,value):
        return client.post('/collections/import',data={'csrf_token':token,'report':(io.BytesIO(raw(value).encode('utf-8')),'synthetic.json')})

    def test_r121_01_extreme_decimal_manual_trusted_http_attempts_and_recovery(self):
        before=snapshot()
        def assert_invalid(result,previous):
            self.assertFalse(result.is_valid); self.assertIsNone(result.collection_id)
            self.assertEqual(CollectionAttemptResult.INVALID,result.outcome)
            self.assertEqual('JSON_LIMIT',result.errors[0]['codigo'])
            self.assertEqual((previous[0],previous[1]+1),self.counts())
            with Session(db.engine) as reader:
                attempt=reader.get(CollectionAttempt,result.attempt_id)
                self.assertIsNone(attempt.reported_collection_id); self.assertIsNone(attempt.received_hash)
            self.assertTrue(db.session().is_active)
        for index,exponent in enumerate(('9999999999999999999999999999999','-9999999999999999999999999999999')):
            for trusted in (False,True):
                content=numeric_raw('1e'+exponent,'extreme-'+str(index)+'-'+str(trusted)); counts=self.counts()
                result=(self.service.receive_trusted_report(content) if trusted else self.service.receive_report(content,self.actor()))
                assert_invalid(result,counts)
                self.assertTrue(self.service.receive_report(numeric_raw('1.25','after-extreme-'+str(index)+'-'+str(trusted)),self.actor()).is_valid)
            client,token=self.client(); counts=self.counts()
            # Keep Flask's real error handling enabled to prove there is no 500.
            self.app.config['PROPAGATE_EXCEPTIONS']=False
            response=client.post('/collections/import',data={'csrf_token':token,
                'report':(io.BytesIO(numeric_raw('1e'+exponent).encode()),'synthetic.json')})
            self.assertEqual(400,response.status_code)
            self.assertNotIn(exponent,response.get_data(as_text=True))
            self.assertEqual((counts[0],counts[1]+1),self.counts())
            with Session(db.engine) as reader:
                last=reader.scalar(sa.select(CollectionAttempt).order_by(CollectionAttempt.id.desc()).limit(1))
                self.assertIsNone(last.collection_id); self.assertIsNone(last.reported_collection_id); self.assertIsNone(last.received_hash)
            self.assertTrue(self.service.receive_trusted_report(numeric_raw('1.25','after-http-'+str(index))).is_valid)
        self.assert_only_receipt_tables_changed(before)
        self.observations.append({'finding':'R121-01','both_signs_manual_trusted_http':True,
            'controlled_invalid_attempt_without_partial_identity':True,'session_recovery':True})

    def test_r121_02_initial_limits_and_jsonb_roundtrip_are_consistent(self):
        before=snapshot()
        cases=(('1e254',True),('1e255',False),('1e300',False),('1e-300',True),('1e-301',False),
            ('9'*255+'.0',True),('9'*256+'.0',False),('1.2500',True))
        for trusted in (False,True):
            for index,(token,accepted) in enumerate(cases):
                with self.subTest(trusted=trusted,token=token):
                    content=numeric_raw(token,'boundary-'+str(trusted)+'-'+str(index)); counts=self.counts()
                    result=(self.service.receive_trusted_report(content) if trusted else self.service.receive_report(content,self.actor()))
                    self.assertEqual(accepted,result.is_valid)
                    if accepted:
                        saved=self.row(result.collection_id); stored=self.service.repository.report_text(result.collection_id)
                        parsed=parse_report(stored); self.assertFalse(parsed.errors)
                        self.assertEqual(saved['content_hash'],parsed.digest)
                        replay=(self.service.receive_report(stored,self.actor()) if trusted else self.service.receive_trusted_report(stored))
                        self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome)
                        self.assertEqual(result.collection_id,replay.collection_id)
                        self.assertEqual(saved,self.row(result.collection_id))
                    else:
                        self.assertIsNone(result.collection_id); self.assertEqual('JSON_LIMIT',result.errors[0]['codigo'])
                        self.assertEqual((counts[0],counts[1]+1),self.counts())
                    self.observations.append({'finding':'R121-02','trusted':trusted,'case':index,
                        'accepted_on_first_entry':accepted,'roundtrip_same_hash_replay':accepted})
        self.assert_only_receipt_tables_changed(before)

    def test_r121_03_zero_hash_is_recomputable_from_jsonb_and_replays(self):
        before=snapshot()
        for trusted_first in (False,True):
            first_id=None
            for index,token in enumerate(('-0.0','0.0','0e3','-0e-300')):
                content=numeric_raw(token,'decimal-zero-'+str(trusted_first))
                result=(self.service.receive_trusted_report(content) if trusted_first else self.service.receive_report(content,self.actor()))
                self.assertTrue(result.is_valid)
                if first_id is None: first_id=result.collection_id
                self.assertEqual(first_id,result.collection_id)
                self.assertEqual(CollectionAttemptResult.RECEIVED if index==0 else CollectionAttemptResult.REPLAY,result.outcome)
                saved=self.row(first_id); stored=self.service.repository.report_text(first_id); parsed=parse_report(stored)
                self.assertFalse(parsed.errors); self.assertEqual(saved['content_hash'],parsed.digest)
                self.assertEqual(Decimal('0.0'),parsed.value['dados']['configuracao']['processador']['bogomips'])
                replay=(self.service.receive_report(stored,self.actor()) if trusted_first else self.service.receive_trusted_report(stored))
                self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome)
            integer=numeric_raw('-0','integer-zero-'+str(trusted_first))
            result=self.service.receive_report(integer,self.actor()); self.assertTrue(result.is_valid)
            stored=self.service.repository.report_text(result.collection_id)
            self.assertEqual(self.row(result.collection_id)['content_hash'],parse_report(stored).digest)
            self.assertEqual(CollectionAttemptResult.REPLAY,self.service.receive_trusted_report(stored).outcome)
            self.observations.append({'finding':'R121-03','trusted_first':trusted_first,
                'negative_decimal_zero_stable_with_jsonb':True,'integer_zero_preserved':True})
        self.assert_only_receipt_tables_changed(before)

    def test_valid_existing_and_unknown_asset_tags_have_receipts_without_other_effects(self):
        before=snapshot()
        for index,tag in enumerate(('0000123','0000999')):
            value=fixture(); value.update(id_coleta=f'valid-{index}',patrimonio=tag)
            result=self.receive(value)
            self.assertTrue(result.is_valid); self.assertEqual(CollectionAttemptResult.RECEIVED,result.outcome)
            saved=self.row(result.collection_id)
            self.assertEqual(tag,saved['asset_tag']); self.assertEqual(CollectionProcessingStatus.RECEIVED,saved['processing_status'])
            self.assertEqual(8,saved['cpu_cores']); self.assertEqual(16,saved['cpu_threads'])
            self.assertEqual(datetime(2026,11,15,13,tzinfo=timezone.utc),saved['collected_at'])
            self.assertNotEqual(saved['collected_at'],saved['received_at'])
            for field in ('computer_case_id','registration_request_id','processed_at','automatic_application','review_status',
                'association_status','reference_configuration_id','controlled_proposal','resulting_configuration_id'):
                self.assertIsNone(saved[field],field)
            self.assertEqual(value['coletado_em'],saved['report']['coletado_em'])
        self.assertEqual((2,2),self.counts()); self.assert_only_receipt_tables_changed(before)
        self.observations.append({'known_and_unknown_received':True,'no_inventory_or_processing_effects':True})

    def test_optional_history_and_unknown_sensor_values_roundtrip_without_inventory_effects(self):
        before=snapshot(); value=fixture('history')
        first=self.receive(value); self.assertTrue(first.is_valid)
        with Session(db.engine) as reader:
            saved=reader.get(Collection,first.collection_id)
            self.assertEqual(value,saved.report)
            self.assertIsNone(saved.processed_at); self.assertIsNone(saved.computer_case_id)
        original=self.row(first.collection_id)
        replay=self.service.receive_trusted_report(raw(value))
        self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome)
        self.assertEqual(original,self.row(first.collection_id))
        invalid=deepcopy(value); invalid['id_coleta']='invalid-mixed-history'
        invalid['dados']['telemetria']['placa_mae']['sensores_temperatura_celsius']={'synthetic::fan1':1200.125}
        rejected=self.receive(invalid); self.assertFalse(rejected.is_valid)
        self.assertIsNone(self.row(rejected.collection_id)['report'])
        self.assertTrue(db.session().is_active)
        following=fixture('history'); following['id_coleta']='after-mixed-history-rejection'
        self.assertTrue(self.receive(following).is_valid)
        self.assert_only_receipt_tables_changed(before)
        self.observations.append({'history_exact_roundtrip':True,'replay_preserved':True,
            'mixed_quantity_rejected_without_partial_report':True,'same_session_recovered':True})

    def test_secure_boot_unavailable_preserves_history_known_receipts_and_shared_entry_results(self):
        before=snapshot(); known=self.receive(fixture())
        original=self.row(known.collection_id)
        self.assertEqual('ATIVADO',original['secure_boot_state'].value)
        for trusted_first in (False,True):
            value=fixture('unavailable'); value['id_coleta']='unavailable-'+str(trusted_first)
            secure=value['dados']['configuracao']['sistema']['firmware']['secure_boot']
            secure['codigo_saida']=2
            def receive(payload,trusted):
                if trusted: return self.service.receive_trusted_report(raw(payload))
                return self.service.receive_report(raw(payload),self.actor())
            first=receive(value,trusted_first); replay=receive(value,not trusted_first)
            self.assertTrue(first.is_valid); self.assertEqual(first.errors,replay.errors)
            self.assertEqual(first.collection_id,replay.collection_id)
            self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome)
            with Session(db.engine) as reader:
                saved=reader.get(Collection,first.collection_id)
                self.assertIsNone(saved.secure_boot_state)
                self.assertEqual(secure,saved.report['dados']['configuracao']['sistema']['firmware']['secure_boot'])
                self.assertIsNone(saved.automatic_application); self.assertIsNone(saved.processed_at)
                self.assertIsNone(saved.computer_case_id)
            contradictory=deepcopy(value); contradictory['id_coleta']='contradiction-'+str(trusted_first)
            contradictory['dados']['configuracao']['sistema']['firmware']['secure_boot']['estado']='DESATIVADO'
            rejected=receive(contradictory,trusted_first)
            repeated=receive(contradictory,not trusted_first)
            self.assertFalse(rejected.is_valid); self.assertFalse(repeated.is_valid)
            self.assertEqual(rejected.errors,repeated.errors)
            self.assertIn('SECURE_BOOT_CONTRADICTION',[item['codigo'] for item in rejected.errors])
            self.assertIsNone(self.row(rejected.collection_id)['report'])
            following=fixture(); following['id_coleta']='known-off-'+str(trusted_first)
            following['dados']['configuracao']['sistema']['firmware']['secure_boot']['estado']='DESATIVADO'
            accepted=receive(following,trusted_first)
            self.assertEqual('DESATIVADO',self.row(accepted.collection_id)['secure_boot_state'].value)
            self.assertEqual(original,self.row(known.collection_id))
        self.assert_only_receipt_tables_changed(before)
        self.observations.append({'both_entries':True,'unavailability_and_context_preserved':True,
            'known_receipt_unchanged':True,'no_inventory_or_notification_effects':True,
            'contradictions_rejected_and_session_recovered':True})

    def test_exact_decimal_jsonb_roundtrip_occurrences_and_multiple_observations(self):
        text=raw(fixture()).replace('42.125','42.12345678901234567890123456789')
        result=self.service.receive_report(text,self.actor())
        stored=self.service.repository.report_text(result.collection_id)
        self.assertIn('42.12345678901234567890123456789',stored)
        value=parse_report(stored).value
        self.assertEqual(Decimal('42.12345678901234567890123456789'),value['dados']['telemetria']['processador']['sensores_temperatura_celsius']['synthetic-core0'])
        disks=value['dados']['configuracao']['armazenamento']['dispositivos']
        self.assertEqual(2,len(disks)); self.assertEqual(disks[0],disks[1])
        ram=value['dados']['configuracao']['memoria']['modulos']; self.assertEqual(2,len(ram)); self.assertEqual(ram[0],ram[1])
        observations=value['dados']['telemetria']['armazenamento']['dispositivos']
        self.assertEqual([1,0,0],[item['dispositivo_indice'] for item in observations])
        self.assertEqual(Decimal('45.375'),observations[0]['smart']['temperatura_celsius'])
        self.assertEqual(Decimal('30.125'),observations[1]['smart']['temperatura_celsius'])
        self.assertEqual(130,observations[2]['smart']['nvme']['percentage_used'])
        self.assertEqual(10000000000000000000,observations[2]['smart']['nvme']['data_units_read'])
        self.assertEqual('4M',value['dados']['testes']['armazenamento']['teste_leitura']['bloco_original'])
        self.assertEqual(parse_report(text).digest,parse_report(stored).digest)

    def test_replay_presentation_and_conflict_preserve_first_report_and_projection(self):
        value=fixture(); first=self.receive(value); original=self.row(first.collection_id)
        reordered=json.dumps(value,sort_keys=True,separators=(',',':'))
        replay=self.service.receive_report(reordered,self.actor())
        self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome); self.assertEqual(first.collection_id,replay.collection_id)
        changed=deepcopy(value); changed['dados']['configuracao']['processador']['modelo']='Different-0002'
        conflict=self.receive(changed)
        self.assertEqual(CollectionAttemptResult.CONFLICT,conflict.outcome); self.assertFalse(conflict.is_valid)
        self.assertEqual(original,self.row(first.collection_id)); self.assertEqual((1,3),self.counts())
        with Session(db.engine) as reader:
            attempts=list(reader.scalars(sa.select(CollectionAttempt).order_by(CollectionAttempt.id)))
            self.assertEqual([CollectionAttemptResult.RECEIVED,CollectionAttemptResult.REPLAY,CollectionAttemptResult.CONFLICT],[row.result for row in attempts])
            self.assertNotEqual(attempts[0].received_hash,attempts[2].received_hash)

    def test_identifiable_invalid_minimum_receipt_unidentified_only_attempt_and_safe_errors(self):
        before=snapshot(); value=fixture(); value['dados']['configuracao']['processador']['modelo']=None
        result=self.receive(value)
        self.assertFalse(result.is_valid); self.assertEqual(CollectionAttemptResult.INVALID,result.outcome)
        saved=self.row(result.collection_id)
        for field in ('report','asset_tag','format_version','collected_at','origin','profile','comparison_version','controlled_signature','cpu_cores','kernel_version'):
            self.assertIsNone(saved[field],field)
        self.assertTrue(saved['validation_errors']); self.assertEqual(CollectionProcessingStatus.RECEIVED,saved['processing_status'])
        replay=self.receive(value); self.assertFalse(replay.is_valid); self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome)
        unknown=fixture(); del unknown['id_coleta']; unknown['unsafe-secret-key']='synthetic-sensitive-value'
        invalid=self.receive(unknown)
        self.assertIsNone(invalid.collection_id); self.assertNotIn('synthetic-sensitive-value',raw(invalid.errors))
        self.assertNotIn('unsafe-secret-key',raw(invalid.errors))
        malformed=self.service.receive_report('{"id_coleta":"duplicate","id_coleta":"ambiguous"}',self.actor())
        self.assertIsNone(malformed.collection_id)
        with Session(db.engine) as reader:
            attempt=reader.get(CollectionAttempt,malformed.attempt_id)
            self.assertIsNone(attempt.reported_collection_id); self.assertIsNone(attempt.received_hash)
        self.assertEqual((1,4),self.counts()); self.assert_only_receipt_tables_changed(before)

    def test_invalid_comparators_reject_all_without_partial_observed_projection(self):
        for counter,(group,key) in enumerate((('processador','modelo'),('placa_mae','fabricante'))):
            value=fixture(); value['id_coleta']='bad-group-'+str(counter)
            del value['dados']['configuracao'][group][key]
            result=self.receive(value); saved=self.row(result.collection_id)
            self.assertFalse(result.is_valid); self.assertIsNone(saved['report']); self.assertIsNone(saved['cpu_threads'])
            self.assertIsNone(saved['secure_boot_state']); self.assertIsNone(saved['processed_at'])
        value=fixture(); value.update(id_coleta='bad-time',coletado_em='2099-01-01T00:00:00Z')
        result=self.receive(value); self.assertFalse(result.is_valid); self.assertIsNone(self.row(result.collection_id)['processed_at'])

    def test_rollback_after_receipt_insert_and_attempt_flush_then_same_session_recovers(self):
        for stage in ('receipt','attempt'):
            value=fixture('minimal'); value['id_coleta']='rollback-'+stage
            before=snapshot()
            method='reserve_first' if stage=='receipt' else 'flush'
            original=getattr(self.service.repository,method)
            def fail(*args,**kwargs): original(*args,**kwargs); raise RuntimeError('Synthetic receipt stage failure')
            with patch.object(self.service.repository,method,side_effect=fail):
                with self.assertRaisesRegex(RuntimeError,'stage failure'): self.receive(value)
            self.assertEqual(before,snapshot()); self.assertTrue(db.session().is_active)
            self.assertTrue(self.receive(value).is_valid)

    def test_manual_and_trusted_entries_share_receiver_without_fake_actor(self):
        value=fixture('minimal'); before=snapshot()
        with self.assertRaises(PermissionError): self.service.receive_report(raw(value),None)
        self.assertEqual(before,snapshot())
        result=self.service.receive_trusted_report(raw(value)); self.assertTrue(result.is_valid)
        self.assert_only_receipt_tables_changed(before)
        for index in (1,2,3):
            with self.assertRaises(PermissionError): self.service.receive_report(raw(value),self.actor(index))

        # A transport adapter must reuse validation and idempotence, never select
        # another contract or create an actor to represent the producer.
        for trusted_first in (False,True):
            for valid in (False,True):
                payload=fixture('minimal')
                payload['id_coleta']=f'entry-parity-{trusted_first}-{valid}'
                if not valid: payload['dados']['configuracao']['processador']['modelo']=None
                def receive(trusted):
                    if trusted: return self.service.receive_trusted_report(raw(payload))
                    return self.service.receive_report(raw(payload),self.actor())
                first=receive(trusted_first); saved=self.row(first.collection_id)
                replay=receive(not trusted_first)
                self.assertEqual(valid,first.is_valid); self.assertEqual(valid,replay.is_valid)
                self.assertEqual(first.collection_id,replay.collection_id)
                self.assertEqual(first.errors,replay.errors)
                self.assertEqual(CollectionAttemptResult.REPLAY,replay.outcome)
                self.assertEqual(saved,self.row(first.collection_id))
                with Session(db.engine) as reader:
                    attempts=list(reader.scalars(sa.select(CollectionAttempt).where(
                        CollectionAttempt.collection_id==first.collection_id).order_by(CollectionAttempt.id)))
                    self.assertEqual(2,len(attempts))
                    self.assertEqual(parse_report(raw(payload)).digest,attempts[0].received_hash)
                    self.assertEqual(attempts[0].received_hash,attempts[1].received_hash)
                self.observations.append({'trusted_first':trusted_first,'valid':valid,
                    'shared_validation_hash_and_replay':True})
        self.assert_only_receipt_tables_changed(before)

    def test_pending_caller_work_is_preserved_before_both_entries_and_explicit_decision(self):
        counter=0
        for entry in ('manual','trusted'):
            for pending in ('bulk_save_objects','bulk_insert_mappings','bulk_update_mappings','new','dirty','flushed','deleted','explicit'):
                for decision in ('commit','rollback'):
                    with self.subTest(entry=entry,pending=pending,decision=decision):
                        counter+=1
                        owned=Laboratory(code='owner-'+str(counter),name='Before',pavilion='Synthetic')
                        db.session.add(owned); db.session.commit(); owned_id=owned.id
                        actor=self.actor(); marker='receipt-owner-'+str(counter)
                        value=fixture('minimal'); value['id_coleta']='guard-'+str(counter); payload=raw(value)
                        session=db.session()
                        values=dict(code='insert-'+str(counter),name=marker,pavilion='Synthetic',active=True)
                        if pending=='bulk_save_objects': session.bulk_save_objects([Laboratory(**values)])
                        elif pending=='bulk_insert_mappings': session.bulk_insert_mappings(Laboratory,[values])
                        elif pending=='bulk_update_mappings': session.bulk_update_mappings(Laboratory,[{'id':owned_id,'name':marker}])
                        elif pending=='new': session.add(Laboratory(**values))
                        elif pending in ('dirty','flushed'):
                            owned.name=marker
                            if pending=='flushed': session.flush()
                        elif pending=='deleted': session.delete(owned)
                        else: session.rollback(); session.begin()
                        transaction=session.get_transaction(); expired=set(sa.inspect(actor).expired_attributes); counts=self.counts()
                        with patch.object(session,'flush',side_effect=AssertionError('Caller flush')), \
                             patch.object(session,'commit',side_effect=AssertionError('Caller commit')), \
                             patch.object(session,'rollback',side_effect=AssertionError('Caller rollback')):
                            with self.assertRaisesRegex(ValueError,'pending Session work'):
                                if entry=='manual': self.service.receive_report(payload,actor)
                                else: self.service.receive_trusted_report(payload)
                        self.assertIs(transaction,session.get_transaction()); self.assertEqual(expired,set(sa.inspect(actor).expired_attributes))
                        self.assertEqual(counts,self.counts())
                        getattr(session,decision)()
                        with Session(db.engine) as reader:
                            current=reader.get(Laboratory,owned_id)
                            if pending=='deleted' and decision=='commit': self.assertIsNone(current)
                            else: self.assertEqual(marker if pending in ('bulk_update_mappings','dirty','flushed') and decision=='commit' else 'Before',current.name)
                            inserted=reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.code==values['code']))
                            self.assertEqual(int(pending in ('bulk_save_objects','bulk_insert_mappings','new') and decision=='commit'),inserted)
                        self.assertTrue(self.service.receive_report(payload,self.actor()).is_valid)

    def test_http_upload_validation_roles_csrf_no_asset_override_and_receipt_queries(self):
        client,token=self.client()
        self.assertEqual(200,client.get('/collections/import').status_code)
        form=client.get('/collections/import').get_data(as_text=True)
        self.assertNotIn('name="patrimonio"',form); self.assertNotIn('<textarea',form)
        before=snapshot()
        self.assertEqual(400,client.post('/collections/import',data={'report':(io.BytesIO(raw(fixture()).encode()),'synthetic.json')}).status_code)
        self.assertEqual(before,snapshot())
        self.assertEqual(400,client.post('/collections/import',data={'csrf_token':token,'patrimonio':'FORGED',
            'report':(io.BytesIO(raw(fixture()).encode()),'synthetic.json')}).status_code)
        self.assertEqual(before,snapshot())
        response=self.upload(client,token,fixture()); self.assertEqual(302,response.status_code)
        page=client.get(response.headers['Location']); self.assertEqual(200,page.status_code)
        self.assertIn('RECEBIDA',page.get_data(as_text=True))
        self.assertIn('Received does not mean processed, registered or approved.',client.get('/collections').get_data(as_text=True))
        bad=fixture(); bad['dados']['configuracao']['processador']['modelo']='different'
        self.assertEqual(409,self.upload(client,token,bad).status_code)
        for index,expected in ((1,403),(2,403),(3,302),(None,302)):
            unauthorized,csrf=self.client(index); current=snapshot()
            for path in ('/collections','/collections/import','/collections/1'):
                self.assertEqual(expected,unauthorized.get(path).status_code)
            response=self.upload(unauthorized,csrf,fixture())
            self.assertEqual(expected,response.status_code)
            if expected==302: self.assertIn('/auth/login',response.headers['Location'])
            self.assertEqual(current,snapshot())
            self.observations.append({'actor_index':index,'expected_http_status':expected,
                'list_import_detail_and_post_checked':True,'no_persistence_effects':True})

    def test_http_malformed_empty_oversize_and_xss_are_controlled(self):
        client,token=self.client()
        for content in (b'',b'{broken',b'\xff'):
            response=client.post('/collections/import',data={'csrf_token':token,'report':(io.BytesIO(content),'synthetic.json')})
            self.assertEqual(400,response.status_code)
        self.assertEqual((0,3),self.counts())
        counts=self.counts()
        response=client.post('/collections/import',data={'csrf_token':token,'report':(io.BytesIO(b' '* (MAX_UPLOAD_BYTES+131072)),'large.json')})
        self.assertEqual(413,response.status_code); self.assertEqual(counts,self.counts())
        response=client.post('/collections/import',data={'csrf_token':token,'report':(io.BytesIO(b' '*(MAX_UPLOAD_BYTES+1)),'large.json')})
        self.assertEqual(400,response.status_code)
        value=fixture('minimal'); value['dados']['configuracao']['processador']['modelo']='<script>synthetic()</script>'
        response=self.upload(client,token,value)
        self.assertEqual(302,response.status_code)
        html=client.get(response.headers['Location']).get_data(as_text=True)
        self.assertNotIn('<script>synthetic()',html); self.assertIn('&lt;script&gt;',html)

    def test_unique_receipts_wait_for_same_id_and_preserve_first_on_conflict(self):
        for different in (False,True):
            with self.subTest(different=different):
                value=fixture('minimal'); value['id_coleta']='race-'+str(different)
                first_raw=raw(value); second=deepcopy(value)
                if different: second['dados']['configuracao']['processador']['modelo']='Different'
                second_raw=raw(second); actor_id=self.users[0]
                db.session.remove()
                inserted=threading.Event(); arriving=threading.Event(); release=threading.Event(); pids=[]; results=[]; failures=[]
                engine=db.engine
                def worker(first):
                    try:
                        with self.app.app_context():
                            service=CollectionService(); reserve=service.repository.reserve_first
                            def synchronized(*args,**kwargs):
                                if first:
                                    result=reserve(*args,**kwargs); inserted.set()
                                    if not release.wait(12): raise AssertionError('No UNIQUE-wait release')
                                    return result
                                if not inserted.wait(12): raise AssertionError('First receipt did not arrive')
                                connection=db.session.connection()
                                pids.append(connection.exec_driver_sql('SELECT pg_backend_pid()').scalar_one())
                                connection.exec_driver_sql("SET LOCAL lock_timeout = '12s'")
                                arriving.set()
                                return reserve(*args,**kwargs)
                            with patch.object(service.repository,'reserve_first',side_effect=synchronized):
                                outcome=service.receive_report(first_raw if first else second_raw,db.session.get(Usuario,actor_id))
                            results.append(outcome.outcome.value); db.session.remove()
                    except BaseException as error:
                        failures.append(repr(error)); release.set(); inserted.set(); arriving.set()
                threads=[threading.Thread(target=worker,args=(first,)) for first in (True,False)]
                for thread in threads: thread.start()
                lock_observed=False
                try:
                    self.assertTrue(arriving.wait(12)); self.assertTrue(pids)
                    with engine.connect().execution_options(isolation_level='AUTOCOMMIT') as monitor:
                        deadline=time.monotonic()+8
                        tick=threading.Event()
                        while time.monotonic()<deadline:
                            if monitor.scalar(sa.text('SELECT wait_event_type FROM pg_stat_activity WHERE pid=:pid'),{'pid':pids[0]})=='Lock':
                                lock_observed=True; break
                            tick.wait(0.005)
                finally:
                    release.set()
                    for thread in threads: thread.join(15)
                self.assertFalse(any(thread.is_alive() for thread in threads)); self.assertEqual([],failures)
                self.assertTrue(lock_observed)
                self.assertCountEqual(['RECEBIDA','CONFLITO' if different else 'REENVIO'],results)
                with Session(engine) as reader:
                    rows=list(reader.scalars(sa.select(Collection).where(Collection.external_collection_id==value['id_coleta'])))
                    self.assertEqual(1,len(rows)); self.assertEqual(parse_report(first_raw).digest,rows[0].content_hash)
                    self.assertEqual('Model-0001-T',rows[0].report['dados']['configuracao']['processador']['modelo'])
                    self.assertEqual(2,reader.scalar(sa.select(sa.func.count()).select_from(CollectionAttempt).where(CollectionAttempt.collection_id==rows[0].id)))
                self.observations.append({'different_content':different,'postgres_unique_lock_observed':lock_observed,'outcomes':results})
