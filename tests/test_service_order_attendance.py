"""11.3 explicit targets, immutable planning/context and atomic REGISTRO finish."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import threading
import unittest
from unittest.mock import patch
import sqlalchemy as sa
from sqlalchemy.orm import Session
from app import create_app
from app.domain.enums import ServiceOrderStatus, ServiceOrderTargetType, PerfilUsuario
from app.domain.models import (ComputerCase, Laboratory, ServiceOrder, ServiceOrderAttendance,
                               Usuario, Workstation, Ticket, TicketHistory)
from app.extensions import db
from app.services.inventory_service import InventoryService
from app.services.service_order_service import ServiceOrderService
from app.services.service_order_attendance_service import ServiceOrderAttendanceService
from tests.test_service_catalog_classification import seed_catalog_fixture
from tests.test_service_order_structures import snapshot


class ServiceOrderAttendanceTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing', env_file=None)
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name != 'postgresql': self.skipTest('PostgreSQL required for independent readers and locking.')
        db.create_all()
        self.addCleanup(self.cleanup)
        self.ids = seed_catalog_fixture()
        self.service = ServiceOrderAttendanceService()
        self.orders = ServiceOrderService()
        self.observations = []

    def cleanup(self):
        directory = os.environ.get('VITTAL_TICKET_EVIDENCE')
        if directory:
            (Path(directory) / (self._testMethodName + '.json')).write_text(json.dumps(self.observations, default=str, indent=2), encoding='utf-8')
        db.session.remove()
        db.drop_all()

    def actor(self, index=0): return db.session.get(Usuario, self.ids['users'][index])
    def open_order(self, code=3801):
        problem = self.orders.problem_type_repository.find_by_code(code)
        kind = problem.scope.value
        field = self.service.repository.TARGETS[kind][1]
        return self.orders.create_standalone(self.actor(), {'problem_type_id': problem.id, 'target_type': kind,
            field: self.ids[kind], 'maintenance_type': 'INSPECAO'})
    def plan(self, component='GABINETE', action='LIMPAR', **extra):
        return {'componente': component, 'acao': action, 'prevista': True, **extra}
    def register(self, order, kind='COMPUTER_CASE', identity=None, actions=None):
        return self.service.register_attendance(order.id, self.actor(), {'target_type': kind,
            'target_id': identity or self.ids[kind], 'actions': actions if actions is not None else [self.plan()]})
    def ready(self, order, row, **extra):
        return self.service.update_attendance_draft(order.id, row.id, self.actor(), {
            'responsible_technician_id': self.ids['users'][0], 'serviced_at': '2026-11-14T09:00:00-03:00',
            'result_code': 'SEM_PROBLEMA', 'result_description': 'Synthetic inspection completed without problem',
            'execution': [{'sequencia': action['sequencia'], 'executada': True} for action in row.actions], **extra})
    def finish(self, order):
        return self.orders.finish_service_order(order, self.actor(), {'diagnosis': 'Synthetic diagnosis', 'performed_service': 'Synthetic work'})
    def row(self, identity):
        with Session(db.engine) as reader:
            row = reader.get(ServiceOrderAttendance, identity)
            return {a.key: deepcopy(getattr(row, a.key)) for a in sa.inspect(ServiceOrderAttendance).column_attrs}
    def client(self, index=0):
        from flask import g
        g.pop('_login_user', None); g.pop('csrf_token', None)
        client = self.app.test_client()
        with client.session_transaction() as browser:
            browser['_user_id'] = str(self.ids['users'][index]); browser['_fresh'] = True
        return client
    def token(self, client, order):
        response = client.get(f'/service-orders/{order.id}')
        self.assertEqual(200, response.status_code)
        return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.get_data(as_text=True)).group(1)

    def test_only_explicit_a_b_receive_history_and_finish_together_without_inventory_effects(self):
        inventory = InventoryService()
        b = inventory.create_computer_case({'asset_tag': 'ATT-B', 'manufacturer': 'Synthetic', 'model': 'B'})
        c = inventory.create_computer_case({'asset_tag': 'ATT-C', 'manufacturer': 'Synthetic', 'model': 'C'})
        order = self.open_order(1805)
        a = self.register(order, actions=[self.plan(action='INSPECIONAR')])
        second = self.register(order, identity=b.id, actions=[self.plan(action='INSPECIONAR')])
        for identity, count in ((self.ids['COMPUTER_CASE'], 1), (b.id, 1), (c.id, 0)):
            self.assertEqual(count, len(self.service.list_history('COMPUTER_CASE', identity, self.actor())))
        self.ready(order, a); self.ready(order, second)
        before = snapshot()
        self.assertIsNone(self.row(a.id)['completed_at'])
        self.finish(order)
        after = snapshot()
        for table in before:
            if table not in ('ordem_servico', 'os_atendimento'):
                self.assertEqual(before[table], after[table], table)
        with Session(db.engine) as reader:
            current = reader.get(ServiceOrder, order.id)
            rows = list(reader.scalars(sa.select(ServiceOrderAttendance).where(ServiceOrderAttendance.service_order_id == order.id)))
            self.assertEqual(ServiceOrderStatus.FINALIZADA, current.status)
            self.assertTrue(all(row.completed_at == current.closed_at for row in rows))
            self.assertEqual({'SEM_PROBLEMA'}, {row.result_code.value for row in rows})
        self.observations.append({'targets_a_b_only': True, 'unselected_c': c.id, 'one_atomic_completion': True})

    def test_all_four_targets_infrastructure_without_fictitious_case(self):
        for code, kind, component, action in ((1801, 'LABORATORY', 'ELETRICA', 'REPARAR'),
            (2801, 'WORKSTATION', 'ELETRICA', 'REPARAR'), (3801, 'COMPUTER_CASE', 'GABINETE', 'LIMPAR'),
            (4801, 'MONITOR', 'MONITOR', 'LIMPAR')):
            with self.subTest(kind=kind):
                order = self.open_order(code)
                row = self.register(order, kind, actions=[self.plan(component, action)])
                self.ready(order, row)
                self.finish(order)
                durable = self.row(row.id)
                self.assertIsNotNone(durable['completed_at'])
                if kind != 'COMPUTER_CASE': self.assertIsNone(durable['computer_case_id'])
                self.assertIsNone(durable['completion_collection_id'])
                self.assertIsNone(durable['resulting_power_supply'])

    def test_invalid_targets_pairs_and_forged_control_fields_leave_no_effects(self):
        order = self.open_order()
        base = {'target_type': 'COMPUTER_CASE', 'target_id': self.ids['COMPUTER_CASE'], 'actions': [self.plan()]}
        attempts = [dict(base, required_behavior='REGISTRO'), dict(base, completed_at='forged'),
            dict(base, context={}), dict(base, reference_configuration_id=1), dict(base, target_id=True),
            dict(base, target_id=999999), dict(base, target_type='MONITOR', target_id=self.ids['MONITOR']),
            dict(base, actions=[self.plan(action='REPARAR')]), dict(base, actions=[self.plan(executada=True)]),
            dict(base, actions=[self.plan(quantidade_prevista=False)])]
        before = snapshot()
        for data in attempts:
            with self.subTest(data=data):
                with self.assertRaises(ValueError): self.service.register_attendance(order.id, self.actor(), data)
                self.assertEqual(before, snapshot())
        self.register(order)
        before = snapshot()
        with self.assertRaisesRegex(ValueError, 'already explicitly'): self.register(order)
        self.assertEqual(before, snapshot())

    def test_draft_missing_data_and_naive_dates_never_infer_completion(self):
        order = self.open_order(); row = self.register(order)
        before = snapshot()
        with self.assertRaisesRegex(ValueError, 'Complete all existing'): self.finish(order)
        self.assertEqual(before, snapshot())
        for data in ({'serviced_at': '2026-11-14T09:00:00'}, {'serviced_at': '2099-01-01T00:00:00+00:00'},
            {'responsible_technician_id': self.ids['users'][1]}, {'result_code': 'UNKNOWN'},
            {'actions': []}, {'execution': [{'sequencia': 1, 'prevista': False}]}):
            with self.assertRaises(ValueError): self.service.update_attendance_draft(order.id, row.id, self.actor(), data)
            self.assertEqual(before, snapshot())
        self.ready(order, row)
        self.assertIsNone(self.row(row.id)['completed_at'])
        self.assertEqual(ServiceOrderStatus.ABERTA, self.orders.get_service_order(order.id).status)

    def test_append_preserves_plan_sequence_and_audits_without_implying_execution(self):
        order = self.open_order(3802)
        row = self.register(order, actions=[self.plan(action='DIAGNOSTICAR', quantidade_prevista=2)])
        original = deepcopy(row.actions)
        self.service.extend_attendance(order.id, row.id, self.actor(), {
            'reason': 'Additional inspection explicitly requested', 'actions': [self.plan(action='INSPECIONAR')]})
        durable = self.row(row.id)
        self.assertEqual(original, durable['actions'][:1])
        added = durable['actions'][1]
        self.assertEqual(2, added['sequencia']); self.assertIsNone(added['executada'])
        self.assertEqual(self.ids['users'][0], added['adicionada_por_id'])
        self.assertIsNotNone(datetime.fromisoformat(added['adicionada_em']).utcoffset())
        self.assertTrue(added['motivo_acrescimo'])
        before = snapshot()
        with self.assertRaises(ValueError): self.service.extend_attendance(order.id, row.id, self.actor(), {'reason': '', 'actions': [self.plan(action='INSPECIONAR')]})
        self.assertEqual(before, snapshot())

    def test_execution_quantities_and_differences_require_justification_preserving_plan(self):
        order = self.open_order(); row = self.register(order, actions=[self.plan(quantidade_prevista=2)])
        before = snapshot()
        for execution in ({'executada': True, 'quantidade_executada': 0}, {'executada': False, 'quantidade_executada': 1},
            {'executada': 'true'}, {'executada': True, 'quantidade_executada': 1}, {'executada': False}, {'executada': True, 'quantidade_executada': True}):
            with self.assertRaises(ValueError): self.service.update_attendance_draft(order.id, row.id, self.actor(), {'execution': [{'sequencia': 1, **execution}]})
            self.assertEqual(before, snapshot())
        self.ready(order, row, execution=[{'sequencia': 1, 'executada': False, 'quantidade_executada': 0,
            'justificativa': 'Synthetic change in scope; no cleaning needed'}])
        self.finish(order)
        action = self.row(row.id)['actions'][0]
        self.assertTrue(action['prevista']); self.assertEqual(2, action['quantidade_prevista'])
        self.assertFalse(action['executada']); self.assertEqual(0, action['quantidade_executada'])

    def test_context_is_frozen_after_movement_and_supplements_append_before_after(self):
        inventory = InventoryService()
        case = db.session.get(ComputerCase, self.ids['COMPUTER_CASE'])
        station = db.session.get(Workstation, self.ids['WORKSTATION'])
        inventory.assign_computer_case_to_workstation(case, station, self.actor(), {'movement_reason': 'Synthetic inclusion'})
        order = self.open_order(); row = self.register(order)
        original = deepcopy(row.context)
        inventory.unassign_computer_case_from_workstation(station, self.actor(), {
            'movement_reason': 'Synthetic removal', 'operational_status': 'FUNCIONAL_DESALOCADO'})
        self.assertEqual(original, self.row(row.id)['context'])
        self.assertEqual({}, self.service.current_context('COMPUTER_CASE', case.id, self.actor()))
        self.service.complement_context(order.id, row.id, self.actor(), {'context': {}, 'origin': 'Technical observation', 'reason': 'Now attended off station'})
        context = self.row(row.id)['context']
        self.assertEqual(original, {key:value for key,value in context.items() if key != 'complementos'})
        event = context['complementos'][0]
        self.assertEqual(original, event['antes']); self.assertEqual({}, event['depois'])
        self.assertEqual(self.ids['users'][0], event['autor_id'])
        self.assertIsNotNone(datetime.fromisoformat(event['registrado_em']).utcoffset())
        before = snapshot()
        with self.assertRaises(ValueError): self.service.complement_context(order.id, row.id, self.actor(), {'context': {'estacao_id': 999999}, 'origin': 'Declared', 'reason': 'Invalid'})
        self.assertEqual(before, snapshot())
        self.ready(order, row); self.finish(order)
        with self.assertRaises(ValueError): self.service.complement_context(order.id, row.id, self.actor(), {'context': {}, 'origin': 'Changed', 'reason': 'Terminal'})

    def test_each_write_and_finish_rolls_back_after_flush_then_recovers(self):
        for operation in ('register', 'draft', 'extend', 'context', 'finish'):
            with self.subTest(operation=operation):
                order = self.open_order(3802)
                row = None if operation == 'register' else self.register(order, actions=[self.plan(action='DIAGNOSTICAR')])
                if operation == 'finish': self.ready(order, row)
                calls = {'register': lambda: self.register(order, actions=[self.plan(action='DIAGNOSTICAR')]),
                    'draft': lambda: self.ready(order, row),
                    'extend': lambda: self.service.extend_attendance(order.id, row.id, self.actor(), {'reason': 'Synthetic', 'actions': [self.plan(action='INSPECIONAR')]}),
                    'context': lambda: self.service.complement_context(order.id, row.id, self.actor(), {'context': {'laboratorio_id': self.ids['LABORATORY']}, 'origin': 'Declared', 'reason': 'Synthetic'}),
                    'finish': lambda: self.finish(order)}
                repository = self.orders.service_order_repository if operation == 'finish' else self.service.orders
                before = snapshot()
                def fail(*args): db.session.flush(); raise RuntimeError('Synthetic post-flush failure')
                with patch.object(repository, 'commit', side_effect=fail):
                    with self.assertRaisesRegex(RuntimeError, 'post-flush'): calls[operation]()
                self.assertEqual(before, snapshot())
                calls[operation]()

    def test_terminal_state_and_current_execution_are_reloaded(self):
        order = self.open_order(); row = self.register(order); self.ready(order, row)
        with self.app.app_context():
            current = db.session.get(ServiceOrderAttendance, row.id)
            current.actions = [{**item, 'executada': None} for item in current.actions]
            db.session.commit(); db.session.remove()
        before = snapshot()
        with self.assertRaisesRegex(ValueError, 'execution results'): self.finish(order)
        self.assertEqual(before, snapshot())
        self.ready(order, row)
        with self.app.app_context():
            self.orders.cancel_service_order(db.session.get(ServiceOrder, order.id), self.actor(), 'Synthetic terminal')
            db.session.remove()
        before = snapshot()
        with self.assertRaises(ValueError): self.ready(order, row)
        with self.assertRaises(ValueError): self.finish(order)
        self.assertEqual(before, snapshot())

    def test_pending_caller_work_is_preserved_for_each_api_and_explicit_decision(self):
        order = self.open_order(3802)
        row = self.register(order, actions=[self.plan(action='DIAGNOSTICAR')])
        for api in ('bulk_save_objects', 'bulk_insert_mappings', 'bulk_update_mappings', 'new', 'explicit'):
            for operation in ('register', 'draft', 'extend', 'context', 'finish'):
                for decision in ('commit', 'rollback'):
                    with self.subTest(api=api, operation=operation, decision=decision):
                        actor, order_id, row_id = self.actor(), order.id, row.id
                        marker = 'ATT-' + api + '-' + operation + '-' + decision
                        session = db.session()
                        values = dict(code=marker, name=marker, pavilion='Synthetic', active=True)
                        if api == 'bulk_save_objects': session.bulk_save_objects([Laboratory(**values)])
                        elif api == 'bulk_insert_mappings': session.bulk_insert_mappings(Laboratory, [values])
                        elif api == 'bulk_update_mappings': session.bulk_update_mappings(Laboratory, [{'id': self.ids['LABORATORY'], 'name': marker}])
                        elif api == 'new': session.add(Laboratory(**values))
                        else: session.rollback(); session.begin()
                        transaction = session.get_transaction()
                        expired = set(sa.inspect(order).expired_attributes)
                        before_attendance = self.row(row_id)
                        # Resolve identities and actor before patching; no attribute
                        # refresh in test argument evaluation may invoke flush.
                        methods = {'register': lambda: self.service.register_attendance(order_id, actor, {}),
                            'draft': lambda: self.service.update_attendance_draft(order_id, row_id, actor, {}),
                            'extend': lambda: self.service.extend_attendance(order_id, row_id, actor, {}),
                            'context': lambda: self.service.complement_context(order_id, row_id, actor, {}),
                            'finish': lambda: self.orders.finish_service_order(order, actor, {})}
                        with patch.object(session, 'flush', side_effect=AssertionError('Caller flush')), \
                             patch.object(session, 'commit', side_effect=AssertionError('Caller commit')), \
                             patch.object(session, 'rollback', side_effect=AssertionError('Caller rollback')):
                            with self.assertRaisesRegex(ValueError, 'pending Session work'): methods[operation]()
                        self.assertIs(transaction, session.get_transaction())
                        self.assertEqual(expired, set(sa.inspect(order).expired_attributes))
                        self.assertEqual(before_attendance, self.row(row_id))
                        getattr(session, decision)()
                        with Session(db.engine) as reader:
                            found = reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == marker))
                            self.assertEqual(int(decision == 'commit' and api != 'explicit'), found)
        self.ready(order, row); self.finish(order)

    def test_http_structured_forms_csrf_roles_and_no_control_field_injection(self):
        order = self.open_order(); client = self.client(); token = self.token(client, order)
        path = f'/service-orders/{order.id}/attendances'
        data = {'target_type': 'COMPUTER_CASE', 'target_id': self.ids['COMPUTER_CASE'], 'planned_pairs': 'GABINETE:LIMPAR',
            'planflag_GABINETE:LIMPAR': 'true', 'planquantity_GABINETE:LIMPAR': '1'}
        self.assertEqual(400, client.post(path, data=data).status_code)
        before = snapshot()
        self.assertEqual(400, client.post(path, data={**data, 'csrf_token': token, 'completed_at': 'forged'}).status_code)  # vigente: campo controlado dá 400
        self.assertEqual(before, snapshot())
        self.assertEqual(302, client.post(path, data={**data, 'csrf_token': token}).status_code)
        rows = self.service.list_for_order(order.id, self.actor()); self.assertEqual(1, len(rows)); row = rows[0]
        draft_path = path + f'/{row.id}/draft'
        fields = {'csrf_token': token, 'responsible_technician_id': self.ids['users'][0], 'serviced_at': '2026-11-14T09:00:00-03:00',
            'result_code': 'SEM_PROBLEMA', 'result_description': 'Synthetic successful HTTP inspection', 'executed_1': 'true', 'quantity_1': '1'}
        self.assertEqual(302, client.post(draft_path, data=fields).status_code)
        self.assertIsNone(self.row(row.id)['completed_at'])
        self.assertEqual(302, client.post(f'/service-orders/{order.id}/finish', data={
            'csrf_token': token, 'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'}).status_code)
        self.assertIsNotNone(self.row(row.id)['completed_at'])
        history = '/service-orders/history?target_type=COMPUTER_CASE&target_id=' + str(self.ids['COMPUTER_CASE'])
        self.assertEqual(200, client.get(history).status_code)
        coordinator = self.client(1); token2 = self.token(coordinator, order)
        self.assertEqual(403, coordinator.post(draft_path, data={'csrf_token': token2}).status_code)
        self.assertEqual(200, coordinator.get(history).status_code)
        professor = self.client(2)
        self.assertEqual(403, professor.get(history).status_code)
        anonymous = self.app.test_client()
        from flask import g
        g.pop('_login_user', None)
        self.assertEqual(302, anonymous.get(history).status_code)

    def test_partial_http_draft_and_historical_responsibility_are_not_silently_cleared(self):
        order = self.open_order(); row = self.register(order); self.ready(order, row)
        other = Usuario(nome='Synthetic second technician', email='second-attendance@example.invalid',
            perfil=PerfilUsuario.TECNICO, ativo=True, senha_hash='unused')
        db.session.add(other); db.session.commit(); other_id = other.id
        historical_id = self.ids['users'][0]
        original = db.session.get(Usuario, historical_id); original.ativo = False; db.session.commit()
        from flask import g
        g.pop('_login_user', None); g.pop('csrf_token', None)
        client = self.app.test_client()
        with client.session_transaction() as browser: browser['_user_id'] = str(other_id); browser['_fresh'] = True
        token = self.token(client, order)
        html = client.get(f'/service-orders/{order.id}?step=service').get_data(as_text=True)
        self.assertIn(f'<option value="{historical_id}" selected>', html)
        before = self.row(row.id)
        path = f'/service-orders/{order.id}/attendances/{row.id}/draft'
        self.assertEqual(302, client.post(path, data={'csrf_token': token,
            'result_description': 'Synthetic amended report'}).status_code)
        saved = self.row(row.id)
        for name in ('responsible_technician_id', 'serviced_at', 'result_code', 'actions'):
            self.assertEqual(before[name], saved[name])
        self.assertEqual(302, client.post(path, data={'csrf_token': token, 'responsible_technician_id': historical_id}).status_code)
        self.assertEqual(historical_id, self.row(row.id)['responsible_technician_id'])
        self.assertEqual(302, client.post(f'/service-orders/{order.id}/finish', data={
            'csrf_token': token, 'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'}).status_code)
        self.assertIsNotNone(self.row(row.id)['completed_at'])
        with Session(db.engine) as reader:
            self.assertEqual(other_id, reader.get(ServiceOrder, order.id).closed_by_id)

    def test_responsible_identity_types_reject_before_narrative_and_preserve_contract(self):
        order = self.open_order(); row = self.register(order); self.ready(order, row)
        historical_id = self.ids['users'][0]
        self.assertEqual(1, historical_id)  # True and 1.0 compare equal to this real FK.
        executor = Usuario(nome='Synthetic identity executor', email='identity-executor@example.invalid',
            perfil=PerfilUsuario.TECNICO, ativo=True, senha_hash='unused')
        db.session.add(executor); db.session.commit(); executor_id = executor.id
        historical = db.session.get(Usuario, historical_id)
        historical.ativo = False; db.session.commit()
        for invalid in (True, 1.0):
            with self.subTest(input_type=type(invalid).__name__):
                before = snapshot()
                error = None
                try:
                    self.service.update_attendance_draft(order.id, row.id, executor, {
                        'responsible_technician_id': invalid,
                        'result_description': 'Must not persist invalid ' + type(invalid).__name__})
                except ValueError as caught:
                    error = caught
                saved = self.row(row.id)
                self.observations.append({'input_type': type(invalid).__name__,
                    'exception': type(error).__name__ if error else None,
                    'database_unchanged': before == snapshot(), 'persisted_description': saved['result_description'],
                    'persisted_responsible_id': saved['responsible_technician_id']})
                self.assertIsInstance(error, ValueError)
                self.assertIn('positive integer', str(error))
                self.assertEqual(before, snapshot())
            # An unchanged integer historical assignment remains legal even
            # though the assignee is inactive; the executor is independently active.
            self.service.update_attendance_draft(order.id, row.id, executor, {
                'responsible_technician_id': historical_id,
                'result_description': 'Valid recovery after ' + type(invalid).__name__})
            self.assertEqual(historical_id, self.row(row.id)['responsible_technician_id'])
            self.assertEqual('Valid recovery after ' + type(invalid).__name__, self.row(row.id)['result_description'])
        self.service.update_attendance_draft(order.id, row.id, executor, {'responsible_technician_id': None})
        self.assertIsNone(self.row(row.id)['responsible_technician_id'])
        self.assertIsNone(self.row(row.id)['completed_at'])
        self.service.update_attendance_draft(order.id, row.id, executor, {'responsible_technician_id': executor_id})
        self.assertEqual(executor_id, self.row(row.id)['responsible_technician_id'])
        before = snapshot()
        with self.assertRaisesRegex(ValueError, 'active technician'):
            self.service.update_attendance_draft(order.id, row.id, executor, {
                'responsible_technician_id': self.ids['users'][1], 'result_description': 'Denied coordinator assignment'})
        self.assertEqual(before, snapshot())
        self.orders.finish_service_order(order, executor, {'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'})
        self.assertIsNotNone(self.row(row.id)['completed_at'])

    def test_inactive_transient_coordinator_and_professor_cannot_execute(self):
        order = self.open_order()
        before = snapshot()
        for actor in (None, self.actor(1), self.actor(2), Usuario(id=999, perfil=PerfilUsuario.TECNICO, ativo=True)):
            with self.assertRaises(PermissionError): self.service.register_attendance(order.id, actor, {})
            self.assertEqual(before, snapshot())
        actor = self.actor(); actor.ativo = False; db.session.commit()
        with self.assertRaises(PermissionError): self.service.register_attendance(order.id, actor, {})

    def test_observable_and_power_supply_never_use_record_workflow(self):
        for code in (3803, 3804, 3805, 3806):
            order = self.open_order(code); before = snapshot()
            with self.assertRaises(ValueError): self.register(order)
            with self.assertRaises(ValueError): self.finish(order)
            self.assertEqual(before, snapshot())

    def test_finish_rejects_control_payload_without_concluding_ready_targets(self):
        order = self.open_order(); row = self.register(order); self.ready(order, row)
        data = {'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'}
        before = snapshot()
        for name, value in (('completed_at', '2026-11-14T00:00:00Z'), ('completion_collection_id', 1),
            ('intervention_at', '2026-11-14T00:00:00Z'), ('actions', []), ('closed_by_id', self.ids['users'][1]),
            ('required_behavior', 'REGISTRO'), ('proposed_power_supply_model', 'Forged')):
            with self.subTest(field=name):
                with self.assertRaises(ValueError): self.orders.finish_service_order(order, self.actor(), {**data, name:value})
                self.assertEqual(before, snapshot())
        self.finish(order)

    def test_local_duplicate_registration_race_has_one_effective_inclusion(self):
        order = self.open_order(); order_id = order.id
        actor_id = self.ids['users'][0]; case_id = self.ids['COMPUTER_CASE']
        db.session.remove()
        started = threading.Event(); release = threading.Event(); results = []; errors = []
        def worker(first):
            try:
                with self.app.app_context():
                    service = ServiceOrderAttendanceService()
                    original = service.repository.add
                    def pause(row):
                        original(row); db.session.flush(); started.set()
                        if not release.wait(10): raise AssertionError('Second participant never synchronized')
                    if first:
                        with patch.object(service.repository, 'add', side_effect=pause):
                            service.register_attendance(order_id, db.session.get(Usuario, actor_id), {
                                'target_type': 'COMPUTER_CASE', 'target_id': case_id, 'actions': [self.plan()]})
                        results.append('included')
                    else:
                        if not started.wait(10): raise AssertionError('First participant never synchronized')
                        # Synchronize at the attempted case lock, not by sleeping.
                        # Vigente: a OS é travada primeiro; sinaliza a tentativa de trava da OS (bloqueia até o outro confirmar).
                        original_lock = service.lock_order
                        def attempting(*args, **kwargs): release.set(); return original_lock(*args, **kwargs)
                        with patch.object(service, 'lock_order', side_effect=attempting):
                            try:
                                service.register_attendance(order_id, db.session.get(Usuario, actor_id), {
                                    'target_type': 'COMPUTER_CASE', 'target_id': case_id, 'actions': [self.plan()]})
                            except ValueError as error:
                                self.assertIn('already explicitly', str(error)); results.append('conflict')
                            else: raise AssertionError('Duplicate registration was admitted')
                    db.session.remove()
            except BaseException as error: errors.append(repr(error)); release.set()
        threads = [threading.Thread(target=worker, args=(value,)) for value in (True, False)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(15)
        self.assertFalse(any(thread.is_alive() for thread in threads)); self.assertEqual([], errors)
        self.assertCountEqual(['included', 'conflict'], results)
        with Session(db.engine) as reader:
            self.assertEqual(1, reader.scalar(sa.select(sa.func.count()).select_from(ServiceOrderAttendance)
                .where(ServiceOrderAttendance.service_order_id == order_id)))
        self.observations.append({'independent_sessions': True, 'events_not_sleeps': True, 'results': results})

    def test_draft_waiting_for_finish_rejects_terminal_and_session_recovers(self):
        order = self.open_order(); row = self.register(order); self.ready(order, row)
        order_id, row_id, actor_id = order.id, row.id, self.ids['users'][0]
        db.session.remove()
        flushed = threading.Event(); release = threading.Event(); outcomes = []; errors = []
        def finish():
            try:
                with self.app.app_context():
                    service = ServiceOrderService()
                    commit = service.service_order_repository.commit
                    def pause(value):
                        db.session.flush(); flushed.set()
                        if not release.wait(10): raise AssertionError('Draft participant did not arrive')
                        return commit(value)
                    with patch.object(service.service_order_repository, 'commit', side_effect=pause):
                        service.finish_service_order(db.session.get(ServiceOrder, order_id), db.session.get(Usuario, actor_id),
                            {'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'})
                    outcomes.append('finished'); db.session.remove()
            except BaseException as error: errors.append(repr(error)); release.set()
        def draft():
            try:
                if not flushed.wait(10): raise AssertionError('Finishing participant did not arrive')
                with self.app.app_context():
                    service = ServiceOrderAttendanceService()
                    original = service.lock_order  # vigente: a OS é travada antes dos gabinetes
                    def arrival(*args, **kwargs): release.set(); return original(*args, **kwargs)
                    with patch.object(service, 'lock_order', side_effect=arrival):
                        with self.assertRaisesRegex(ValueError, 'Terminal'):
                            service.update_attendance_draft(order_id, row_id, db.session.get(Usuario, actor_id),
                                {'result_description': 'Must never replace the finished report'})
                    self.assertTrue(db.session().is_active)
                    self.assertEqual(1, db.session.scalar(sa.select(sa.func.count()).select_from(ServiceOrderAttendance)
                        .where(ServiceOrderAttendance.service_order_id == order_id)))
                    outcomes.append('terminal rejection'); db.session.remove()
            except BaseException as error: errors.append(repr(error)); release.set()
        threads = [threading.Thread(target=method) for method in (finish, draft)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(15)
        self.assertFalse(any(thread.is_alive() for thread in threads)); self.assertEqual([], errors)
        self.assertCountEqual(['finished', 'terminal rejection'], outcomes)
        self.assertEqual('Synthetic inspection completed without problem', self.row(row_id)['result_description'])
        self.assertIsNotNone(self.row(row_id)['completed_at'])
        self.observations.append({'synchronization': 'events before case lock and after flush', 'outcomes': outcomes})

    def test_new_case_discovered_after_os_lock_is_rejected_without_lock_inversion(self):
        order = self.open_order(1805); order_id, actor_id = order.id, self.ids['users'][0]
        case_id = self.ids['COMPUTER_CASE']
        db.session.remove()
        staged = threading.Event(); release = threading.Event(); errors = []; results = []
        def include():
            try:
                with self.app.app_context():
                    service = ServiceOrderAttendanceService(); add = service.repository.add
                    def pause(row):
                        add(row); db.session.flush(); staged.set()
                        if not release.wait(10): raise AssertionError('Finishing participant did not arrive')
                    with patch.object(service.repository, 'add', side_effect=pause):
                        service.register_attendance(order_id, db.session.get(Usuario, actor_id), {
                            'target_type': 'COMPUTER_CASE', 'target_id': case_id, 'actions': [self.plan(action='INSPECIONAR')]})
                    results.append('registered'); db.session.remove()
            except BaseException as error: errors.append(repr(error)); release.set()
        worker = threading.Thread(target=include); worker.start()
        self.assertTrue(staged.wait(10))
        service = ServiceOrderAttendanceService(); lock = service.lock_order
        def arrived(*args, **kwargs):
            release.set(); return lock(*args, **kwargs)  # vigente: a OS é travada primeiro; sinal na tentativa
        with patch.object(service, 'lock_order', side_effect=arrived), \
             patch('app.services.service_order_service.ServiceOrderAttendanceService', return_value=service):
            with self.assertRaisesRegex(ValueError, 'targets changed|Complete all existing attendances'):  # vigente: após a trava, o novo atendimento incompleto barra a conclusão
                self.orders.finish_service_order(db.session.get(ServiceOrder, order_id), self.actor(),
                    {'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'})
        worker.join(15); self.assertFalse(worker.is_alive()); self.assertEqual([], errors)
        self.assertEqual(['registered'], results)
        with Session(db.engine) as reader:
            self.assertEqual(ServiceOrderStatus.ABERTA, reader.get(ServiceOrder, order_id).status)
            current = reader.scalar(sa.select(ServiceOrderAttendance).where(ServiceOrderAttendance.service_order_id == order_id))
            self.assertIsNone(current.completed_at)
            identity = current.id
        row = db.session.get(ServiceOrderAttendance, identity)
        self.ready(db.session.get(ServiceOrder, order_id), row)
        self.finish(db.session.get(ServiceOrder, order_id))
        self.observations.append({'new_case_set_rejected': True, 'no_lock_inversion_or_partial_completion': True,
            'explicit_later_valid_finish': True})
