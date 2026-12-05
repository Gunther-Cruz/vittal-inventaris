"""11.2 service rules, snapshots, classification and future-null consumers."""
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import unittest
from unittest.mock import patch
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app import create_app
from app.extensions import db
from app.domain.enums import (PerfilUsuario, ServiceBehavior, ServiceOrderOrigin, ServiceOrderStatus,
                              ServiceOrderTargetType, ProblemScope)
from app.domain.models import (Usuario, ProblemType, ServiceOrder, ServiceOrderAttendance,
                              ServiceOrderClassificationChange, ComputerCase, Monitor, Laboratory, Workstation)
from app.domain.service_rules import SERVICE_CATALOG, RESERVED_CODES, LEGACY_CODES, pair_set
from app.services.problem_type_service import ProblemTypeService
from app.services.service_order_service import ServiceOrderService
from app.services.inventory_service import InventoryService
from tests.test_service_order_structures import snapshot
from tests.attendance_support import complete_own_asset_attendance


class ClassificationFormParser(HTMLParser):
    """Read the rendered form's effective selection without inventing a payload."""
    def __init__(self):
        super().__init__()
        self.in_form = False
        self.in_service = False
        self.options = []
        self.required = False
        self.csrf_token = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.in_form = attrs.get('action', '').endswith('/classify')
        elif self.in_form and tag == 'input' and attrs.get('name') == 'csrf_token':
            self.csrf_token = attrs.get('value')
        elif self.in_form and tag == 'select':
            self.in_service = attrs.get('name') == 'problem_type_id'
            if self.in_service:
                self.required = 'required' in attrs
        elif self.in_service and tag == 'option':
            self.options.append({'value': attrs.get('value', ''), 'selected': 'selected' in attrs})

    def handle_endtag(self, tag):
        if tag == 'select':
            self.in_service = False
        elif tag == 'form':
            self.in_form = False

    @property
    def browser_value(self):
        selected = [item['value'] for item in self.options if item['selected']]
        if len(selected) > 1:
            raise AssertionError('Single service selector has multiple selected options')
        return selected[0] if selected else self.options[0]['value']


def seed_catalog_fixture():
    users = [Usuario(nome='Synthetic '+role.value, email=f'catalog-{i}@example.invalid', senha_hash='unused', perfil=role, ativo=True)
             for i,role in enumerate((PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR, PerfilUsuario.PROFESSOR))]
    db.session.add_all(users)
    db.session.commit()
    identities = {'users':[user.id for user in users]}
    inventory = InventoryService()
    lab = inventory.create_laboratory({'code':'C112-LAB','name':'Synthetic lab','pavilion':'Synthetic'})
    station = inventory.create_workstation(lab, {'code':'C112-E'})
    case = inventory.create_computer_case({'asset_tag':'C112-CASE','manufacturer':'Synthetic','model':'Case'})
    monitor = inventory.create_monitor({'asset_tag':'C112-MON','manufacturer':'Synthetic','model':'Monitor'})
    identities.update(LABORATORY=lab.id, WORKSTATION=station.id, COMPUTER_CASE=case.id, MONITOR=monitor.id)
    ProblemTypeService().seed_initial_problem_types()
    db.session.remove()
    return identities


class ServiceCatalogClassificationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing', env_file=None)
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name != 'postgresql':
            self.skipTest('PostgreSQL required for the physical 11.2 contract.')
        db.create_all()
        self.observations = []
        self.addCleanup(self.cleanup)
        self.ids = seed_catalog_fixture()
        self.types = ProblemTypeService()
        self.orders = ServiceOrderService()

    def cleanup(self):
        directory = os.environ.get('VITTAL_TICKET_EVIDENCE')
        if directory:
            def safe(value):
                if isinstance(value,dict): return {k:'<omitted>' if k=='senha_hash' else safe(v) for k,v in value.items()}
                if isinstance(value,(tuple,list)): return [safe(v) for v in value]
                return value
            (Path(directory)/(self._testMethodName+'.json')).write_text(json.dumps(safe(self.observations),indent=2,default=str),encoding='utf-8')
        db.session.remove()
        db.drop_all()

    def actor(self, index=0): return db.session.get(Usuario,self.ids['users'][index])
    def service(self, code): return self.types.problem_type_repository.find_by_code(code)
    def data(self, code=3801):
        service = self.service(code)
        return {'problem_type_id':service.id, 'target_type':service.scope.value, 'maintenance_type':'CORRETIVA',
                {'LABORATORY':'laboratory_id','WORKSTATION':'workstation_id','COMPUTER_CASE':'computer_case_id','MONITOR':'monitor_id'}[service.scope.value]:self.ids[service.scope.value]}
    def open_order(self, code=3801): return self.orders.create_standalone(self.actor(),self.data(code))
    def automatic(self):
        order = ServiceOrder(origin=ServiceOrderOrigin.COLLECTION, required_behavior=ServiceBehavior.OBSERVABLE,
            target_type=ServiceOrderTargetType.COMPUTER_CASE, computer_case_id=self.ids['COMPUTER_CASE'], status=ServiceOrderStatus.ABERTA)
        db.session.add(order)
        db.session.commit()
        return order
    def durable(self, identity):
        with Session(db.engine) as reader:
            order = reader.get(ServiceOrder,identity)
            return {a.key:deepcopy(getattr(order,a.key)) for a in sa.inspect(ServiceOrder).column_attrs}
    def login(self, index=0):
        from flask import g
        g.pop('_login_user',None); g.pop('csrf_token',None)
        client = self.app.test_client()
        with client.session_transaction() as browser:
            browser['_user_id'] = str(self.ids['users'][index]); browser['_fresh'] = True
        return client
    def token(self, client, path):
        response = client.get(path)
        self.assertEqual(200,response.status_code)
        return re.search(r'name="csrf_token"[^>]*value="([^"]+)"',response.get_data(as_text=True)).group(1)

    def classification_form(self, client, identity):
        # Interface de 04/12: a OS abre na etapa atual; a classificação fica em "Preparar OS".
        response = client.get(f'/service-orders/{identity}?step=classify')
        self.assertEqual(200, response.status_code)
        form = ClassificationFormParser()
        form.feed(response.get_data(as_text=True))
        self.assertTrue(form.csrf_token)
        self.assertTrue(form.required)
        self.assertTrue(form.options)
        return form

    def test_classification_form_preserves_service_when_only_category_changes(self):
        order = self.open_order(3807)
        identity, service_id = order.id, order.problem_type_id
        before_rules = deepcopy(order.classification_rules)
        client = self.login()
        form = self.classification_form(client, identity)
        response = client.post(f'/service-orders/{identity}/classify', data={
            'csrf_token': form.csrf_token, 'problem_type_id': form.browser_value,
            'maintenance_type': 'PREVENTIVA', 'reason': 'Change only the synthetic category'})
        self.assertEqual(302, response.status_code)
        durable = self.durable(identity)
        self.observations.append({'rendered_service': form.browser_value, 'previous_service_id': service_id,
            'persisted_service_id': durable['problem_type_id'], 'category': durable['maintenance_type'].value})
        self.assertEqual(service_id, durable['problem_type_id'])
        self.assertEqual(str(service_id), form.browser_value)
        self.assertEqual('PREVENTIVA', durable['maintenance_type'].value)
        self.assertEqual(before_rules, durable['classification_rules'])
        with Session(db.engine) as reader:
            events = list(reader.scalars(sa.select(ServiceOrderClassificationChange)
                .where(ServiceOrderClassificationChange.service_order_id == identity)))
            self.assertEqual(1, len(events))
            event = events[0]
            self.assertEqual(service_id, event.previous_service_type_id)
            self.assertEqual(service_id, event.new_service_type_id)
            self.assertEqual(before_rules, event.previous_rules)
            self.assertEqual(before_rules, event.new_rules)
            self.assertEqual({'previous_maintenance_type': 'CORRETIVA', 'new_maintenance_type': 'PREVENTIVA'},
                event.adjustment_context)
            self.assertEqual(self.ids['users'][0], event.changed_by_id)
        # Interface de 04/12: o histórico da classificação fica na etapa de histórico da OS.
        page = client.get(f'/service-orders/{identity}?step=history').get_data(as_text=True)
        self.assertIn('Corretiva → Preventiva', page)

    def test_classification_form_requires_explicit_service_without_a_type(self):
        order = self.automatic()
        identity = order.id
        client = self.login()
        # Interface de 04/12: a OS automática pede 'Assumir' antes de mostrar a classificação.
        page = client.get(f'/service-orders/{identity}?step=classify').get_data(as_text=True)
        self.assertIn('Assumir esta OS', page)
        token = self.token(client, f'/service-orders/{identity}?step=classify')
        before = snapshot()
        response = client.post(f'/service-orders/{identity}/classify', data={
            'csrf_token': token, 'problem_type_id': '',
            'maintenance_type': '', 'reason': 'Missing explicit service'})
        self.assertEqual(400, response.status_code)  # formulário devolvido com o erro
        self.assertEqual(before, snapshot())
        chosen = self.service(3803).id
        response = client.post(f'/service-orders/{identity}/classify', data={
            'csrf_token': token, 'problem_type_id': chosen,
            'maintenance_type': '', 'reason': 'Explicit synthetic service'})
        self.assertEqual(302, response.status_code)
        durable = self.durable(identity)
        self.assertEqual(chosen, durable['problem_type_id'])
        self.assertIsNone(durable['technician_id'])
        self.assertIsNone(durable['maintenance_type'])
        self.observations.append({'default_service': '', 'explicit_service_id': chosen,
            'no_fictitious_assignee_or_category': True})

    def test_classification_form_requires_explicit_service_if_current_unavailable(self):
        for code, unavailable in ((3807, 'inactive'), (3802, 'incompatible')):
            with self.subTest(unavailable=unavailable):
                order = self.open_order(code)
                identity, old_id = order.id, order.problem_type_id
                if unavailable == 'inactive':
                    self.types.set_problem_type_status(self.service(code), False, self.actor())
                else:
                    self.types.update_problem_type(self.service(code),
                        {'behavior': 'OBSERVAVEL', 'allowed_actions': []}, self.actor())
                client = self.login()
                form = self.classification_form(client, identity)
                self.assertEqual('', form.browser_value)
                self.assertNotIn(str(old_id), [item['value'] for item in form.options])
                before = snapshot()
                for submitted in ('', str(old_id)):
                    response = client.post(f'/service-orders/{identity}/classify', data={
                        'csrf_token': form.csrf_token, 'problem_type_id': submitted,
                        'maintenance_type': 'PREVENTIVA', 'reason': 'No compatible explicit choice'})
                    self.assertEqual(400, response.status_code)  # formulário devolvido com o erro
                    self.assertEqual(before, snapshot())
                chosen = self.service(3801).id
                response = client.post(f'/service-orders/{identity}/classify', data={
                    'csrf_token': form.csrf_token, 'problem_type_id': chosen,
                    'maintenance_type': 'PREVENTIVA', 'reason': 'Explicit compatible replacement'})
                self.assertEqual(302, response.status_code)
                self.assertEqual(chosen, self.durable(identity)['problem_type_id'])
                self.assertEqual(unavailable != 'inactive', self.service(code).active)
                with Session(db.engine) as reader:
                    event = reader.scalar(sa.select(ServiceOrderClassificationChange)
                        .where(ServiceOrderClassificationChange.service_order_id == identity))
                    self.assertEqual(old_id, event.previous_service_type_id)
                    self.assertEqual(chosen, event.new_service_type_id)
                    self.assertEqual(code, event.previous_rules['codigo'])
                self.observations.append({'unavailable': unavailable, 'default_service': '',
                    'explicit_service_id': chosen, 'original_type_not_reactivated': unavailable == 'inactive'})

    def test_catalog_22_scopes_pairs_reserved_identity_and_idempotent_maintenance(self):
        for scope in ProblemScope:
            self.assertEqual(scope, self.types._normalize_scope(' ' + scope.value.lower() + ' '))
            self.assertEqual(scope, self.types._normalize_scope(scope))
        self.assertEqual(22,len(SERVICE_CATALOG))
        counts = {scope:sum(row[1]==scope for row in SERVICE_CATALOG) for scope in ('COMPUTER_CASE','WORKSTATION','LABORATORY','MONITOR')}
        self.assertEqual(dict(COMPUTER_CASE=7,WORKSTATION=6,LABORATORY=5,MONITOR=4),counts)
        self.assertFalse(RESERVED_CODES & LEGACY_CODES)
        for row in SERVICE_CATALOG: self.assertEqual(len(row[4]),len(pair_set(row[4])))
        service = self.service(3801)
        self.types.update_problem_type(service,{'name':'Maintained name','allowed_actions':[]},self.actor(1))
        self.types.set_problem_type_status(service,False,self.actor(1))
        before = snapshot()
        self.assertEqual({'created':0,'skipped':22},self.types.seed_initial_problem_types())
        self.assertEqual(before,snapshot())
        self.observations.append({'scope_counts':counts,'maintained_rows_unchanged':True})

    def test_seed_collision_and_mid_flush_failure_are_atomic(self):
        db.session.execute(sa.delete(ProblemType)); db.session.commit()
        collision = ProblemType(code=3801,scope=ProblemScope.MONITOR,name='Incompatible identity',behavior=ServiceBehavior.RECORD,allowed_actions=[])
        db.session.add(collision); db.session.commit()
        before = snapshot()
        with self.assertRaisesRegex(ValueError,'collision'):
            self.types.seed_initial_problem_types()
        self.assertEqual(before,snapshot())
        db.session.delete(db.session.get(ProblemType,collision.id)); db.session.commit()
        before = snapshot()
        def fail(rows):
            db.session.add_all(rows); db.session.flush()
            raise RuntimeError('Synthetic batch failure')
        with patch.object(self.types.problem_type_repository,'save_all',side_effect=fail):
            with self.assertRaisesRegex(RuntimeError,'Synthetic batch failure'): self.types.seed_initial_problem_types()
        self.assertEqual(before,snapshot())
        self.assertEqual(22,self.types.seed_initial_problem_types()['created'])

    def test_cli_is_explicitly_trusted_and_reports_incompatible_collision(self):
        result=self.app.test_cli_runner().invoke(args=['problem-types','seed'])
        self.assertEqual(0,result.exit_code)
        self.assertIn('22 skipped',result.output)
        collision=self.service(3801)
        collision.scope=ProblemScope.MONITOR
        collision.allowed_actions=[]
        db.session.commit()
        before=snapshot()
        result=self.app.test_cli_runner().invoke(args=['problem-types','seed'])
        self.assertEqual(1,result.exit_code)
        self.assertIn('Incompatible catalogue collision',result.output)
        self.assertEqual(before,snapshot())

    def test_rule_validation_rejects_cartesian_duplicates_mixed_families_and_reserved_codes(self):
        base = {'code':3790,'scope':'COMPUTER_CASE','name':'Synthetic custom','behavior':'OBSERVAVEL'}
        invalid = ([{'componente':'CPU','acao':'ADICIONAR'}],
                   [{'componente':'CPU','acao':'SUBSTITUIR'}]*2,
                   [{'componente':'CPU','acao':'SUBSTITUIR'},{'componente':'SO','acao':'ATUALIZAR'}],
                   [{'componente':'FONTE','acao':'SUBSTITUIR'}], {'CPU':['SUBSTITUIR']})
        before = snapshot()
        for actions in invalid:
            with self.subTest(actions=actions):
                with self.assertRaises(ValueError): self.types.create_problem_type(dict(base,allowed_actions=actions),self.actor())
                self.assertEqual(before,snapshot())
        for code in (1110,3801):
            with self.assertRaisesRegex(ValueError,'reserved'):
                self.types.create_problem_type(dict(base,code=code,allowed_actions=[]),self.actor())
        value = self.types.create_problem_type(dict(base,allowed_actions=[]),self.actor())
        self.assertEqual([],value.allowed_actions)

    def test_persisted_active_authorization_in_services(self):
        data = {'code':3791,'scope':'COMPUTER_CASE','name':'Authorized','behavior':'REGISTRO','allowed_actions':[]}
        for user in (None,self.actor(2),Usuario(id=self.ids['users'][0],perfil=PerfilUsuario.TECNICO,ativo=True)):
            with self.assertRaises(PermissionError): self.types.create_problem_type(data,user)
        actor = self.actor(0); actor.ativo=False; db.session.commit()
        with self.assertRaises(PermissionError): self.types.create_problem_type(data,actor)
        actor.ativo=True; db.session.commit()
        value = self.types.create_problem_type(data,self.actor(1))
        self.assertIsNotNone(value.id)
        with self.assertRaises(PermissionError): self.orders.create_standalone(self.actor(1),self.data())

    def test_manual_snapshot_survives_type_edit_deactivation_and_has_no_aliases(self):
        order = self.open_order(); identity=order.id
        original = self.durable(identity)
        service = self.service(3801)
        actions = [{'componente':'GABINETE','acao':'REPARAR'}]
        self.types.update_problem_type(service,{'name':'Changed after opening','allowed_actions':actions},self.actor(1))
        actions[0]['acao']='FORGED'
        self.types.set_problem_type_status(service,False,self.actor(1))
        self.assertEqual(original,self.durable(identity))
        self.assertEqual('Limpeza do gabinete',original['classification_rules']['nome'])
        self.assertEqual(ServiceOrderOrigin.MANUAL,original['origin'])
        client=self.login(1)
        html=client.get(f'/service-orders/{identity}').get_data(as_text=True)
        self.assertIn('Limpeza do gabinete',html)
        self.assertNotIn('Changed after opening',html)
        complete_own_asset_attendance(order,self.actor())
        self.orders.finish_service_order(order,self.actor(),{'diagnosis':'Synthetic','performed_service':'Synthetic'})
        self.assertEqual(self.ids['users'][0],self.durable(identity)['closed_by_id'])

    def test_classification_tracks_deep_before_after_server_actor_and_single_commit(self):
        order=self.open_order(); identity=order.id
        before=deepcopy(order.classification_rules)
        data={'problem_type_id':self.service(3807).id,'maintenance_type':'PREVENTIVA','reason':'Correct synthetic classification',
              'changed_by_id':self.ids['users'][1],'changed_at':'1900-01-01'}
        original_commit=db.session().commit
        with patch.object(db.session(),'commit',wraps=original_commit) as commit:
            self.orders.classify(order,self.actor(),data)
            self.assertEqual(1,commit.call_count)
        with Session(db.engine) as reader:
            event=reader.scalar(sa.select(ServiceOrderClassificationChange).where(ServiceOrderClassificationChange.service_order_id==identity))
            self.assertEqual(before,event.previous_rules)
            self.assertEqual(self.ids['users'][0],event.changed_by_id)
            self.assertNotEqual(1900,event.changed_at.year)
            self.assertEqual(self.durable(identity)['classification_rules'],event.new_rules)
            self.assertEqual('CORRETIVA',event.adjustment_context['previous_maintenance_type'])
        self.types.update_problem_type(self.service(3807),{'name':'Edited again'},self.actor(1))
        self.assertEqual('Ajuste ou reparo sem mudança de configuração observável',self.durable(identity)['classification_rules']['nome'])

    def test_classification_cannot_downgrade_obligation_or_discard_existing_actions(self):
        order=self.open_order(3803); identity=order.id
        before=snapshot()
        for code in (3801,3804):
            with self.assertRaisesRegex(ValueError,'obligation'):
                self.orders.classify(order,self.actor(),{'problem_type_id':self.service(code).id,'reason':'Denied'})
            self.assertEqual(before,snapshot())
        # Synthetic existing attendance uses the approved explicit action shape;
        # no new attendance execution endpoint is implemented here.
        # A REGISTRO attendance is sufficient to test pair preservation without
        # inventing a confirmed configuration/observable execution.
        record=self.open_order(3807); record_id=record.id
        attendance=ServiceOrderAttendance(service_order_id=record_id,target_type=ServiceOrderTargetType.COMPUTER_CASE,
            computer_case_id=self.ids['COMPUTER_CASE'],registered_at=datetime.now(timezone.utc),context={},
            required_behavior=ServiceBehavior.RECORD,actions=[{'sequencia':1,'componente':'GABINETE','acao':'REPARAR','prevista':True}])
        db.session.add(attendance); db.session.commit()
        before=snapshot()
        with self.assertRaisesRegex(ValueError,'discard existing actions'):
            self.orders.classify(record,self.actor(),{'problem_type_id':self.service(3801).id,'reason':'Must retain repair'})
        self.assertEqual(before,snapshot())
        with self.assertRaisesRegex(ValueError,'Complete all existing attendances'):
            self.orders.finish_service_order(record,self.actor(),{'diagnosis':'Synthetic','performed_service':'Synthetic'})
        attendance.actions=[{'sequencia':1,'componente':[],'acao':'REPARAR','prevista':True}]
        db.session.commit()
        before=snapshot()
        with self.assertRaisesRegex(ValueError,'discard existing actions'):
            self.orders.classify(record,self.actor(),{'problem_type_id':self.service(3807).id,'reason':'Malformed existing pair'})
        self.assertEqual(before,snapshot())

    def test_classification_failure_after_flush_rolls_back_history_and_order(self):
        order=self.open_order(); identity=order.id
        data={'problem_type_id':self.service(3807).id,'reason':'Synthetic correction'}
        before=snapshot()
        def fail(*args):
            db.session.flush(); raise RuntimeError('Synthetic classification failure')
        with patch.object(self.orders.service_order_repository,'commit',side_effect=fail):
            with self.assertRaisesRegex(RuntimeError,'Synthetic classification failure'):
                self.orders.classify(order,self.actor(),data)
        self.assertEqual(before,snapshot())
        self.orders.classify(order,self.actor(),data)
        self.assertEqual(3807,self.durable(identity)['classification_rules']['codigo'])

    def test_terminal_state_reconsulted_before_classification(self):
        order=self.open_order(); identity=order.id
        data={'problem_type_id':self.service(3807).id,'reason':'Stale correction'}
        self.assertEqual(ServiceOrderStatus.ABERTA,order.status)
        with self.app.app_context():
            current=db.session.get(ServiceOrder,identity)
            ServiceOrderService().cancel_service_order(current,db.session.get(Usuario,self.ids['users'][0]),'Synthetic terminal')
            db.session.remove()
        before=snapshot()
        with self.assertRaisesRegex(ValueError,'Terminal'):
            self.orders.classify(order,self.actor(),data)
        self.assertEqual(before,snapshot())

    def test_classification_reloads_existing_actions_from_another_session(self):
        service=self.types.create_problem_type({'code':3792,'scope':'COMPUTER_CASE','name':'Synthetic adjustment only',
            'behavior':'REGISTRO','allowed_actions':[{'componente':'GABINETE','acao':'AJUSTAR'}]},self.actor())
        service_id=service.id
        order=self.open_order(3807)
        attendance=ServiceOrderAttendance(service_order_id=order.id,target_type=ServiceOrderTargetType.COMPUTER_CASE,
            computer_case_id=self.ids['COMPUTER_CASE'],registered_at=datetime.now(timezone.utc),context={},
            required_behavior=ServiceBehavior.RECORD,actions=[{'sequencia':1,'componente':'GABINETE','acao':'AJUSTAR','prevista':True}])
        db.session.add(attendance); db.session.commit()
        attendance_id=attendance.id
        self.assertEqual('AJUSTAR',attendance.actions[0]['acao'])
        with self.app.app_context():
            current=db.session.get(ServiceOrderAttendance,attendance_id)
            current.actions=[{'sequencia':1,'componente':'GABINETE','acao':'REPARAR','prevista':True}]
            db.session.commit(); db.session.remove()
        before=snapshot()
        with self.assertRaisesRegex(ValueError,'discard existing actions'):
            self.orders.classify(order,self.actor(),{'problem_type_id':service_id,'reason':'Stale action cache'})
        self.assertEqual(before,snapshot())

    def test_automatic_null_consumers_classification_and_cancellation_without_fake_assignments(self):
        order=self.automatic(); identity=order.id
        client=self.login()
        self.assertEqual(200,client.get('/service-orders').status_code)
        html=client.get(f'/service-orders/{identity}').get_data(as_text=True)
        self.assertIn('Aguardando classificação',html)
        self.assertIn('Sem responsável',html)
        self.orders.classify(order,self.actor(),{'problem_type_id':self.service(3803).id,'reason':'Classify future synthetic automatic'})
        value=self.durable(identity)
        self.assertIsNone(value['technician_id']); self.assertIsNone(value['maintenance_type'])
        self.assertEqual(ServiceBehavior.OBSERVABLE,value['required_behavior'])
        self.orders.change_status(order,'EM_EXECUCAO',self.actor(),'Synthetic nonterminal evolution')
        self.orders.cancel_service_order(order,self.actor(),'Legitimate cancellation')
        value=self.durable(identity)
        self.assertIsNone(value['technician_id']); self.assertIsNone(value['maintenance_type'])
        self.assertEqual(self.ids['users'][0],value['closed_by_id'])
        self.assertEqual('Legitimate cancellation',value['cancellation_reason'])

    def test_observable_power_supply_finish_and_other_final_shortcuts_are_blocked(self):
        for code in (3803,3804,3805,3806):
            with self.subTest(code=code):
                order=self.open_order(code)
                before=snapshot()
                with self.assertRaisesRegex(ValueError,'Registre pelo menos um atendimento antes de concluir.'):
                    self.orders.finish_service_order(order,self.actor(),{'diagnosis':'Synthetic','performed_service':'Synthetic'})
                with self.assertRaises(ValueError): self.orders.change_status(order,'FINALIZADA',self.actor(),'Bypass')
                self.assertEqual(before,snapshot())
                self.orders.cancel_service_order(order,self.actor(),'Valid cancellation')

    def test_manual_required_fields_and_forged_origin_snapshot_or_actor_are_rejected(self):
        for key in ('problem_type_id','maintenance_type','target_type'):
            data=self.data(); data.pop(key)
            with self.assertRaises(ValueError): self.orders.create_standalone(self.actor(),data)
        for key,value in (('origin','COLETA'),('required_behavior','REGISTRO'),('classification_rules',{}),('technician_id',self.ids['users'][1])):
            data=self.data(3803); data[key]=value
            before=snapshot()
            with self.assertRaises(ValueError): self.orders.create_standalone(self.actor(),data)
            self.assertEqual(before,snapshot())
        order=self.open_order()
        with self.assertRaises(ValueError): self.orders.update_service_order(order,{'problem_type_id':self.service(3807).id},self.actor())

    def test_http_authorization_csrf_selection_and_server_authorship(self):
        client=self.login()
        token=self.token(client,'/service-orders/new')
        form=client.get('/service-orders/new?target_type=COMPUTER_CASE').get_data(as_text=True)
        self.assertIn('<select id="problem_type_id"',form)
        self.assertNotIn('name="origin"',form)
        before=snapshot()
        self.assertEqual(400,client.post('/service-orders/new',data=self.data()).status_code)
        self.assertEqual(before,snapshot())
        response=client.post('/service-orders/new',data=dict(self.data(),csrf_token=token))
        self.assertEqual(302,response.status_code)
        identity=int(response.headers['Location'].rsplit('/',1)[1])
        token=self.token(client,f'/service-orders/{identity}')
        response=client.post(f'/service-orders/{identity}/classify',data={'problem_type_id':self.service(3807).id,
            'reason':'HTTP correction','csrf_token':token,'changed_by_id':self.ids['users'][1]})
        self.assertEqual(302,response.status_code)
        with Session(db.engine) as reader:
            event=reader.scalar(sa.select(ServiceOrderClassificationChange).where(ServiceOrderClassificationChange.service_order_id==identity))
            self.assertEqual(self.ids['users'][0],event.changed_by_id)
        coordinator=self.login(1)
        token=self.token(coordinator,f'/service-orders/{identity}')
        self.assertEqual(403,coordinator.post(f'/service-orders/{identity}/classify',data={'csrf_token':token}).status_code)
        # Maintenance remains allowed to the coordinator, including via service.
        self.assertEqual(200,coordinator.get('/problem-types/new').status_code)

    def test_pending_work_is_not_flushed_committed_or_rolled_back_by_classification(self):
        order=self.open_order(); identity=order.id
        service_id=self.service(3807).id; actor=self.actor()
        for api in ('bulk_save_objects','bulk_insert_mappings','bulk_update_mappings','new','explicit'):
            for decision in ('commit','rollback'):
                with self.subTest(api=api,decision=decision):
                    marker='C112-'+api+'-'+decision
                    values=dict(code=marker,name=marker,pavilion='Synthetic',active=True)
                    session=db.session()
                    if api=='bulk_save_objects': session.bulk_save_objects([Laboratory(**values)])
                    elif api=='bulk_insert_mappings': session.bulk_insert_mappings(Laboratory,[values])
                    elif api=='bulk_update_mappings': session.bulk_update_mappings(Laboratory,[{'id':self.ids['LABORATORY'],'name':marker}])
                    elif api=='new': session.add(Laboratory(**values))
                    else: session.rollback(); session.begin()
                    transaction=session.get_transaction(); expired=set(sa.inspect(order).expired_attributes)
                    before=self.durable(identity)
                    with patch.object(session,'flush',side_effect=AssertionError('Caller flush')), \
                         patch.object(session,'commit',side_effect=AssertionError('Caller commit')), \
                         patch.object(session,'rollback',side_effect=AssertionError('Caller rollback')):
                        with self.assertRaisesRegex(ValueError,'pending Session work'):
                            self.orders.classify(order,actor,{'problem_type_id':service_id,'reason':'Not admitted'})
                    self.assertIs(transaction,session.get_transaction())
                    self.assertEqual(expired,set(sa.inspect(order).expired_attributes))
                    self.assertEqual(before,self.durable(identity))
                    getattr(session,decision)()
                    with Session(db.engine) as reader:
                        count=reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name==marker))
                        self.assertEqual(int(decision=='commit' and api!='explicit'),count)
        self.orders.classify(order,actor,{'problem_type_id':service_id,'reason':'Recovered'})

