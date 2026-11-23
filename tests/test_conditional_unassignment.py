"""QA-P3-01: conditional removal is tied to the expected allocation identity."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
from threading import Barrier, Event, current_thread
import unittest
from unittest.mock import patch

from flask import has_request_context, request
from sqlalchemy import select
from sqlalchemy.exc import DataError

from app.domain.enums import OperationalStatus, PerfilUsuario
from app.domain.models import Laboratory, Usuario, Workstation
from app.extensions import db
from app.services.inventory_service import InventoryService
from tests import test_allocation_concurrency as allocation_fixtures

KINDS = allocation_fixtures.KINDS


class ConditionalUnassignmentTestCase(unittest.TestCase):
    def setUp(self):
        self.fixture = allocation_fixtures.AllocationConcurrencyTestCase()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.app = self.fixture.app
        self.engine = self.fixture.engine

    def _record(self, kind, data):
        directory = os.environ.get('VITTAL_CONDITIONAL_EVIDENCE')
        if directory:
            (Path(directory) / (self._testMethodName + '-' + kind + '.json')).write_text(
                json.dumps(data, indent=2, default=str), encoding='utf-8')

    def _operands(self, kind, asset_index=0, station_index=0):
        return (db.session.get(KINDS[kind][0], self.fixture.asset_ids[kind][asset_index]),
                db.session.get(Workstation, self.fixture.station_ids[station_index]),
                db.session.get(Usuario, self.fixture.technician_id))

    def _assign(self, kind, asset_index=0, station_index=0):
        asset, station, technician = self._operands(kind, asset_index, station_index)
        return getattr(InventoryService(), f'assign_{kind}_to_workstation')(
            asset, station, technician, {'movement_reason': 'Synthetic installation'})

    @staticmethod
    def _data():
        return {'movement_reason': 'Synthetic removal', 'operational_status': 'FUNCIONAL_DESALOCADO',
                'notes': 'Removal fixture'}

    def _remove(self, kind, service=None, station_index=0):
        _, station, technician = self._operands(kind, station_index=station_index)
        return getattr(service or InventoryService(), f'unassign_{kind}_from_workstation')(
            station, technician, self._data())

    def _recover(self, label):
        # The test must not roll back or repair the service's Session first.
        self.assertTrue(db.session().is_active)
        InventoryService().create_laboratory({'code': label, 'name': 'Recovery', 'pavilion': 'Synthetic'})
        with self.engine.connect() as reader:
            self.assertEqual(1, len(reader.execute(select(Laboratory.id).where(Laboratory.code == label)).all()))

    def _assert_conflict(self, error):
        self.assertIsInstance(error, ValueError)
        self.assertIn('allocation changed', str(error).lower())
        self.assertIn('refresh', str(error).lower())

    def _stale_removal(self, kind, replacement='other', http=False):
        with self.app.app_context():
            original_id = self._assign(kind).id
        loaded, resume = Event(), Event()
        repository_class = type(getattr(InventoryService(), KINDS[kind][4]))
        original_read = repository_class.find_active_by_workstation

        def synchronize(repository, *args):
            allocation = original_read(repository, *args)
            if current_thread().name.startswith('conditional-stale'):
                loaded.set()
                if not resume.wait(30):
                    raise RuntimeError('Replacement did not release suspended removal')
            return allocation

        def worker():
            if http:
                client = self.app.test_client()
                token = self._authenticate(client)
                route = KINDS[kind][5]
                response = client.post(f'/workstations/{self.fixture.station_ids[0]}/{route}/unassign',
                                       data={**self._data(), 'expected_allocation_id': original_id, 'csrf_token': token})  # vigente: formulário carrega o vínculo esperado
                content = response.get_data(as_text=True)
                if response.status_code == 303:  # vigente: conflito de retirada redireciona e avisa na página recarregada
                    content = client.get(response.headers['Location']).get_data(as_text=True)
                return {'status': response.status_code, 'controlled': 'o vínculo mudou' in content.lower(),
                        'sql_leaked': 'UPDATE ' in content or 'sqlalchemy.exc' in content}
            with self.app.app_context():
                try:
                    self._remove(kind)
                    outcome = {'outcome': 'false_success'}
                except ValueError as error:
                    self._assert_conflict(error)
                    outcome = {'outcome': 'conflict', 'type': type(error).__name__}
                self._recover('RECOVER-STALE-' + kind.upper())
                return outcome

        with patch.object(repository_class, 'find_active_by_workstation', synchronize):
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix='conditional-stale') as pool:
                pending = pool.submit(worker)
                self.assertTrue(loaded.wait(20), 'Removal did not reach its original SELECT')
                try:
                    with self.app.app_context():
                        self._remove(kind)
                        replacement_id = self._assign(kind, 1 if replacement == 'other' else 0,
                                                      1 if replacement == 'elsewhere' else 0).id
                    before_resume = self.fixture._assert_consistent(kind)
                    self.assertNotEqual(original_id, replacement_id)
                finally:
                    resume.set()
                result = pending.result(timeout=40)
        after = self.fixture._snapshot(kind)
        self._record(kind, {'original_allocation': original_id, 'new_allocation': replacement_id,
                            'replacement': replacement, 'before_resume': before_resume, 'after': after, 'result': result})
        self.assertEqual(before_resume, after, 'Old removal must not change any old/new history or asset/binding')
        if http:
            self.assertEqual(303, result['status'])
            self.assertTrue(result['controlled'])
            self.assertFalse(result['sql_leaked'])
        else:
            self.assertEqual('conflict', result['outcome'])

    def test_stale_removal_preserves_replacement_case(self):
        self._stale_removal('computer_case')

    def test_stale_removal_preserves_replacement_monitor(self):
        self._stale_removal('monitor')

    def test_stale_removal_does_not_close_reallocated_case(self):
        self._stale_removal('computer_case', 'same')

    def test_stale_removal_does_not_close_reallocated_monitor(self):
        self._stale_removal('monitor', 'same')

    def test_stale_removal_preserves_case_reallocated_elsewhere(self):
        self._stale_removal('computer_case', 'elsewhere')

    def test_stale_removal_preserves_monitor_reallocated_elsewhere(self):
        self._stale_removal('monitor', 'elsewhere')

    def _simultaneous(self, kind, independent=False):
        with self.app.app_context():
            self._assign(kind)
            if independent:
                self._assign(kind, 1, 1)
        barrier = Barrier(2, timeout=20)
        def worker(index):
            with self.app.app_context():
                service = InventoryService()
                repository = getattr(service, KINDS[kind][4])
                original = repository.find_active_by_workstation
                def read(*args):
                    result = original(*args)
                    barrier.wait()
                    return result
                repository.find_active_by_workstation = read
                try:
                    self._remove(kind, service, index if independent else 0)
                    result = 'success'
                except ValueError as error:
                    self._assert_conflict(error)
                    result = 'conflict'
                self._recover(f'RECOVER-{kind.upper()}-{index}')
                return result
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, (0, 1)))
        state = self.fixture._assert_consistent(kind, expected_open=0)
        self._record(kind, {'independent': independent, 'results': results, 'state': state})
        self.assertEqual(['success', 'success'] if independent else ['conflict', 'success'], sorted(results))
        self.assertEqual(2 if independent else 1, len(state['history']))
        self.assertTrue(all(row[1] is None for row in state['stations']))

    def test_simultaneous_case_removals_have_one_winner(self):
        self._simultaneous('computer_case')

    def test_simultaneous_monitor_removals_have_one_winner(self):
        self._simultaneous('monitor')

    def test_independent_case_removals_both_succeed(self):
        self._simultaneous('computer_case', True)

    def test_independent_monitor_removals_both_succeed(self):
        self._simultaneous('monitor', True)

    def test_normal_removal_refreshes_orm_even_without_expire_on_commit(self):
        with self.app.app_context():
            for kind in KINDS:
                allocation = self._assign(kind)
                asset, station, _ = self._operands(kind)
                session = db.session()
                session.expire_on_commit = False
                try:
                    result = self._remove(kind)
                    self.assertEqual(allocation.id, result.id)
                    self.assertIsNotNone(allocation.end_at)
                    self.assertEqual('Removal fixture', allocation.withdrawal_notes)  # vigente: retirada tem nota própria
                    self.assertIsNone(getattr(station, KINDS[kind][3]))
                    self.assertIsNone(getattr(station, 'current_' + kind))
                    self.assertEqual(OperationalStatus.FUNCIONAL_DESALOCADO, asset.operational_status)
                    session.flush()  # No old ORM assignment may overwrite the SQL result.
                    session.commit()
                    self.fixture._assert_consistent(kind, expected_open=0)
                    self._assign(kind)
                    self.fixture._assert_consistent(kind)
                finally:
                    session.expire_on_commit = True

    def test_failure_after_each_conditional_step_is_atomic(self):
        evidence = []
        with self.app.app_context():
            for kind in KINDS:
                self._assign(kind)
                for step in ('history', 'binding', 'status', 'commit'):
                    service = InventoryService()
                    repository = getattr(service, KINDS[kind][4])
                    if step == 'history':
                        owner, method = repository, 'close_if_open'
                    elif step == 'binding':
                        owner, method = service.workstation_repository, f'clear_{kind}_if_current'
                    elif step == 'status':
                        owner = service.computer_case_repository if kind == 'computer_case' else service.monitor_repository
                        method = 'set_unassigned_status_if_operating'
                    else:
                        owner, method = repository, 'commit'
                    original = getattr(owner, method)
                    def fail(*args, **kwargs):
                        if step == 'commit':
                            db.session.flush()
                        else:
                            self.assertTrue(original(*args, **kwargs), 'Fault must follow a real SQL update')
                        raise RuntimeError('Synthetic failure after ' + step)
                    before = self.fixture._snapshot(kind)
                    with self.subTest(kind=kind, step=step), patch.object(owner, method, side_effect=fail):
                        with self.assertRaisesRegex(RuntimeError, 'Synthetic failure'):
                            self._remove(kind, service)
                    self.assertEqual(before, self.fixture._snapshot(kind))
                    evidence.append({'kind': kind, 'step': step, 'before': before,
                                     'after': self.fixture._snapshot(kind), 'original_error_preserved': True})
                    self._recover('RECOVER-FAIL-' + kind.upper() + '-' + step.upper())
                self._remove(kind)
                self.fixture._assert_consistent(kind, expected_open=0)
        self._record('matrix', evidence)

    def test_zero_binding_or_status_updates_roll_back_closed_history(self):
        evidence = []
        with self.app.app_context():
            for kind in KINDS:
                self._assign(kind)
                for step in ('binding', 'status'):
                    service = InventoryService()
                    if step == 'binding':
                        owner, method = service.workstation_repository, f'clear_{kind}_if_current'
                    else:
                        owner = service.computer_case_repository if kind == 'computer_case' else service.monitor_repository
                        method = 'set_unassigned_status_if_operating'
                    original = getattr(owner, method)
                    # Inject an unmatched identifier, not a fake success/failure:
                    # the real conditional UPDATE must affect zero database rows.
                    def mismatch(*args, **kwargs):
                        wrong = list(args)
                        wrong[0] = 999999
                        return original(*wrong, **kwargs)
                    before = self.fixture._snapshot(kind)
                    with self.subTest(kind=kind, step=step), patch.object(owner, method, side_effect=mismatch):
                        with self.assertRaises(ValueError) as caught:
                            self._remove(kind, service)
                        self._assert_conflict(caught.exception)
                    self.assertEqual(before, self.fixture._snapshot(kind))
                    evidence.append({'kind': kind, 'zero_rows_at': step, 'before': before,
                                     'after': self.fixture._snapshot(kind), 'controlled_conflict': True})
                    self._recover('RECOVER-ZERO-' + kind.upper() + '-' + step.upper())
                self._remove(kind)
        self._record('matrix', evidence)

    def test_unexpected_database_error_is_preserved_and_session_recovers(self):
        evidence = []
        with self.app.app_context():
            for kind in KINDS:
                self._assign(kind)
                _, station, technician = self._operands(kind)
                before = self.fixture._snapshot(kind)
                # Vigente: o limite de 255 caracteres é validado pelo serviço, antes do banco.
                with self.assertRaisesRegex(ValueError, "at most 255") as caught:
                    getattr(InventoryService(), f'unassign_{kind}_from_workstation')(
                        station, technician, {**self._data(), 'movement_reason': 'R' * 256})
                self.assertEqual(before, self.fixture._snapshot(kind))
                self._recover('RECOVER-DATABASE-' + kind.upper())
                evidence.append({'kind': kind, 'refusal': 'service_limit_255',
                                 'before': before, 'after': self.fixture._snapshot(kind)})
                self._remove(kind)
        self._record('matrix', evidence)

    def test_pending_bulk_is_refused_without_touching_caller_transaction(self):
        evidence = []
        with self.app.app_context():
            for kind in KINDS:
                self._assign(kind)
                for api in ('bulk_save_objects', 'bulk_insert_mappings', 'bulk_update_mappings'):
                    for decision in ('commit', 'rollback'):
                        for valid in (False, True):
                            _, station, technician = self._operands(kind)
                            service = InventoryService()
                            repository = getattr(service, KINDS[kind][4])
                            session = db.session()
                            before = self.fixture._snapshot(kind)
                            if api == 'bulk_save_objects':
                                session.bulk_save_objects([Laboratory(code='CALLER', name='Synthetic', pavilion='P3C', notes='PENDING')])
                            elif api == 'bulk_insert_mappings':
                                session.bulk_insert_mappings(Laboratory, [dict(code='CALLER', name='Synthetic', pavilion='P3C', notes='PENDING')])
                            else:
                                session.bulk_update_mappings(Laboratory, [dict(id=self.fixture.laboratory_id, notes='PENDING')])
                            code = 'P3-LAB' if api == 'bulk_update_mappings' else 'CALLER'
                            query = select(Laboratory.notes).where(Laboratory.code == code)
                            self.assertEqual('PENDING', session.execute(query).scalar_one())
                            with self.engine.connect() as reader:
                                self.assertIsNone(reader.execute(query).scalar_one_or_none())
                            transaction = session.get_transaction()
                            with patch.object(session, 'commit', wraps=session.commit) as commits, \
                                 patch.object(session, 'rollback', wraps=session.rollback) as rollbacks, \
                                 patch.object(repository, 'close_if_open', wraps=repository.close_if_open) as close:
                                with self.assertRaisesRegex(ValueError, 'Finish pending Session work'):
                                    getattr(service, f'unassign_{kind}_from_workstation')(
                                        station, technician, {**self._data(), 'movement_reason': 'Remove' if valid else ''})
                                commits.assert_not_called()
                                rollbacks.assert_not_called()
                                close.assert_not_called()
                            self.assertIs(transaction, session.get_transaction())
                            self.assertEqual('PENDING', session.execute(query).scalar_one())
                            getattr(session, decision)()
                            with self.engine.connect() as reader:
                                self.assertEqual('PENDING' if decision == 'commit' else None,
                                                 reader.execute(query).scalar_one_or_none())
                            self.assertEqual(before, self.fixture._snapshot(kind))
                            evidence.append({'kind': kind, 'api': api, 'decision': decision, 'valid': valid,
                                             'caller_work_preserved': True, 'conditional_sql_not_started': True})
                            session.execute(Laboratory.__table__.delete().where(Laboratory.code == 'CALLER'))
                            session.execute(Laboratory.__table__.update().where(Laboratory.id == self.fixture.laboratory_id)
                                            .values(observacao=None))
                            session.commit()
                self._remove(kind)
        self._record('matrix', evidence)

    def _authenticate(self, client):
        page = client.get('/auth/login')
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.get_data(as_text=True)).group(1)
        with client.session_transaction() as session:
            session['_user_id'] = str(self.fixture.technician_id)
            session['_fresh'] = True
        return token

    def test_http_stale_case_removal_returns_controlled_conflict(self):
        self._stale_removal('computer_case', http=True)

    def test_http_stale_monitor_removal_returns_controlled_conflict(self):
        self._stale_removal('monitor', http=True)

    def test_removal_http_permissions_and_csrf(self):
        with self.app.app_context():
            for kind in KINDS:
                self._assign(kind)
            users = []
            for profile, active in ((PerfilUsuario.PROFESSOR, True), (PerfilUsuario.COORDENADOR, True),
                                    (PerfilUsuario.TECNICO, False)):
                user = Usuario(nome='Synthetic access fixture', email=f'{profile.value}-{active}@example.invalid',
                               perfil=profile, ativo=active, senha_hash='unused')
                db.session.add(user)
                users.append(user)
            db.session.commit()
            user_ids = [user.id for user in users]
        for kind, spec in KINDS.items():
            url = f'/workstations/{self.fixture.station_ids[0]}/{spec[5]}/unassign'
            before = self.fixture._snapshot(kind)
            for user_id, expected in ((None, 302), (user_ids[0], 403), (user_ids[1], 403), (user_ids[2], 302)):
                client = self.app.test_client()
                token = self._authenticate(client)
                with client.session_transaction() as session:
                    if user_id is None:
                        session.pop('_user_id', None)
                    else:
                        session['_user_id'] = str(user_id)
                self.assertEqual(expected, client.post(url, data={**self._data(), 'csrf_token': token}).status_code)
            client = self.app.test_client()
            self._authenticate(client)
            self.assertEqual(400, client.post(url, data=self._data()).status_code)
            self.assertEqual(before, self.fixture._snapshot(kind))


if __name__ == '__main__':
    unittest.main()
