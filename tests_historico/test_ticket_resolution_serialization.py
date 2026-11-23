from app.domain.enums import ServiceBehavior, ServiceOrderOrigin
"""R11-01: cooperating ticket writers reject stale terminal state."""
import json
import os
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import db
from app.domain.enums import PerfilUsuario, ProblemScope, TicketStatus, TicketHistoryEvent
from app.domain.models import Ticket, TicketHistory, Usuario, ProblemType, Laboratory, ServiceOrder
from app.services.ticket_service import TicketService
from app.services.service_order_service import ServiceOrderService
from tests.test_service_order_structures import seed_reference_rows, snapshot


class TicketResolutionSerializationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing', env_file=None)
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name != 'postgresql':
            self.skipTest('PostgreSQL is required for independent connections and lock observation.')
        db.create_all()
        self.observations = []
        self.addCleanup(self.cleanup)
        self.ids = seed_reference_rows()
        coordinator = Usuario(nome='Synthetic coordinator', email='r11@example.invalid', senha_hash='unused',
                              perfil=PerfilUsuario.COORDENADOR, ativo=True)
        problem = ProblemType(code=1199, name='Synthetic laboratory type', scope=ProblemScope.LABORATORY, active=True, behavior=ServiceBehavior.RECORD, allowed_actions=[])
        db.session.add_all([coordinator, problem])
        db.session.commit()
        self.ids.update(coordinator=coordinator.id, problem=problem.id)
        self.ids['ticket'] = self.open_ticket().id
        db.session.remove()

    def cleanup(self):
        folder = os.environ.get('VITTAL_TICKET_EVIDENCE')
        if folder:
            def safe(value):
                if isinstance(value, dict):
                    return {key: '<omitted>' if key == 'senha_hash' else safe(item) for key, item in value.items()}
                if isinstance(value, (list, tuple)):
                    return [safe(item) for item in value]
                return value
            (Path(folder) / (self._testMethodName + '.json')).write_text(json.dumps(safe(self.observations), indent=2, default=str), encoding='utf-8')
        db.session.remove()
        db.drop_all()

    def open_ticket(self):
        return TicketService().open_public_ticket({'scope': 'LABORATORY', 'laboratory_id': self.ids['lab'],
            'requester_name': 'Synthetic', 'requester_email': 'synthetic@ifrs.edu.br', 'description': 'R11 isolated ticket'})

    def operation(self, kind, ticket, actor, service=None):
        if kind == 'assign':
            return (service or TicketService()).assign_ticket(ticket, actor)
        return (service or ServiceOrderService()).create_for_ticket(ticket, actor,
            {'problem_type_id': self.ids['problem'], 'maintenance_type': 'CORRETIVA'})

    def durable(self, identity):
        with Session(db.engine) as reader:
            ticket = reader.get(Ticket, identity)
            events = list(reader.scalars(sa.select(TicketHistory).where(TicketHistory.ticket_id == identity).order_by(TicketHistory.id)))
            orders = list(reader.scalars(sa.select(ServiceOrder.id).where(ServiceOrder.ticket_id == identity)))
            return {'status': ticket.status, 'closed_at': ticket.closed_at, 'assigned': ticket.assigned_to_user_id,
                    'events': [(e.event_type, e.created_at, e.description) for e in events], 'orders': orders}

    def test_four_stale_terminal_cases_refresh_identity_map_and_recover(self):
        for kind in ('assign', 'create'):
            for state in (TicketStatus.RESOLVIDO, TicketStatus.CANCELADO):
                with self.subTest(kind=kind, state=state):
                    identity = self.open_ticket().id
                    ticket = db.session.get(Ticket, identity)
                    actor = db.session.get(Usuario, self.ids['users'][0])
                    pid_a = db.session.scalar(sa.select(sa.func.pg_backend_pid()))
                    self.assertEqual(TicketStatus.ABERTO, ticket.status)
                    with self.app.app_context():
                        other = db.session.get(Ticket, identity)
                        pid_b = db.session.scalar(sa.select(sa.func.pg_backend_pid()))
                        if state == TicketStatus.RESOLVIDO:
                            TicketService().resolve_ticket(other, db.session.get(Usuario, self.ids['users'][1]), 'Synthetic resolution')
                        else:
                            TicketService().cancel_ticket_by_coordinator(other, db.session.get(Usuario, self.ids['coordinator']), 'Synthetic cancellation')
                        db.session.remove()
                    self.assertNotEqual(pid_a, pid_b)
                    self.assertEqual(TicketStatus.ABERTO, ticket.status, 'The reproduction must really hold a stale object')
                    before = snapshot()
                    service = TicketService() if kind == 'assign' else ServiceOrderService()
                    original = service.ticket_repository.lock_for_resolution
                    observed = []
                    def inspect_refresh(key):
                        current = original(key)
                        observed.append((current is ticket, current.status))
                        return current
                    with patch.object(service.ticket_repository, 'lock_for_resolution', side_effect=inspect_refresh):
                        with self.assertRaisesRegex(ValueError, 'Closed or canceled'):
                            self.operation(kind, ticket, actor, service)
                    self.assertEqual([(True, state)], observed)
                    self.assertEqual(before, snapshot())
                    self.assertTrue(db.session().is_active)
                    self.assertEqual([], self.durable(identity)['orders'])
                    # A new legitimate ticket after rejection proves recovery;
                    # it does not repair the rejected terminal ticket.
                    recovery = self.open_ticket()
                    recovery_id = recovery.id
                    self.operation(kind, recovery, actor)
                    self.assertEqual(TicketStatus.EM_ATENDIMENTO, self.durable(recovery_id)['status'])
                    self.assertEqual(state, self.durable(identity)['status'])
                    self.observations.append({'kind': kind, 'terminal': state, 'pid_a': pid_a, 'pid_b': pid_b,
                        'identity_map_replaced': True, 'before': before, 'terminal_after': self.durable(identity), 'recovered': True})

    def wait_for_lock(self, waiter, holder):
        deadline = time.monotonic() + 15
        with db.engine.connect() as observer:
            while time.monotonic() < deadline:
                blockers = observer.execute(sa.text('select pg_blocking_pids(:pid)'), {'pid': waiter}).scalar_one()
                if holder in blockers:
                    self.observations.append({'waiter': waiter, 'holder': holder, 'blocking_observed': True})
                    return
                time.sleep(0.01)
        self.fail('PostgreSQL did not confirm the expected lock dependency')

    def dispute(self, kind, resolver_first):
        identity = self.open_ticket().id
        before = snapshot()
        locked, release, ready = threading.Event(), threading.Event(), threading.Event()
        outcomes = {}
        def run(role, first):
            with self.app.app_context():
                try:
                    ticket = db.session.get(Ticket, identity)
                    actor = db.session.get(Usuario, self.ids['users'][1 if role == 'resolve' else 0])
                    service = TicketService() if role == 'resolve' or kind == 'assign' else ServiceOrderService()
                    outcomes[role + '_pid'] = db.session.scalar(sa.select(sa.func.pg_backend_pid()))
                    if first:
                        original = service.ticket_repository.lock_for_resolution
                        def pause(key):
                            current = original(key)
                            locked.set()
                            if not release.wait(20):
                                raise RuntimeError('Synthetic lock synchronization timeout')
                            return current
                        service.ticket_repository.lock_for_resolution = pause
                    else:
                        ready.set()
                    if role == 'resolve':
                        service.resolve_ticket(ticket, actor, 'Concurrent synthetic resolution')
                    else:
                        self.operation(kind, ticket, actor, service)
                    outcomes[role] = 'committed'
                except Exception as error:
                    outcomes[role] = type(error).__name__
                finally:
                    db.session.remove()
        first_role = 'resolve' if resolver_first else 'writer'
        other_role = 'writer' if resolver_first else 'resolve'
        first = threading.Thread(target=run, args=(first_role, True))
        second = threading.Thread(target=run, args=(other_role, False))
        try:
            first.start()
            self.assertTrue(locked.wait(15))
            second.start()
            self.assertTrue(ready.wait(15))
            self.wait_for_lock(outcomes[other_role + '_pid'], outcomes[first_role + '_pid'])
            release.set()
            first.join(20)
            second.join(20)
            self.assertFalse(first.is_alive() or second.is_alive())
            self.assertEqual('committed', outcomes['resolve'])
            self.assertEqual('ValueError' if resolver_first else 'committed', outcomes['writer'])
            durable = self.durable(identity)
            self.assertEqual(TicketStatus.RESOLVIDO, durable['status'])
            self.assertEqual(durable['closed_at'], durable['events'][-1][1])
            self.assertEqual(TicketHistoryEvent.RESOLVED, durable['events'][-1][0])
            self.assertEqual(2 if resolver_first else 3, len(durable['events']))
            self.assertEqual(int(kind == 'create' and not resolver_first), len(durable['orders']))
            self.assertEqual(None if resolver_first else self.ids['users'][0], durable['assigned'])
            after = snapshot()
            for name in before:
                if name not in ('chamado', 'historico_chamado', 'ordem_servico'):
                    self.assertEqual(before[name], after[name], name)
            self.observations.append({'kind': kind, 'resolver_first': resolver_first, 'outcomes': outcomes, 'durable': durable})
        finally:
            release.set()
            first.join(25)
            if second.ident is not None:
                second.join(25)

    def test_both_lock_orders_for_assignment_and_creation(self):
        for kind in ('assign', 'create'):
            for resolver_first in (True, False):
                with self.subTest(kind=kind, resolver_first=resolver_first):
                    self.dispute(kind, resolver_first)

    def test_prior_caller_work_is_refused_without_flush_commit_rollback_or_expiration(self):
        for kind in ('assign', 'create'):
            for pending in ('new', 'dirty', 'flushed', 'bulk_save_objects', 'bulk_insert_mappings', 'bulk_update_mappings', 'explicit'):
                for decision in ('commit', 'rollback'):
                    with self.subTest(kind=kind, pending=pending, decision=decision):
                        db.session.remove()
                        ticket = db.session.get(Ticket, self.ids['ticket'])
                        actor = db.session.get(Usuario, self.ids['users'][0])
                        session = db.session()
                        marker = f'{kind}-{pending}-{decision}'
                        values = dict(code=marker, name=marker, pavilion='Synthetic', active=True)
                        if pending == 'bulk_save_objects': session.bulk_save_objects([Laboratory(**values)])
                        elif pending == 'bulk_insert_mappings': session.bulk_insert_mappings(Laboratory, [values])
                        elif pending == 'bulk_update_mappings': session.bulk_update_mappings(Laboratory, [{'id': self.ids['lab'], 'name': marker}])
                        elif pending == 'dirty': session.get(Laboratory, self.ids['lab']).name = marker
                        elif pending == 'explicit':
                            session.rollback()
                            session.begin()
                        else:
                            session.add(Laboratory(**values))
                            if pending == 'flushed': session.flush()
                        before = self.durable(self.ids['ticket'])
                        transaction = session.get_transaction()
                        expired = set(sa.inspect(ticket).expired_attributes)
                        service = TicketService() if kind == 'assign' else ServiceOrderService()
                        with patch.object(service.ticket_repository, 'lock_for_resolution') as lock, \
                             patch.object(session, 'flush', side_effect=AssertionError('No caller flush')), \
                             patch.object(session, 'commit', side_effect=AssertionError('No caller commit')), \
                             patch.object(session, 'rollback', side_effect=AssertionError('No caller rollback')):
                            with self.assertRaisesRegex(ValueError, 'pending Session work'):
                                self.operation(kind, ticket, actor, service)
                            lock.assert_not_called()
                        self.assertIs(transaction, session.get_transaction())
                        self.assertEqual(expired, set(sa.inspect(ticket).expired_attributes))
                        self.assertEqual(before, self.durable(self.ids['ticket']))
                        if pending != 'explicit':
                            self.assertEqual(1, session.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == marker)))
                        getattr(session, decision)()
                        with Session(db.engine) as reader:
                            self.assertEqual(int(decision == 'commit' and pending != 'explicit'), reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == marker)))

    def test_admitted_failure_after_flush_rolls_back_and_valid_operation_recovers(self):
        for kind in ('assign', 'create'):
            with self.subTest(kind=kind):
                ticket = self.open_ticket()
                identity = ticket.id
                actor = db.session.get(Usuario, self.ids['users'][0])
                before = snapshot()
                service = TicketService() if kind == 'assign' else ServiceOrderService()
                repository = service.ticket_repository if kind == 'assign' else service.service_order_repository
                def fail(*args):
                    db.session.flush()
                    raise RuntimeError('Synthetic R11 commit failure')
                with patch.object(repository, 'commit', side_effect=fail):
                    with self.assertRaisesRegex(RuntimeError, 'Synthetic R11 commit failure'):
                        self.operation(kind, ticket, actor, service)
                self.assertEqual(before, snapshot())
                self.assertTrue(db.session().is_active)
                self.operation(kind, ticket, actor)
                self.assertEqual(TicketStatus.EM_ATENDIMENTO, self.durable(identity)['status'])

