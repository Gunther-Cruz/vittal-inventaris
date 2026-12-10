"""PostgreSQL persistence contracts for the inactive 10.3/10.4 structures."""
from copy import deepcopy
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import unittest
import warnings

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError, SAWarning
from sqlalchemy.orm import Session, configure_mappers

from app import create_app
from app.domain.enums import (
    CollectionOrigin, CollectionProfile, CollectionProcessingStatus, CollectionReviewStatus,
    CollectionAssociationStatus, CollectionAttemptResult, RegistrationStatus, OperationalStatus, PerfilUsuario,
)
from app.domain.models import Collection, CollectionAttempt, RegistrationRequest, CaseConfiguration, ComputerCase, Usuario
from app.extensions import db


NEW_MODELS=(Collection, CollectionAttempt, RegistrationRequest, CaseConfiguration)
STAMP=datetime(2026,11,12,12,tzinfo=timezone.utc)
MODULE={'slot':'DIMM','fabricante':'Synthetic','modelo':'RAM','capacidade_bytes':8589934592,'frequencia_hz':2400000000}
DISK={'fabricante':'Synthetic','modelo':'Disk','tipo':'SSD','capacidade_bytes':256000000000,'firmware':'1.2'}


class CollectionStructuresTestCase(unittest.TestCase):
    def setUp(self):
        self.app=create_app('testing')
        self.context=self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name!='postgresql':
            self.skipTest('JSONB, composite references and partial uniqueness require dedicated PostgreSQL.')
        with warnings.catch_warnings():
            warnings.simplefilter('error',SAWarning)
            configure_mappers()
            db.create_all()
        self.addCleanup(self._cleanup)
        user=Usuario(nome='Synthetic actor',email='structure@example.invalid',senha_hash='unused',
                     perfil=PerfilUsuario.TECNICO,ativo=True)
        cases=[ComputerCase(asset_tag=tag,manufacturer='Synthetic',model='Legacy',
                            operational_status=OperationalStatus.FUNCIONAL_DESALOCADO) for tag in ('00001','00002')]
        db.session.add_all([user,*cases])
        db.session.commit()
        self.user_id=user.id
        self.case_ids=[item.id for item in cases]
        self.tags=[item.asset_tag for item in cases]
        self.sequence=0
        self.observations=[]

    def _cleanup(self):
        directory=os.environ.get('VITTAL_STRUCTURE_EVIDENCE')
        if directory:
            (Path(directory)/(self._testMethodName+'.json')).write_text(json.dumps(self.observations,indent=2,default=str),encoding='utf-8')
        db.session.remove()
        db.drop_all()

    def collection(self,index=0,known=True,**changes):
        self.sequence+=1
        values=dict(external_collection_id=f'fixture-{self.sequence}',content_hash='a'*64,asset_tag=self.tags[index],
                    format_version=1,collected_at=STAMP,received_at=STAMP,origin=CollectionOrigin.AGENT,
                    profile=CollectionProfile.PASSIVE,is_valid=True,processing_status=CollectionProcessingStatus.RECEIVED,
                    report={'fixture':True},comparison_version=1,controlled_signature='b'*64,
                    computer_case_id=self.case_ids[index] if known else None)
        values.update(changes)
        result=Collection(**values)
        db.session.add(result)
        db.session.commit()
        return result

    def configuration(self,source,index=0,number=1):
        # Since revision 45e6c97bf2a3 a version reads its RAM occurrences from the
        # origin receipt; the fixture places them in that report.
        source.report={'fixture':True,'dados':{'configuracao':{'memoria':{'modulos':[deepcopy(MODULE),deepcopy(MODULE)]}}}}
        db.session.add(source)
        result=CaseConfiguration(computer_case_id=self.case_ids[index],version_number=number,
            source_collection_id=source.id,confirmed_by_id=self.user_id,confirmed_at=STAMP,
            cpu_manufacturer='Synthetic',cpu_model='CPU-1',motherboard_manufacturer='Synthetic',motherboard_model='Board-1',
            bios_manufacturer='Synthetic',bios_version='1.20',bios_date=date(2024,1,2),os_identifier='synthetic-linux',os_version='1',
            storage_devices=[deepcopy(DISK),deepcopy(DISK)],ram_total_capacity_bytes=2*MODULE['capacidade_bytes'],
            cpu_anchor_collection_id=source.id,motherboard_anchor_collection_id=source.id)
        db.session.add(result)
        db.session.commit()
        return result

    def request(self,base,index=0):
        result=RegistrationRequest(asset_tag=self.tags[index],base_collection_id=base.id,
                                   status=RegistrationStatus.PENDING,created_at=STAMP)
        db.session.add(result)
        db.session.commit()
        return result

    def snapshot(self):
        with db.engine.connect() as reader:
            return {model.__tablename__:[dict(row) for row in reader.execute(sa.select(model.__table__).order_by(model.__table__.c.id)).mappings()]
                    for model in NEW_MODELS}

    def reject(self,statement,parameters,code,constraint=None):
        before=self.snapshot()
        session=db.session()
        with self.assertRaises(IntegrityError) as caught:
            session.execute(sa.text(statement),parameters)
            session.commit()
        actual=caught.exception.orig
        self.assertEqual(code,actual.pgcode)
        if constraint:
            self.assertEqual(constraint,actual.diag.constraint_name)
        session.rollback()
        self.assertIs(session,db.session())
        self.assertEqual(before,self.snapshot())
        receipt=CollectionAttempt(received_at=STAMP,result=CollectionAttemptResult.RECEIVED)
        session.add(receipt)
        session.commit()
        with Session(db.engine) as reader:
            self.assertIsNotNone(reader.get(CollectionAttempt,receipt.id))
        self.observations.append({'sqlstate':actual.pgcode,'constraint':actual.diag.constraint_name,
                                  'before':before,'failed_write_rolled_back':True,'session_recovered':True})

    def test_mapper_contract_and_native_postgresql_types(self):
        # CaseConfiguration lost its RAM array in 45e6c97bf2a3 and gained the RAM summary in b3e8d41c7a20.
        self.assertEqual([45,7,9,21],[len(model.__table__.columns) for model in NEW_MODELS])
        for model in NEW_MODELS:
            for column in model.__table__.columns:
                if isinstance(column.type,sa.Enum):
                    self.assertFalse(column.type.native_enum)
                if column.name in ('ram','discos','relatorio'):
                    self.assertEqual('JSONB',str(column.type.compile(dialect=db.engine.dialect)))
        with warnings.catch_warnings():
            warnings.simplefilter('error',SAWarning)
            configure_mappers()
        self.assertTrue(CaseConfiguration.source_collection.property.viewonly)
        self.assertTrue(Collection.reference_configuration.property.viewonly)

    def test_invalid_identifiable_collection_and_attempt_persist(self):
        invalid=self.collection(known=False,asset_tag=None,format_version=None,collected_at=None,origin=None,profile=None,
            is_valid=False,report=None,comparison_version=None,controlled_signature=None,
            validation_errors=[{'campo':'fixture','codigo':'INVALID','mensagem':'Synthetic'}])
        receipt=CollectionAttempt(received_at=STAMP,result=CollectionAttemptResult.INVALID,collection_id=invalid.id,
                                  errors=[{'codigo':'INVALID'}])
        db.session.add(receipt)
        db.session.commit()
        with Session(db.engine) as reader:
            self.assertFalse(reader.get(Collection,invalid.id).is_valid)
            self.assertEqual(CollectionAttemptResult.INVALID,reader.get(CollectionAttempt,receipt.id).result)

    def test_configuration_jsonb_preserves_duplicate_occurrences(self):
        source=self.collection()
        configuration=self.configuration(source)
        with Session(db.engine) as reader:
            actual=reader.get(CaseConfiguration,configuration.id)
            self.assertEqual([MODULE,MODULE],actual.memory_modules)
            self.assertEqual([DISK,DISK],actual.storage_devices)
            self.assertEqual(source.id,actual.source_collection.id)
            self.assertEqual(source.id,actual.cpu_anchor_collection.id)
            self.assertEqual(source.id,actual.motherboard_anchor_collection.id)
            self.observations.append({'memory':actual.memory_modules,'storage':actual.storage_devices,'multiplicity_preserved':True})

    def test_registration_cycle_is_staged_without_extra_relationship_writers(self):
        base=self.collection(known=False)
        request=self.request(base)
        base.registration_request_id=request.id
        base.processing_status=CollectionProcessingStatus.REGISTRATION_BASE
        db.session.commit()
        request.status=RegistrationStatus.APPROVED
        request.decided_by_id=self.user_id
        request.decided_at=STAMP
        request.created_computer_case_id=self.case_ids[0]
        base.computer_case_id=self.case_ids[0]
        db.session.commit()
        configuration=self.configuration(base)
        base.processing_status=CollectionProcessingStatus.PROCESSED
        base.processed_at=STAMP
        base.automatic_application={'versao':1,'eventos':[]}
        db.session.commit()
        with Session(db.engine) as reader:
            actual=reader.get(Collection,base.id)
            self.assertEqual(request.id,actual.registration_request.id)
            self.assertEqual(base.id,reader.get(RegistrationRequest,request.id).base_collection.id)
            self.assertEqual(configuration.id,reader.get(ComputerCase,self.case_ids[0]).configurations[0].id)

    def test_external_id_is_unique_at_the_database(self):
        collection=self.collection()
        columns=', '.join(column.name for column in Collection.__table__.columns if column.name!='id')
        self.reject(f'INSERT INTO coleta ({columns}) SELECT {columns} FROM coleta WHERE id=:id',{'id':collection.id},
                    '23505','uq_coleta_external_id')

    def test_only_one_pending_episode_per_tag(self):
        first=self.collection()
        second=self.collection()
        self.request(first)
        self.reject("INSERT INTO solicitacao_cadastro (patrimonio,coleta_base_id,estado,criada_em) VALUES (:tag,:base,'PENDENTE',:stamp)",
                    {'tag':self.tags[0],'base':second.id,'stamp':STAMP},'23505','uq_solicitacao_pending_tag')

    def test_closed_episodes_may_reuse_tag_but_never_base(self):
        first=self.collection()
        request=self.request(first)
        request.status=RegistrationStatus.REJECTED
        request.decided_by_id=self.user_id
        request.decided_at=STAMP
        request.decision_reason='Synthetic rejection'
        db.session.commit()
        self.request(self.collection())
        self.reject("INSERT INTO solicitacao_cadastro (patrimonio,coleta_base_id,estado,criada_em,decidido_por_id,decidido_em,motivo_decisao) VALUES (:tag,:base,'RECUSADA',:stamp,:actor,:stamp,'Reason')",
            {'tag':self.tags[0],'base':first.id,'stamp':STAMP,'actor':self.user_id},'23505','uq_solicitacao_base')

    def test_composite_tag_foreign_keys_reject_other_assets(self):
        collection=self.collection()
        self.reject('UPDATE coleta SET id_gabinete=:case WHERE id=:id',{'case':self.case_ids[1],'id':collection.id},'23503','fk_coleta_case_tag')
        self.reject("INSERT INTO solicitacao_cadastro (patrimonio,coleta_base_id,estado,criada_em) VALUES (:tag,:base,'PENDENTE',:stamp)",
                    {'tag':self.tags[1],'base':collection.id,'stamp':STAMP},'23503','fk_solicitacao_base_tag')
        request=self.request(collection)
        self.reject("UPDATE solicitacao_cadastro SET estado='APROVADA',decidido_por_id=:actor,decidido_em=:stamp,gabinete_criado_id=:case WHERE id=:id",
                    {'actor':self.user_id,'stamp':STAMP,'case':self.case_ids[1],'id':request.id},'23503','fk_solicitacao_created_case_tag')

    def test_registration_decision_requires_all_fields(self):
        request=self.request(self.collection())
        self.reject("UPDATE solicitacao_cadastro SET estado='APROVADA' WHERE id=:id",{'id':request.id},'23514','ck_solicitacao_decision_fields')
        self.reject("UPDATE solicitacao_cadastro SET estado='RECUSADA',decidido_por_id=:actor,decidido_em=:stamp,motivo_decisao=' ' WHERE id=:id",
                    {'actor':self.user_id,'stamp':STAMP,'id':request.id},'23514','ck_solicitacao_decision_fields')

    def test_configuration_source_and_anchors_must_belong_to_same_case(self):
        configuration=self.configuration(self.collection())
        other=self.collection(index=1)
        for column,role in (('coleta_origem_id','source'),('cpu_coleta_base_id','cpu_anchor'),('placa_coleta_base_id','board_anchor')):
            self.reject(f'UPDATE configuracao_gabinete SET {column}=:other WHERE id=:id',
                        {'other':other.id,'id':configuration.id},'23503','fk_config_'+role+'_case')

    def test_configuration_sequence_and_source_are_unique(self):
        configuration=self.configuration(self.collection())
        self.reject('UPDATE configuracao_gabinete SET numero=0 WHERE id=:id',{'id':configuration.id},'23514','ck_config_positive_number')
        other=self.collection()
        columns=[column.name for column in CaseConfiguration.__table__.columns if column.name!='id']
        select_values=', '.join(':source' if column=='coleta_origem_id' else column for column in columns)
        self.reject(f'INSERT INTO configuracao_gabinete ({", ".join(columns)}) SELECT {select_values} FROM configuracao_gabinete WHERE id=:id',
                    {'source':other.id,'id':configuration.id},'23505','uq_config_case_number')
        select_values=', '.join('numero+1' if column=='numero' else column for column in columns)
        self.reject(f'INSERT INTO configuracao_gabinete ({", ".join(columns)}) SELECT {select_values} FROM configuracao_gabinete WHERE id=:id',
                    {'id':configuration.id},'23505','uq_config_source')

    def test_jsonb_shapes_and_nonempty_configuration_arrays(self):
        collection=self.collection()
        configuration=self.configuration(collection)
        for value in ('[]','null'):
            self.reject('UPDATE coleta SET relatorio=CAST(:value AS jsonb) WHERE id=:id',{'value':value,'id':collection.id},'23514','ck_coleta_relatorio_object')
        # The RAM array column and its check left the table in 45e6c97bf2a3.
        for column,value,constraint in (('discos','{}','ck_config_storage_array'),):
            self.reject(f'UPDATE configuracao_gabinete SET {column}=CAST(:value AS jsonb) WHERE id=:id',
                        {'value':value,'id':configuration.id},'23514',constraint)
        self.reject('UPDATE coleta SET aplicacao_automatica=CAST(:value AS jsonb),processada_em=:stamp,processamento=\'PROCESSADA\' WHERE id=:id',
                    {'value':'{"versao":1,"eventos":{}}','stamp':STAMP,'id':collection.id},'23514','ck_coleta_aplicacao_automatica_events')

    def test_processing_validity_enum_and_positive_projections(self):
        collection=self.collection()
        for sql,constraint in (("origem='UNKNOWN'",'ck_coleta_origem'),('cpu_nucleos=0','ck_coleta_positive_projections'),
                               ("processamento='BASE_CADASTRO'",'ck_coleta_processing_fields'),
                               ('relatorio=NULL','ck_coleta_valid_envelope')):
            self.reject('UPDATE coleta SET '+sql+' WHERE id=:id',{'id':collection.id},'23514',constraint)
        invalid=self.collection(known=False,asset_tag=None,format_version=None,collected_at=None,origin=None,profile=None,
            is_valid=False,report=None,comparison_version=None,controlled_signature=None,validation_errors=[{'codigo':'INVALID'}])
        self.reject("UPDATE coleta SET erros_validacao='[]'::jsonb WHERE id=:id",{'id':invalid.id},'23514','ck_coleta_invalid_errors_nonempty')
        self.reject('UPDATE coleta SET id_gabinete=:case,patrimonio=:tag WHERE id=:id',
                    {'case':self.case_ids[0],'tag':self.tags[0],'id':invalid.id},'23514','ck_coleta_invalid_state')

    def test_attempt_replay_and_error_fields_are_database_checked(self):
        self.reject("INSERT INTO tentativa_coleta (recebida_em,resultado) VALUES (:stamp,'REENVIO')",{'stamp':STAMP},'23514','ck_tentativa_identified_replay')
        self.reject("INSERT INTO tentativa_coleta (recebida_em,resultado,erros) VALUES (:stamp,'INVALIDA','[]'::jsonb)",
                    {'stamp':STAMP},'23514','ck_tentativa_error_nonempty')
        collection=self.collection()
        self.reject("INSERT INTO tentativa_coleta (recebida_em,resultado,coleta_id,erros) VALUES (:stamp,'CONFLITO',:id,'{}'::jsonb)",
                    {'stamp':STAMP,'id':collection.id},'23514')

    def pending_review(self,configuration=None):
        if configuration is None:
            configuration=self.configuration(self.collection())
        collection=self.collection()
        # Read expired references before dirtying a state with required fields.
        configuration_id=configuration.id
        collection.review_status=CollectionReviewStatus.PENDING
        collection.review_created_at=STAMP
        collection.reference_configuration_id=configuration_id
        collection.controlled_proposal={'fixture':'controlled proposal'}
        collection.different_components=[]
        db.session.commit()
        return collection,configuration

    def test_review_states_and_same_case_references(self):
        collection,configuration=self.pending_review()
        other_collection=self.collection(index=1)
        other_configuration=self.configuration(other_collection,index=1)
        self.reject('UPDATE coleta SET configuracao_referencia_id=:other WHERE id=:id',
                    {'other':other_configuration.id,'id':collection.id},'23503','fk_coleta_reference_case')
        self.reject('UPDATE coleta SET revisao_conferida_por_id=:actor WHERE id=:id',
                    {'actor':self.user_id,'id':collection.id},'23514','ck_coleta_conference_trio')
        self.reject("UPDATE coleta SET revisao_estado='APROVADA' WHERE id=:id",{'id':collection.id},'23514','ck_coleta_review_fields')
        # Each rejected statement rolls back and expires both ORM snapshots.
        collection_id,configuration_id=collection.id,configuration.id
        collection.review_status=CollectionReviewStatus.APPROVED
        collection.reviewed_relevant_collection_id=collection_id
        collection.review_checked_by_id=self.user_id
        collection.review_checked_at=STAMP
        collection.review_decided_by_id=self.user_id
        collection.review_decided_at=STAMP
        collection.resulting_configuration_id=configuration_id
        collection.observation_adjustments_on_decision={'versao':1,'eventos':[]}
        db.session.commit()
        self.assertEqual(configuration.id,collection.resulting_configuration.id)
        self.assertEqual(collection.id,collection.reviewed_relevant_collection.id)
        self.reject('UPDATE coleta SET configuracao_resultante_id=:other WHERE id=:id',
                    {'other':other_configuration.id,'id':collection.id},'23503','fk_coleta_result_case')
        self.reject('UPDATE coleta SET coleta_relevante_conferida_id=:other WHERE id=:id',
                    {'other':other_collection.id,'id':collection.id},'23503','fk_coleta_conference_case')

    def test_rejected_superseded_and_absent_review_shapes(self):
        absent=self.collection()
        self.reject("UPDATE coleta SET proposta_controlada='{}'::jsonb WHERE id=:id",{'id':absent.id},'23514','ck_coleta_review_fields')
        rejected,configuration=self.pending_review()
        self.reject("UPDATE coleta SET revisao_estado='RECUSADA',revisao_decidida_por_id=:actor,revisao_decidida_em=:stamp,revisao_motivo=' ' WHERE id=:id",
                    {'actor':self.user_id,'stamp':STAMP,'id':rejected.id},'23514','ck_coleta_review_fields')
        rejected.review_status=CollectionReviewStatus.REJECTED
        rejected.review_decided_by_id=self.user_id
        rejected.review_decided_at=STAMP
        rejected.review_reason='Synthetic rejection'
        db.session.commit()
        # These independent review states may reference the same configuration;
        # do not insert a duplicate case/version fixture for the second review.
        superseded,_=self.pending_review(configuration)
        superseded.review_status=CollectionReviewStatus.SUPERSEDED
        superseded.review_superseded_at=STAMP
        db.session.commit()
        self.reject('UPDATE coleta SET revisao_decidida_por_id=:actor WHERE id=:id',
                    {'actor':self.user_id,'id':superseded.id},'23514','ck_coleta_review_fields')

    def test_association_human_definition_requires_link_and_complete_trio(self):
        collection=self.collection()
        collection.association_status=CollectionAssociationStatus.TECHNICAL_DEFINITION
        collection.association_context={'versao':1,'diagnostico':'Synthetic uncertainty'}
        db.session.commit()
        self.reject('UPDATE coleta SET associacao_definida_por_id=:actor WHERE id=:id',
                    {'actor':self.user_id,'id':collection.id},'23514','ck_coleta_association_fields')
        collection.association_status=CollectionAssociationStatus.LINKED
        collection.association_decided_by_id=self.user_id
        collection.association_decided_at=STAMP
        collection.association_reason='Synthetic decision'
        db.session.commit()
        self.reject("UPDATE coleta SET associacao_estado='NAO_NECESSARIA' WHERE id=:id",{'id':collection.id},'23514','ck_coleta_association_fields')

    def test_relationship_case_writer_does_not_overwrite_received_tag(self):
        collection=self.collection(index=1,known=False)
        collection_id,received_tag=collection.id,collection.asset_tag
        target=db.session.get(ComputerCase,self.case_ids[0])
        before=self.snapshot()
        session=db.session()
        collection.computer_case=target
        self.assertEqual(received_tag,collection.asset_tag)
        self.assertEqual(self.tags[1],received_tag)
        with self.assertRaises(IntegrityError) as caught:
            session.flush()
        self.assertEqual('23503',caught.exception.orig.pgcode)
        self.assertEqual('fk_coleta_case_tag',caught.exception.orig.diag.constraint_name)
        session.rollback()
        self.assertIs(session,db.session())
        self.assertEqual(before,self.snapshot())
        receipt=CollectionAttempt(received_at=STAMP,result=CollectionAttemptResult.RECEIVED)
        session.add(receipt)
        session.commit()
        with Session(db.engine) as reader:
            persisted=reader.get(Collection,collection_id)
            self.assertEqual(received_tag,persisted.asset_tag)
            self.assertIsNone(persisted.computer_case_id)
            self.assertIsNotNone(reader.get(CollectionAttempt,receipt.id))
        self.observations.append({'sqlstate':caught.exception.orig.pgcode,
            'constraint':caught.exception.orig.diag.constraint_name,'before':before,
            'failed_write_rolled_back':True,'session_recovered':True,'received_tag_preserved':True})

    def test_new_history_prevents_case_deletion_without_orm_cascade(self):
        collection=self.collection()
        case=db.session.get(ComputerCase,self.case_ids[0])
        self.assertEqual([collection.id],[row.id for row in case.collections])
        # Vigente: a exclusão física é recusada pela regra de retenção (antes da FK).
        from app.domain.retention import RetentionError
        db.session.delete(case)
        with self.assertRaises(RetentionError):
            db.session.commit()
        db.session.rollback()
        with Session(db.engine) as reader:
            self.assertEqual(self.case_ids[0],reader.get(Collection,collection.id).computer_case_id)


if __name__=='__main__':
    unittest.main()
