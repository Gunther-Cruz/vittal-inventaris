"""Independent technical ticket resolution and retained history in PostgreSQL."""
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
from app.domain.enums import PerfilUsuario, TicketHistoryEvent, TicketStatus, ServiceOrderStatus
from app.domain.models import Ticket, TicketHistory, Usuario, Laboratory, ComputerCase, Workstation, ServiceOrder
from app.extensions import db
from app.services.inventory_service import InventoryService
from app.services.service_order_service import ServiceOrderService
from app.services.ticket_service import TicketService
from tests.test_service_order_structures import seed_reference_rows, snapshot
from tests.attendance_support import complete_own_asset_attendance


def seed_ticket_fixture():
    ids = seed_reference_rows()
    inventory = InventoryService()
    actor = db.session.get(Usuario, ids['users'][0])
    case = db.session.get(ComputerCase, ids['cases'][0])
    station = db.session.get(Workstation, ids['station'])
    inventory.assign_computer_case_to_workstation(case, station, actor, {'movement_reason': 'Synthetic initial install'})
    ticket = TicketService().open_public_ticket({'scope': 'COMPUTER_CASE', 'workstation_id': ids['station'],
        'computer_case_id': ids['cases'][0], 'requester_name': 'Synthetic requester',
        'requester_email': 'synthetic@ifrs.edu.br', 'description': 'Synthetic broken case A'})
    order = ServiceOrderService().create_for_ticket(ticket, actor, {'problem_type_id': ids['types'][0], 'maintenance_type': 'CORRETIVA'})
    ids.update(ticket=ticket.id, order=order.id)
    db.session.remove()
    return ids


class TicketResolutionTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing', env_file=None)
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name != 'postgresql':
            self.skipTest('Run with the dedicated PostgreSQL harness for persistence contracts.')
        db.create_all()
        self.observations = []
        self.addCleanup(self.cleanup)
        self.ids = seed_ticket_fixture()
        self.service = TicketService()

    def cleanup(self):
        directory = os.environ.get('VITTAL_TICKET_EVIDENCE')
        if directory:
            def safe(value):
                if isinstance(value, dict):
                    return {key: '<omitted>' if key == 'senha_hash' else safe(item) for key, item in value.items()}
                if isinstance(value, (list, tuple)):
                    return [safe(item) for item in value]
                return value
            (Path(directory) / (self._testMethodName + '.json')).write_text(json.dumps(safe(self.observations), indent=2, default=str), encoding='utf-8')
        db.session.remove()
        db.drop_all()

    def rows(self):
        return db.session.get(Ticket, self.ids['ticket']), db.session.get(Usuario, self.ids['users'][0])

    def durable(self):
        with Session(db.engine) as reader:
            ticket = reader.get(Ticket, self.ids['ticket'])
            events = list(reader.scalars(sa.select(TicketHistory).where(TicketHistory.ticket_id == ticket.id).order_by(TicketHistory.id)))
            return {'status': ticket.status, 'closed_at': ticket.closed_at, 'assigned': ticket.assigned_to_user_id,
                    'events': [(row.event_type, row.description, row.created_by_user_id, row.created_at, row.new_status) for row in events]}

    def test_resolution_single_commit_exact_timestamp_and_no_reassignment(self):
        ticket, actor = self.rows()
        before = snapshot()
        # Preserve the original assignee even when another technician resolves.
        resolver = db.session.get(Usuario, self.ids['users'][1])
        original = db.session().commit
        with patch.object(db.session(), 'commit', wraps=original) as commit, \
             patch.object(self.service.history_repository, 'save', side_effect=AssertionError('No partial commit')):
            self.service.resolve_ticket(ticket, resolver, '  Synthetic solution  ')
            self.assertEqual(1, commit.call_count)
        durable = self.durable()
        self.assertEqual(TicketStatus.RESOLVIDO, durable['status'])
        event = durable['events'][-1]
        self.assertEqual((TicketHistoryEvent.RESOLVED, 'Synthetic solution', self.ids['users'][1]), event[:3])
        self.assertEqual(durable['closed_at'], event[3])
        self.assertEqual(TicketStatus.RESOLVIDO, event[4])
        self.assertEqual(self.ids['users'][0], durable['assigned'])
        after = snapshot()
        for name in before:
            if name not in ('chamado', 'historico_chamado'):
                self.assertEqual(before[name], after[name], name)
        self.observations.append({'before': before, 'after': after, 'single_commit': True, 'exact_instant': str(event[3])})

    def test_empty_solution_and_invalid_actors_reject_without_effects_then_recover(self):
        ticket, actor = self.rows()
        for solution in (None, '', '   ', '\t\n', {}, []):
            with self.subTest(solution=solution):
                before = snapshot()
                with self.assertRaisesRegex(ValueError, 'Solution is required'):
                    self.service.resolve_ticket(ticket, actor, solution)
                self.assertEqual(before, snapshot())
        for candidate in (None, object(), Usuario(id=actor.id, nome='Forged transient')):
            with self.assertRaises(PermissionError):
                self.service.resolve_ticket(ticket, candidate, 'Synthetic')
        for role, active in ((PerfilUsuario.COORDENADOR, True), (PerfilUsuario.PROFESSOR, True), (PerfilUsuario.TECNICO, False)):
            actor.perfil, actor.ativo = role, active
            db.session.commit()
            before = snapshot()
            with self.assertRaises(PermissionError):
                self.service.resolve_ticket(ticket, actor, 'Denied')
            self.assertEqual(before, snapshot())
        actor.perfil, actor.ativo = PerfilUsuario.TECNICO, True
        db.session.commit()
        self.service.resolve_ticket(ticket, actor, 'Recovered')
        self.assertEqual(TicketStatus.RESOLVIDO, self.durable()['status'])

    def test_stale_persisted_actor_and_ticket_state_are_refreshed(self):
        ticket, actor = self.rows()
        with db.engine.begin() as writer:
            writer.execute(sa.update(Usuario).where(Usuario.id == self.ids['users'][0]).values(ativo=False))
        with self.assertRaises(PermissionError):
            self.service.resolve_ticket(ticket, actor, 'Denied stale actor')
        with db.engine.begin() as writer:
            writer.execute(sa.update(Usuario).where(Usuario.id == self.ids['users'][0]).values(ativo=True))
            writer.execute(sa.update(Ticket).where(Ticket.id == self.ids['ticket']).values(status=TicketStatus.CANCELADO))
        before = snapshot()
        with self.assertRaisesRegex(ValueError, 'Closed or canceled'):
            self.service.resolve_ticket(ticket, actor, 'Denied stale ticket')
        self.assertEqual(before, snapshot())

    def test_repeated_resolution_and_canceled_ticket_do_not_change_dates_or_events(self):
        ticket, actor = self.rows()
        self.service.resolve_ticket(ticket, actor, 'First resolution')
        before = snapshot()
        with self.assertRaisesRegex(ValueError, 'Closed or canceled'):
            self.service.resolve_ticket(ticket, actor, 'Duplicate')
        self.assertEqual(before, snapshot())
        with db.engine.begin() as writer:
            writer.execute(sa.update(Ticket).where(Ticket.id == self.ids['ticket']).values(status=TicketStatus.CANCELADO))
        before = snapshot()
        with self.assertRaises(ValueError):
            self.service.resolve_ticket(ticket, actor, 'Canceled')
        self.assertEqual(before, snapshot())

    def test_history_failure_after_ticket_flush_rolls_back_and_original_error_recovers(self):
        ticket, actor = self.rows()
        before = snapshot()
        def fail(*args, **kwargs):
            db.session.flush()
            raise RuntimeError('Synthetic history failure')
        with patch.object(self.service, '_add_history', side_effect=fail):
            with self.assertRaisesRegex(RuntimeError, 'Synthetic history failure'):
                self.service.resolve_ticket(ticket, actor, 'Rejected')
        self.assertEqual(before, snapshot())
        self.service.resolve_ticket(ticket, actor, 'Recovered after history failure')
        self.assertEqual(TicketStatus.RESOLVIDO, self.durable()['status'])

    def test_database_event_failure_rolls_back_ticket_and_session_recovers(self):
        ticket, actor = self.rows()
        before = snapshot()
        original = self.service._add_history
        def invalid_event(*args, **kwargs):
            original(*args, **kwargs)
            for row in db.session.new:
                if isinstance(row, TicketHistory):
                    row.created_by_user = None
        with patch.object(self.service, '_add_history', side_effect=invalid_event):
            with self.assertRaises(IntegrityError) as caught:
                self.service.resolve_ticket(ticket, actor, 'Rejected event')
        self.assertEqual('23514', caught.exception.orig.pgcode)
        self.assertEqual('ck_ticket_history_resolution', caught.exception.orig.diag.constraint_name)
        self.assertEqual(before, snapshot())
        self.service.resolve_ticket(ticket, actor, 'Recovered database failure')

    def test_c17_replacement_keeps_order_of_a_open_then_finish_or_cancel_preserves_ticket(self):
        ticket, actor = self.rows()
        second = ServiceOrderService().create_for_ticket(ticket, actor,
            {'problem_type_id': self.ids['types'][0], 'maintenance_type': 'CORRETIVA'})
        second_id = second.id
        complete_own_asset_attendance(db.session.get(ServiceOrder, self.ids['order']), actor)
        inventory = InventoryService()
        station = db.session.get(Workstation, self.ids['station'])
        inventory.unassign_computer_case_from_workstation(station, actor,
            {'operational_status': 'EM_MANUTENCAO', 'movement_reason': 'Synthetic A removed'})
        replacement = db.session.get(ComputerCase, self.ids['cases'][1])
        inventory.assign_computer_case_to_workstation(replacement, station, actor, {'movement_reason': 'Synthetic B installed'})
        self.service.resolve_ticket(ticket, actor, 'Resolved by replacement with B')
        for operation, identity in (('finish', self.ids['order']), ('cancel', second_id)):
            with self.subTest(operation=operation):
                order = db.session.get(ServiceOrder, identity)
                self.assertEqual(ServiceOrderStatus.ABERTA, order.status)
                before = snapshot()
                tickets_before = self.durable()
                if operation == 'finish':
                    ServiceOrderService().finish_service_order(order, actor, {'diagnosis': 'Synthetic A repaired', 'performed_service': 'Synthetic repair'})
                else:
                    ServiceOrderService().cancel_service_order(order, actor, 'Synthetic cancellation')
                self.assertEqual(tickets_before, self.durable())
                after = snapshot()
                for name in before:
                    # Vigente: concluir a OS também conclui seus atendimentos (os_atendimento muda por desenho).
                    if name not in (ServiceOrder.__tablename__, 'os_atendimento'):
                        self.assertEqual(before[name], after[name], name)
                with Session(db.engine) as reader:
                    self.assertEqual(self.ids['cases'][1], reader.get(Workstation, self.ids['station']).current_computer_case_id)
                    self.assertEqual(self.ids['cases'][0], reader.get(ServiceOrder, order.id).computer_case_id)
                self.observations.append({'operation': operation, 'before': before, 'after': after, 'ticket_preserved': True})

    def test_os_finish_and_cancel_do_not_change_unresolved_ticket(self):
        ticket, actor = self.rows()
        order = db.session.get(ServiceOrder, self.ids['order'])
        before = self.durable()
        ServiceOrderService().cancel_service_order(order, actor, 'Unrelated cancellation')
        self.assertEqual(before, self.durable())
        other = db.session.get(ServiceOrder, self.ids['orders'][0])
        other.ticket_id = ticket.id
        db.session.commit()
        complete_own_asset_attendance(other, actor)
        ServiceOrderService().finish_service_order(other, actor, {'diagnosis': 'Synthetic', 'performed_service': 'Synthetic'})
        self.assertEqual(before, self.durable())

    def test_history_retention_parent_delete_and_collection_removal_loaded_or_unloaded(self):
        # A ticket without service-order children proves it is the HISTORY FK
        # blocking deletion, rather than an unrelated order FK.
        _, actor = self.rows()
        ticket = self.service.open_public_ticket({'scope': 'LABORATORY', 'laboratory_id': self.ids['lab'],
            'requester_name': 'Synthetic', 'requester_email': 'synthetic@ifrs.edu.br', 'description': 'History-only parent'})
        self.ids['ticket'] = ticket.id
        self.service.resolve_ticket(ticket, actor, 'Retained resolution')
        for action in ('parent', 'collection', 'child_relation'):
            for loaded in (False, True):
                with self.subTest(action=action, loaded=loaded):
                    db.session.remove()
                    ticket = db.session.get(Ticket, self.ids['ticket'])
                    if loaded:
                        list(ticket.history)
                    before = snapshot()
                    try:
                        if action == 'parent':
                            db.session.delete(ticket)
                        elif action == 'collection':
                            ticket.history = []
                        else:
                            event = db.session.scalar(sa.select(TicketHistory).where(TicketHistory.ticket_id == ticket.id))
                            event.ticket = None
                        with self.assertRaises(IntegrityError) as caught:
                            db.session.commit()
                        self.assertIn(caught.exception.orig.pgcode, ('23503', '23502'))
                        if action == 'parent':
                            self.assertIn('historico_chamado', caught.exception.orig.diag.constraint_name)
                        else:
                            self.assertEqual('id_chamado', caught.exception.orig.diag.column_name)
                        self.observations.append({'action': action, 'loaded': loaded, 'sqlstate': caught.exception.orig.pgcode,
                            'constraint': caught.exception.orig.diag.constraint_name, 'column': caught.exception.orig.diag.column_name})
                    finally:
                        db.session.rollback()
                    self.assertEqual(before, snapshot())
                    self.assertTrue(db.session().is_active)
                    InventoryService().create_laboratory({'code': f'RECOVER-{action}-{loaded}',
                        'name': 'Recovery after retention refusal', 'pavilion': 'Synthetic'})

    def test_pending_bulk_and_orm_caller_work_refused_before_resolution(self):
        for kind in ('new', 'dirty', 'flushed', 'explicit', 'bulk_save_objects', 'bulk_insert_mappings', 'bulk_update_mappings'):
            for decision in ('commit', 'rollback'):
                with self.subTest(kind=kind, decision=decision):
                    db.session.remove()
                    ticket, actor = self.rows()
                    session = db.session()
                    marker = kind + '-' + decision
                    if kind in ('new', 'flushed', 'bulk_save_objects', 'bulk_insert_mappings'):
                        values = dict(code=marker, name=marker, pavilion='Synthetic', active=True)
                        if kind == 'bulk_save_objects':
                            session.bulk_save_objects([Laboratory(**values)])
                        elif kind == 'bulk_insert_mappings':
                            session.bulk_insert_mappings(Laboratory, [values])
                        else:
                            session.add(Laboratory(**values))
                            if kind == 'flushed':
                                session.flush()
                    elif kind == 'bulk_update_mappings':
                        session.bulk_update_mappings(Laboratory, [{'id': self.ids['lab'], 'name': marker}])
                    elif kind == 'dirty':
                        db.session.get(Laboratory, self.ids['lab']).name = marker
                    else:
                        session.rollback()
                        session.begin()
                    before = self.durable()
                    transaction = session.get_transaction()
                    expired = set(sa.inspect(ticket).expired_attributes)
                    with patch.object(self.service.ticket_repository, 'lock_for_resolution') as lock, \
                         patch.object(session, 'commit', side_effect=AssertionError('No caller commit')), \
                         patch.object(session, 'rollback', side_effect=AssertionError('No caller rollback')):
                        with self.assertRaisesRegex(ValueError, 'pending Session work'):
                            self.service.resolve_ticket(ticket, actor, 'Must not run')
                        lock.assert_not_called()
                    self.assertIs(transaction, session.get_transaction())
                    self.assertEqual(expired, set(sa.inspect(ticket).expired_attributes))
                    self.assertEqual(before, self.durable())
                    if kind != 'explicit':
                        self.assertEqual(1, session.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == marker)))
                        with Session(db.engine) as reader:
                            self.assertEqual(0, reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == marker)))
                    getattr(session, decision)()
                    with Session(db.engine) as reader:
                        count = reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == marker))
                        self.assertEqual(int(decision == 'commit' and kind != 'explicit'), count)
        ticket, actor = self.rows()
        self.service.resolve_ticket(ticket, actor, 'Recovered after caller decisions')

    def test_idle_session_with_detached_persisted_inputs_is_accepted(self):
        ticket, actor = self.rows()
        db.session.expunge_all()
        db.session.rollback()
        self.assertIsNone(db.session().get_transaction())
        self.service.resolve_ticket(ticket, actor, 'Idle session')
        self.assertEqual(TicketStatus.RESOLVIDO, self.durable()['status'])

    def test_http_c20_trusted_actor_and_public_solution_is_not_exposed(self):
        client = self.app.test_client()
        path = f'/tickets/{self.ids["ticket"]}'
        with client.session_transaction() as browser:
            browser['_user_id'] = str(self.ids['users'][0])
            browser['_fresh'] = True
        response = client.get(path)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.get_data(as_text=True)).group(1)
        self.assertIn('name="solution"', response.get_data(as_text=True))
        before = snapshot()
        self.assertEqual(400, client.post(path + '/resolve', data={'solution': 'No CSRF'}).status_code)
        self.assertEqual(before, snapshot())
        response = client.post(path + '/resolve', data={'solution': 'PRIVATE-SOLUTION-SYNTHETIC', 'csrf_token': token,
            'technician_id': self.ids['users'][1], 'created_by_user_id': self.ids['users'][1], 'closed_at': '1900-01-01',
            'created_at': '1900-01-01', 'status': 'ABERTO'})
        self.assertEqual(302, response.status_code)
        event = self.durable()['events'][-1]
        self.assertEqual(self.ids['users'][0], event[2])
        self.assertNotEqual(1900, event[3].year)
        protocol = db.session.get(Ticket, self.ids['ticket']).protocol
        from flask import g
        g.pop('_login_user', None)
        public = self.app.test_client()
        response = public.get('/tickets/' + protocol + '/public')
        self.assertEqual(200, response.status_code)
        self.assertNotIn(b'PRIVATE-SOLUTION-SYNTHETIC', response.data)
        self.assertNotIn(b'RESOLVED', response.data)

    def test_non_technicians_and_inactive_actor_cannot_use_http_resolution(self):
        from flask import g
        for role, active in ((PerfilUsuario.COORDENADOR, True), (PerfilUsuario.PROFESSOR, True), (PerfilUsuario.TECNICO, False)):
            actor = db.session.get(Usuario, self.ids['users'][0])
            actor.perfil, actor.ativo = role, active
            db.session.commit()
            g.pop('_login_user', None)
            g.pop('csrf_token', None)
            client = self.app.test_client()
            with client.session_transaction() as browser:
                browser['_user_id'] = str(self.ids['users'][0])
                browser['_fresh'] = True
            # A signed token avoids confusing a CSRF failure with authorization.
            from itsdangerous import URLSafeTimedSerializer
            raw = 'synthetic-csrf-token'
            with client.session_transaction() as browser:
                browser['csrf_token'] = raw
            token = URLSafeTimedSerializer(self.app.secret_key, salt='wtf-csrf-token').dumps(raw)
            before = snapshot()
            response = client.post(f'/tickets/{self.ids["ticket"]}/resolve', data={'solution': 'Denied', 'csrf_token': token})
            if active:
                self.assertEqual(403, response.status_code)
            else:
                self.assertIn(response.status_code, (302, 403))
            self.assertEqual(before, snapshot())

    def test_public_events_nullable_actor_and_administrative_closed_code_preserved(self):
        ticket, actor = self.rows()
        initial = self.durable()['events'][0]
        self.assertEqual(TicketHistoryEvent.OPENED, initial[0])
        self.assertIsNone(initial[2])
        coordinator = db.session.get(Usuario, self.ids['users'][1])
        coordinator.perfil = PerfilUsuario.COORDENADOR
        db.session.commit()
        self.service.close_ticket_by_coordinator(ticket, coordinator, 'Administrative exception')
        event = self.durable()['events'][-1]
        self.assertEqual(TicketHistoryEvent.CLOSED, event[0])
        self.assertEqual('Administrative exception', event[1])

