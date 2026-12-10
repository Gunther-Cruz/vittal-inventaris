from app.domain.enums import ServiceBehavior, ServiceOrderOrigin
from tests.service_fixtures import service_actor, service_data, fixture_rules
"""PostgreSQL contracts for inactive attendance/evidence/classification structures."""
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import unittest
import warnings

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError, SAWarning
from sqlalchemy.orm import Session, configure_mappers

from app import create_app
from app.extensions import db
from app.domain.enums import (PerfilUsuario, ProblemScope, ServiceOrderTargetType, ServiceOrderStatus,
    MaintenanceType, OperationalStatus, CollectionOrigin, CollectionProfile, CollectionProcessingStatus,
    CollectionReviewStatus, CollectionAttemptResult, RegistrationStatus, ServiceBehavior, AttendanceResult)
from app.domain.models import (Usuario, Laboratory, Workstation, ComputerCase, Monitor, ProblemType,
    ServiceOrder, Collection, CaseConfiguration, CollectionAttempt, RegistrationRequest,
    ServiceOrderAttendance as Attendance, ServiceOrderEvidence as Evidence,
    ServiceOrderClassificationChange as ClassificationChange)

NEW_MODELS=(Attendance,Evidence,ClassificationChange)
STAMP=datetime(2026,11,14,12,tzinfo=timezone.utc)


def seed_reference_rows():
    """Synthetic parents only; also usable on the previous Alembic schema, without DDL."""
    users=[Usuario(nome='Synthetic actor '+str(i),email=f'attendance{i}@example.invalid',senha_hash='unused',
                   perfil=PerfilUsuario.TECNICO,ativo=True) for i in range(2)]
    cases=[ComputerCase(asset_tag=tag,manufacturer='Synthetic',model='Case',
                        operational_status=OperationalStatus.FUNCIONAL_DESALOCADO) for tag in ('S10-1','S10-2')]
    lab=Laboratory(code='S10-LAB',name='Synthetic lab',pavilion='Synthetic',active=True)
    monitor=Monitor(asset_tag='S10-M',manufacturer='Synthetic',model='Monitor',
                    operational_status=OperationalStatus.FUNCIONAL_DESALOCADO)
    types=[ProblemType(code=3090+i,name='Synthetic type '+str(i),scope=ProblemScope.COMPUTER_CASE,active=True, behavior=ServiceBehavior.RECORD, allowed_actions=[{'componente':'GABINETE','acao':'REPARAR'}]) for i in range(2)]
    db.session.add_all([*users,*cases,lab,monitor,*types]); db.session.commit()
    ids={'users':[row.id for row in users],'cases':[row.id for row in cases],
         'types':[row.id for row in types],'lab':lab.id,'monitor':monitor.id}
    station=Workstation(laboratory_id=ids['lab'],code='S10-E',active=True,map_position_x=0,map_position_y=0)
    db.session.add(station); db.session.commit(); ids['station']=station.id
    orders=[ServiceOrder(technician_id=ids['users'][0],problem_type_id=ids['types'][0],
            target_type=ServiceOrderTargetType.COMPUTER_CASE,computer_case_id=ids['cases'][0],
            maintenance_type=MaintenanceType.CORRETIVA,status=ServiceOrderStatus.ABERTA,opened_at=STAMP, origin=ServiceOrderOrigin.MANUAL, required_behavior=ServiceBehavior.RECORD, classification_rules=fixture_rules(ids['types'][0])) for _ in range(2)]
    db.session.add_all(orders); db.session.commit(); ids['orders']=[row.id for row in orders]
    collections=[Collection(external_collection_id='s10-'+str(i),content_hash='a'*64,asset_tag=tag,
        format_version=1,collected_at=STAMP,received_at=STAMP,origin=CollectionOrigin.AGENT,
        profile=CollectionProfile.PASSIVE,is_valid=True,processing_status=CollectionProcessingStatus.RECEIVED,
        report={'dados':{'configuracao':{'memoria':{'modulos':[{'fixture':'RAM'}]}}}},  # RAM of the version is read from its origin since 45e6c97bf2a3
        comparison_version=1,controlled_signature='b'*64,computer_case_id=case)
        for i,(tag,case) in enumerate(zip(('S10-1','S10-2','S10-UNKNOWN'),[*ids['cases'],None]))]
    db.session.add_all(collections); db.session.commit(); ids['collections']=[row.id for row in collections]
    configurations=[CaseConfiguration(computer_case_id=case,version_number=1,source_collection_id=collection,
        confirmed_by_id=ids['users'][0],confirmed_at=STAMP,cpu_manufacturer='Synthetic',cpu_model='CPU',
        motherboard_manufacturer='Synthetic',motherboard_model='Board',bios_manufacturer='Synthetic',bios_version='1',
        bios_date=date(2024,1,1),os_identifier='synthetic',os_version='1',
        storage_devices=[{'fixture':'Disk'}],ram_total_capacity_bytes=8*1024**3,
        cpu_anchor_collection_id=collection,motherboard_anchor_collection_id=collection)
        for case,collection in zip(ids['cases'],ids['collections'])]
    db.session.add_all(configurations); db.session.commit(); ids['configurations']=[row.id for row in configurations]
    collection=db.session.get(Collection,ids['collections'][0])
    collection.review_status=CollectionReviewStatus.APPROVED
    collection.review_created_at=STAMP
    collection.reference_configuration_id=ids['configurations'][0]
    collection.controlled_proposal={}
    collection.different_components=[]
    collection.reviewed_relevant_collection_id=ids['collections'][0]
    collection.review_checked_by_id=ids['users'][0]; collection.review_checked_at=STAMP
    collection.review_decided_by_id=ids['users'][0]; collection.review_decided_at=STAMP
    collection.resulting_configuration_id=ids['configurations'][0]
    collection.observation_adjustments_on_decision={'versao':1,'eventos':[]}
    db.session.add_all([CollectionAttempt(received_at=STAMP,result=CollectionAttemptResult.RECEIVED,
        collection_id=ids['collections'][0]),RegistrationRequest(asset_tag='S10-UNKNOWN',
        base_collection_id=ids['collections'][2],status=RegistrationStatus.PENDING,created_at=STAMP)])
    db.session.commit()
    return ids


def snapshot():
    with db.engine.connect() as reader:
        return {name:[dict(row) for row in reader.execute(sa.select(table).order_by(*table.primary_key.columns)).mappings()]
                for name,table in sorted(db.metadata.tables.items())}


class ServiceOrderStructuresTestCase(unittest.TestCase):
    def setUp(self):
        self.app=create_app('testing',env_file=None); self.context=self.app.app_context(); self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name!='postgresql':
            self.skipTest('PostgreSQL-only JSONB/composite-FK persistence contracts.')
        with warnings.catch_warnings():
            warnings.simplefilter('error',SAWarning); configure_mappers(); db.create_all()
        self.addCleanup(self._cleanup)
        self.ids=seed_reference_rows(); self.observations=[]

    def _cleanup(self):
        directory=os.environ.get('VITTAL_ATTENDANCE_EVIDENCE')
        if directory:
            def safe(value):
                if isinstance(value,dict):
                    return {key:'<omitted>' if key=='senha_hash' else safe(item) for key,item in value.items()}
                if isinstance(value,list): return [safe(item) for item in value]
                return value
            (Path(directory)/(self._testMethodName+'.json')).write_text(
                json.dumps(safe(self.observations),indent=2,default=str),encoding='utf-8')
        db.session.remove(); db.drop_all()

    def attendance(self,kind='COMPUTER_CASE',behavior=ServiceBehavior.RECORD,order=0):
        targets={'COMPUTER_CASE':{'computer_case_id':self.ids['cases'][0]},'MONITOR':{'monitor_id':self.ids['monitor']},
                 'WORKSTATION':{'workstation_id':self.ids['station']},'LABORATORY':{'laboratory_id':self.ids['lab']}}
        row=Attendance(service_order_id=self.ids['orders'][order],target_type=ServiceOrderTargetType(kind),
            registered_at=STAMP,context={},required_behavior=behavior,actions=[],**targets[kind])
        if behavior==ServiceBehavior.OBSERVABLE: row.reference_configuration_id=self.ids['configurations'][0]
        db.session.add(row); db.session.commit(); return row.id

    def evidence(self,attendance_id,collection_id=None):
        row=Evidence(attendance_id=attendance_id,computer_case_id=self.ids['cases'][0],
            collection_id=collection_id or self.ids['collections'][0],compared_configuration_id=self.ids['configurations'][0],
            related_components=['CPU'],detected_components=[],comparison_version=1,linked_at=STAMP)
        db.session.add(row); db.session.commit(); return row.id

    def classification(self):
        row=ClassificationChange(service_order_id=self.ids['orders'][0],previous_service_type_id=self.ids['types'][1],
            new_service_type_id=self.ids['types'][0],changed_by_id=self.ids['users'][1],changed_at=STAMP,
            reason='Synthetic classification',previous_rules={'fixture':'old'},new_rules={'fixture':'new'})
        db.session.add(row); db.session.commit(); return row.id

    def finish(self,attendance_id,**changes):
        values={'completed_at':STAMP,'result_code':AttendanceResult.SERVICE_RECORDED,
                'result_description':'Synthetic result','responsible_technician_id':self.ids['users'][0],
                'serviced_at':STAMP,'intervention_at':STAMP-timedelta(hours=1),
                'completion_collection_id':self.ids['collections'][0],'completion_decision_at':STAMP}
        values.update(changes)
        db.session.execute(sa.update(Attendance).where(Attendance.id==attendance_id).values(**values))
        db.session.commit()

    def recover(self):
        session=db.session(); row=CollectionAttempt(received_at=STAMP,result=CollectionAttemptResult.RECEIVED)
        session.add(row); session.commit(); identity=row.id
        with Session(db.engine) as reader: self.assertIsNotNone(reader.get(CollectionAttempt,identity))
        self.assertTrue(session.is_active)

    def reject(self,statement,parameters,code,constraint=None,column=None):
        before=snapshot(); session=db.session()
        with self.assertRaises(IntegrityError) as caught:
            session.execute(sa.text(statement),parameters); session.commit()
        actual=caught.exception.orig
        self.assertEqual(code,actual.pgcode)
        if constraint is not None: self.assertEqual(constraint,actual.diag.constraint_name)
        if column is not None: self.assertEqual(column,actual.diag.column_name)
        session.rollback(); self.assertIs(session,db.session()); self.assertEqual(before,snapshot()); self.recover()
        self.observations.append({'sqlstate':actual.pgcode,'constraint':actual.diag.constraint_name,
            'column':actual.diag.column_name,'before':before,'rollback_preserved':True,'session_recovered':True})

    def reject_parent_delete(self,model,key,constraint,loaded):
        db.session.remove(); parent=db.session.get(model,key)
        if loaded:
            for kind in NEW_MODELS:
                for row in db.session.scalars(sa.select(kind)):
                    for relation in kind.__mapper__.relationships:
                        getattr(row,relation.key)
        before=snapshot()
        from app.domain.retention import RetentionError
        retained=model in (ComputerCase,Laboratory,Monitor,Workstation)  # vigente: exclusão física recusada pela retenção
        with self.assertRaises(RetentionError if retained else IntegrityError) as caught:
            db.session.delete(parent); db.session.flush()
        if retained:
            db.session.rollback(); self.assertEqual(before,snapshot()); self.recover(); return
        self.assertEqual('23503',caught.exception.orig.pgcode)
        if constraint: self.assertEqual(constraint,caught.exception.orig.diag.constraint_name)
        db.session.rollback(); self.assertEqual(before,snapshot()); self.recover()
        self.observations.append({'parent':model.__name__,'loaded':loaded,'sqlstate':caught.exception.orig.pgcode,
            'constraint':caught.exception.orig.diag.constraint_name,'rollback_preserved':True,'session_recovered':True})

    def test_field_counts_relationship_paths_and_no_mapper_warnings(self):
        self.assertEqual([26,9,10],[len(model.__table__.columns) for model in NEW_MODELS])
        self.assertEqual(22,len(db.metadata.tables))  # modelo vigente: 22 tabelas (inclui access_request)
        with warnings.catch_warnings():
            warnings.simplefilter('error',SAWarning); configure_mappers()
        for model in NEW_MODELS:
            for relation in model.__mapper__.relationships:
                self.assertTrue(relation.viewonly); self.assertFalse(relation.cascade.delete)
            for column in model.__table__.columns:
                if isinstance(column.type,sa.Enum): self.assertFalse(column.type.native_enum)

    def test_four_targets_and_record_without_collection_are_persisted(self):
        identities=[self.attendance(kind) for kind in ('COMPUTER_CASE','MONITOR','WORKSTATION','LABORATORY')]
        for identity in identities: self.finish(identity,completion_collection_id=None,completion_decision_at=None)
        with Session(db.engine) as reader:
            for identity in identities:
                row=reader.get(Attendance,identity); self.assertIsNone(row.completion_collection_id)
                if row.target_type!=ServiceOrderTargetType.COMPUTER_CASE: self.assertIsNone(row.computer_case_id)

    def test_missing_double_or_mismatched_targets_are_rejected(self):
        identity=self.attendance()
        for clause in ('id_gabinete=NULL','id_monitor=:monitor',"alvo_tipo='MONITOR',id_monitor=:monitor"):
            self.reject('UPDATE os_atendimento SET '+clause+' WHERE id=:id',
                {'id':identity,'monitor':self.ids['monitor']},'23514','ck_attendance_exact_target')
        monitor=self.attendance('MONITOR')
        self.reject("UPDATE os_atendimento SET comportamento_exigido='FONTE' WHERE id=:id",{'id':monitor},'23514','ck_attendance_behavior_case')
        self.reject("UPDATE os_atendimento SET comportamento_exigido='OBSERVAVEL' WHERE id=:id",{'id':identity},'23514','ck_attendance_observable_base')

    def test_base_and_origin_are_the_same_case(self):
        identity=self.attendance()
        for column,value,constraint in [('configuracao_referencia_id',self.ids['configurations'][1],'fk_attendance_reference_case'),
                                         ('coleta_origem_divergencia_id',self.ids['collections'][1],'fk_attendance_origin_case')]:
            self.reject('UPDATE os_atendimento SET '+column+'=:value WHERE id=:id',{'value':value,'id':identity},'23503',constraint)

    def test_evidence_cross_case_references_and_duplicate_pair_are_rejected(self):
        attendance=self.attendance(); evidence=self.evidence(attendance)
        for column,value,constraint in [('coleta_id',self.ids['collections'][1],'fk_evidence_collection_case'),
            ('configuracao_comparada_id',self.ids['configurations'][1],'fk_evidence_configuration_case')]:
            self.reject('UPDATE os_evidencia SET '+column+'=:value WHERE id=:id',{'value':value,'id':evidence},'23503',constraint)
        self.reject('UPDATE os_evidencia SET id_gabinete=:case,coleta_id=:collection,configuracao_comparada_id=:config WHERE id=:id',
            {'case':self.ids['cases'][1],'collection':self.ids['collections'][1],'config':self.ids['configurations'][1],'id':evidence},
            '23503','fk_evidence_attendance_case')
        columns=', '.join(column.name for column in Evidence.__table__.columns if column.name!='id')
        self.reject(f'INSERT INTO os_evidencia ({columns}) SELECT {columns} FROM os_evidencia WHERE id=:id',
            {'id':evidence},'23505','uq_evidence_attendance_collection')

    def test_same_collection_supports_multiple_attendances_and_orders(self):
        identities=[self.attendance(order=order) for order in (0,0,1)]
        evidence=[self.evidence(identity) for identity in identities]
        with Session(db.engine) as reader:
            self.assertEqual(3,len(reader.scalars(sa.select(Evidence).where(Evidence.id.in_(evidence))).all()))

    def test_infrastructure_cannot_receive_case_evidence(self):
        identity=self.attendance('LABORATORY')
        self.reject("INSERT INTO os_evidencia (atendimento_id,id_gabinete,coleta_id,configuracao_comparada_id,componentes_relacionados,componentes_detectados,versao_comparacao,vinculada_em) VALUES (:attendance,:case,:collection,:config,'[\"CPU\"]'::jsonb,'[]'::jsonb,1,:stamp)",
            {'attendance':identity,'case':self.ids['cases'][0],'collection':self.ids['collections'][0],
             'config':self.ids['configurations'][0],'stamp':STAMP},'23503','fk_evidence_attendance_case')

    def test_invalid_result_code_is_rejected_by_postgresql(self):
        identity=self.attendance()
        self.reject("UPDATE os_atendimento SET resultado_codigo='UNKNOWN' WHERE id=:id",
                    {'id':identity},'23514','ck_attendance_result')

    def test_conclusion_requires_real_evidence_and_exact_decision(self):
        identity=self.attendance(behavior=ServiceBehavior.OBSERVABLE)
        sql="UPDATE os_atendimento SET concluido_em=:stamp,resultado_codigo='SERVICO_REGISTRADO',resultado_relato='Done',responsavel_id=:actor,atendido_em=:stamp,intervencao_em=:stamp,coleta_conclusao_id=:collection,decisao_conclusao_em=:decision WHERE id=:id"
        parameters={'id':identity,'stamp':STAMP,'actor':self.ids['users'][0],'collection':self.ids['collections'][0],'decision':STAMP}
        self.reject(sql,parameters,'23503','fk_attendance_completion_evidence')
        self.evidence(identity)
        self.reject(sql,{**parameters,'decision':STAMP+timedelta(seconds=1)},'23503','fk_attendance_completion_decision')
        for missing in ('collection','decision'):
            self.reject(sql,{**parameters,missing:None},'23514','ck_attendance_completion_pair')
        self.finish(identity)
        with Session(db.engine) as reader:
            row=reader.get(Attendance,identity)
            self.assertEqual(self.ids['collections'][0],row.completion_collection.id)
            self.assertEqual(self.ids['collections'][0],row.completion_evidence.collection_id)

    def test_open_and_completed_fields_are_enforced(self):
        identity=self.attendance()
        self.reject('UPDATE os_atendimento SET concluido_em=:stamp WHERE id=:id',{'id':identity,'stamp':STAMP},'23514','ck_attendance_completed_fields')
        self.reject('UPDATE os_atendimento SET coleta_conclusao_id=:collection,decisao_conclusao_em=:stamp WHERE id=:id',
            {'id':identity,'collection':self.ids['collections'][0],'stamp':STAMP},'23514','ck_attendance_open_fields')
        self.finish(identity,completion_collection_id=None,completion_decision_at=None)
        for clause in ("resultado_relato=' '",'responsavel_id=NULL','atendido_em=NULL','resultado_codigo=NULL'):
            self.reject('UPDATE os_atendimento SET '+clause+' WHERE id=:id',{'id':identity},'23514','ck_attendance_completed_fields')

    def test_power_supply_scope_positive_watts_and_complete_conclusion(self):
        record=self.attendance()
        self.reject('UPDATE os_atendimento SET fonte_bivolt_proposto=false WHERE id=:id',{'id':record},'23514','ck_attendance_power_supply_scope')
        power=self.attendance(behavior=ServiceBehavior.POWER_SUPPLY)
        for watts in (0,-1):
            self.reject('UPDATE os_atendimento SET fonte_watts_propostos=:watts WHERE id=:id',{'id':power,'watts':watts},'23514','ck_attendance_power_supply_watts')
        self.reject("UPDATE os_atendimento SET concluido_em=:stamp,resultado_codigo='SEM_PROBLEMA',resultado_relato='Done',responsavel_id=:actor,atendido_em=:stamp WHERE id=:id",
            {'id':power,'stamp':STAMP,'actor':self.ids['users'][0]},'23514','ck_attendance_completed_behavior')
        self.finish(power,completion_collection_id=None,completion_decision_at=None,proposed_power_supply_model='Synthetic PSU',
            proposed_power_supply_watts=500,proposed_power_supply_dual_voltage=None,
            previous_power_supply={'modelo':'Old','potencia_watts':300,'bivolt':None},
            resulting_power_supply={'modelo':'Synthetic PSU','potencia_watts':500,'bivolt':None})
        self.reject("UPDATE os_atendimento SET fonte_antes='[]'::jsonb WHERE id=:id",{'id':power},'23514','ck_attendance_fonte_antes_shape')
        self.reject("UPDATE os_atendimento SET fonte_depois='null'::jsonb WHERE id=:id",{'id':power},'23514','ck_attendance_fonte_depois_shape')

    def test_json_shapes_and_comparison_version_are_database_constraints(self):
        identity=self.attendance(); evidence=self.evidence(identity)
        for field,value in [('contexto','[]'),('acoes','{}'),('contexto','null')]:
            self.reject('UPDATE os_atendimento SET '+field+'=CAST(:value AS jsonb) WHERE id=:id',{'id':identity,'value':value},'23514','ck_attendance_'+field+'_shape')
        for field,value in [('componentes_relacionados','[]'),('componentes_relacionados','null'),('componentes_detectados','{}')]:
            self.reject('UPDATE os_evidencia SET '+field+'=CAST(:value AS jsonb) WHERE id=:id',{'id':evidence,'value':value},'23514','ck_evidence_'+field+'_shape')
        self.reject('UPDATE os_evidencia SET versao_comparacao=0 WHERE id=:id',{'id':evidence},'23514','ck_evidence_comparison_version')

    def test_classification_authorship_reason_snapshots_and_paths(self):
        identity=self.classification()
        for field in ('alterado_por_id','alterado_em','tipo_novo_id','regras_novas'):
            self.reject('UPDATE os_classificacao_historico SET '+field+'=NULL WHERE id=:id',{'id':identity},'23502',column=field)
        self.reject("UPDATE os_classificacao_historico SET motivo=' ' WHERE id=:id",{'id':identity},'23514','ck_classification_reason')
        for field in ('tipo_anterior_id','regras_anteriores'):
            self.reject('UPDATE os_classificacao_historico SET '+field+'=NULL WHERE id=:id',{'id':identity},'23514','ck_classification_previous_pair')
        for field in ('regras_anteriores','regras_novas','contexto_ajuste'):
            self.reject('UPDATE os_classificacao_historico SET '+field+"='[]'::jsonb WHERE id=:id",{'id':identity},'23514','ck_classification_'+field+'_shape')
        with Session(db.engine) as reader:
            row=reader.get(ClassificationChange,identity)
            self.assertEqual(self.ids['types'][1],row.previous_service_type.id)
            self.assertEqual(self.ids['types'][0],row.new_service_type.id)
        db.session.execute(sa.update(ClassificationChange).where(ClassificationChange.id==identity).values(previous_service_type_id=None,previous_rules=None)); db.session.commit()

    def test_later_evidence_does_not_rewrite_fixed_completion(self):
        identity=self.attendance(behavior=ServiceBehavior.OBSERVABLE); original=self.evidence(identity); self.finish(identity)
        later=Collection(external_collection_id='s10-later',content_hash='c'*64,asset_tag='S10-1',format_version=1,
            collected_at=STAMP+timedelta(days=1),received_at=STAMP+timedelta(days=1),origin=CollectionOrigin.AGENT,
            profile=CollectionProfile.PASSIVE,is_valid=True,processing_status=CollectionProcessingStatus.RECEIVED,
            report={},comparison_version=1,controlled_signature='d'*64,computer_case_id=self.ids['cases'][0])
        db.session.add(later); db.session.commit(); self.evidence(identity,later.id)
        with Session(db.engine) as reader:
            actual=reader.get(Attendance,identity)
            self.assertEqual(self.ids['collections'][0],actual.completion_collection_id)
            self.assertEqual(STAMP,actual.completion_decision_at); self.assertEqual(original,actual.completion_evidence.id)
            self.assertEqual(2,len(actual.evidences))

    def test_retention_with_loaded_and_unloaded_navigation(self):
        identity=self.attendance(behavior=ServiceBehavior.OBSERVABLE); evidence=self.evidence(identity); self.finish(identity)
        self.classification()
        parents=[(ServiceOrder,self.ids['orders'][0],None),(Attendance,identity,'fk_evidence_attendance_case'),
                 (Evidence,evidence,'fk_attendance_completion_evidence'),
                 (ProblemType,self.ids['types'][1],'fk_classification_previous_type'),
                 (Usuario,self.ids['users'][1],'fk_classification_actor')]
        for loaded in (False,True):
            for model,key,constraint in parents:
                self.reject_parent_delete(model,key,constraint,loaded)

    def test_target_and_reference_parents_retain_facts_without_cascades(self):
        case=ComputerCase(asset_tag='S10-RETAIN',manufacturer='Synthetic',model='Retained',
                          operational_status=OperationalStatus.FUNCIONAL_DESALOCADO)
        lab=Laboratory(code='S10-RETAIN',name='Retained lab',pavilion='Synthetic',active=True)
        db.session.add_all([case,lab]); db.session.commit(); case_id,lab_id=case.id,lab.id
        case_attendance=Attendance(service_order_id=self.ids['orders'][0],target_type=ServiceOrderTargetType.COMPUTER_CASE,
            computer_case_id=case_id,registered_at=STAMP,context={},actions=[],required_behavior=ServiceBehavior.RECORD)
        lab_attendance=Attendance(service_order_id=self.ids['orders'][0],target_type=ServiceOrderTargetType.LABORATORY,
            laboratory_id=lab_id,registered_at=STAMP,context={},actions=[],required_behavior=ServiceBehavior.RECORD)
        db.session.add_all([case_attendance,lab_attendance]); db.session.commit()
        self.attendance('MONITOR'); self.attendance('WORKSTATION')
        collection=Collection(external_collection_id='s10-retain',content_hash='e'*64,asset_tag='S10-1',format_version=1,
            collected_at=STAMP,received_at=STAMP,origin=CollectionOrigin.AGENT,profile=CollectionProfile.PASSIVE,
            is_valid=True,processing_status=CollectionProcessingStatus.RECEIVED,report={},comparison_version=1,
            controlled_signature='f'*64,computer_case_id=self.ids['cases'][0])
        db.session.add(collection); db.session.commit(); collection_id=collection.id
        reference_attendance=self.attendance(); evidence_id=self.evidence(reference_attendance,collection_id)
        columns=[column.name for column in Collection.__table__.columns if column.name!='id']
        projection=', '.join(':external' if name=='id_coleta' else name for name in columns)
        source_id=db.session.execute(sa.text(f"INSERT INTO coleta ({', '.join(columns)}) SELECT {projection} FROM coleta WHERE id=:id RETURNING id"),
            {'external':'s10-retain-config-source','id':collection_id}).scalar_one()
        columns=[column.name for column in CaseConfiguration.__table__.columns if column.name!='id']
        projection=', '.join(':source' if name=='coleta_origem_id' else '2' if name=='numero' else name for name in columns)
        configuration_id=db.session.execute(sa.text(f"INSERT INTO configuracao_gabinete ({', '.join(columns)}) SELECT {projection} FROM configuracao_gabinete WHERE id=:id RETURNING id"),
            {'source':source_id,'id':self.ids['configurations'][0]}).scalar_one()
        db.session.execute(sa.update(Evidence).where(Evidence.id==evidence_id).values(compared_configuration_id=configuration_id))
        db.session.commit()
        parents=[(ComputerCase,case_id,'fk_attendance_case'),(Laboratory,lab_id,'fk_attendance_laboratory'),
                 (Monitor,self.ids['monitor'],'fk_attendance_monitor'),
                 (Workstation,self.ids['station'],'fk_attendance_workstation'),
                 (Collection,collection_id,'fk_evidence_collection_case'),
                 (CaseConfiguration,configuration_id,'fk_evidence_configuration_case')]
        for loaded in (False,True):
            for model,key,constraint in parents:
                self.reject_parent_delete(model,key,constraint,loaded)

    def test_inserting_new_facts_does_not_mutate_legacy_state(self):
        before={name:rows for name,rows in snapshot().items() if name not in {model.__tablename__ for model in NEW_MODELS}}
        identity=self.attendance(behavior=ServiceBehavior.OBSERVABLE); self.evidence(identity); self.finish(identity); self.classification()
        after={name:rows for name,rows in snapshot().items() if name in before}
        self.assertEqual(before,after)


if __name__=='__main__':
    unittest.main()
