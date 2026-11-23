"""CR-02: independent PostgreSQL transactions, synchronized after validation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from threading import Barrier
import unittest
from unittest.mock import patch

from flask import has_request_context, request
from sqlalchemy import event, insert, select, text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.domain.enums import OperationalStatus, PerfilUsuario
from app.domain.models import (ComputerCase, ComputerCaseAllocation, Laboratory, Monitor,
                               MonitorAllocation, Usuario, Workstation)
from app.extensions import db
from app.services.inventory_service import InventoryService


KINDS = {
    'computer_case': (ComputerCase, ComputerCaseAllocation, 'computer_case_id', 'current_computer_case_id',
                      'computer_case_allocation_repository', 'computer-case'),
    'monitor': (Monitor, MonitorAllocation, 'monitor_id', 'current_monitor_id',
                'monitor_allocation_repository', 'monitor'),
}


class AllocationConcurrencyTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        with self.app.app_context():
            if db.engine.dialect.name != 'postgresql':
                self.skipTest('Concurrency and partial-index arbitration require disposable PostgreSQL.')
            db.create_all()
            lab = Laboratory(code='P3-LAB', name='Synthetic lab', pavilion='P3')
            technician = Usuario(nome='Synthetic technician', email='p3@example.invalid',
                                 senha_hash='unused', perfil=PerfilUsuario.TECNICO, ativo=True)
            stations = [Workstation(laboratory=lab, code=f'E{i}') for i in (1, 2)]
            assets = {kind: [spec[0](asset_tag=f'P3-{kind}-{i}', manufacturer='Synthetic', model='Fixture',
                                    operational_status=OperationalStatus.FUNCIONAL_DESALOCADO)
                             for i in (1, 2)] for kind, spec in KINDS.items()}
            db.session.add_all([lab, technician, *stations, *assets['computer_case'], *assets['monitor']])
            db.session.commit()
            self.technician_id = technician.id
            self.laboratory_id = lab.id
            self.station_ids = [station.id for station in stations]
            self.asset_ids = {kind: [asset.id for asset in values] for kind, values in assets.items()}
            self.engine = db.engine

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def _record(self, label, value):
        directory = os.environ.get('VITTAL_P3_EVIDENCE')
        if directory:
            target = Path(directory) / (self._testMethodName + '-' + label + '.json')
            target.write_text(json.dumps(value, indent=2, default=str), encoding='utf-8')

    def _snapshot(self, kind):
        model, allocation, asset_fk, current_fk, _, _ = KINDS[kind]
        with self.engine.connect() as connection:
            return {
                'assets': [list(row) for row in connection.execute(select(model.id, model.operational_status)).all()],
                'stations': [list(row) for row in connection.execute(select(Workstation.id, getattr(Workstation, current_fk))).all()],
                'history': [list(row) for row in connection.execute(select(
                    allocation.id, getattr(allocation, asset_fk), allocation.workstation_id,
                    allocation.end_at, allocation.movement_reason, allocation.notes,
                    allocation.start_at, allocation.technician_id)).all()],
            }

    def _assert_consistent(self, kind, expected_open=1):
        state = self._snapshot(kind)
        opened = [row for row in state['history'] if row[3] is None]
        self.assertEqual(expected_open, len(opened), state)
        self.assertEqual(len(opened), len({row[1] for row in opened}))
        self.assertEqual(len(opened), len({row[2] for row in opened}))
        bindings = {row[0]: row[1] for row in state['stations']}
        statuses = dict(state['assets'])
        for row in opened:
            self.assertEqual(row[1], bindings[row[2]])
            self.assertEqual(OperationalStatus.EM_FUNCIONAMENTO, statuses[row[1]])
        for asset_id, status in state['assets']:
            if not any(row[1] == asset_id for row in opened):
                self.assertNotEqual(OperationalStatus.EM_FUNCIONAMENTO, status)
        return state

    def _race_assignments(self, kind, same_asset, http=False):
        model, _, _, _, repository_name, route = KINDS[kind]
        barrier = Barrier(2, timeout=20)
        method_name = 'find_active_by_' + kind
        # Instrument only the repository's completed SELECT, without changing
        # its result: both requests really validate against the old state.
        def synchronize(original):
            def read(*args, **kwargs):
                return original(*args, **kwargs)  # vigente: as travas já serializam; sem barreira pós-SELECT
            return read

        start = Barrier(2, timeout=20)  # largada simultânea; a ordem de ganho é decidida pelas travas FOR UPDATE

        def worker(index):
            start.wait()
            asset_id = self.asset_ids[kind][0 if same_asset else index]
            station_id = self.station_ids[index if same_asset else 0]
            if http:
                client = self.app.test_client()
                with client.session_transaction() as session:
                    session['_user_id'] = str(self.technician_id)
                    session['_fresh'] = True
                page = client.get(f'/workstations/{station_id}/assets')
                token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.get_data(as_text=True)).group(1)
                # The class patch is installed outside both workers below.
                response = client.post(f'/workstations/{station_id}/{route}', data={
                    kind + '_id': asset_id, 'movement_reason': 'Concurrent fixture', 'csrf_token': token})
                content = response.get_data(as_text=True)
                return {'outcome': 'success' if response.status_code == 302 else 'conflict',
                        'status': response.status_code,
                        'controlled': response.status_code == 400,  # vigente: a perdedora recebe a recusa de regra (400), não erro de SQL
                        'sql_leaked': 'INSERT INTO' in content or 'UPDATE estacao' in content}
            with self.app.app_context():
                service = InventoryService()
                repository = getattr(service, repository_name)
                original = getattr(repository, method_name)
                setattr(repository, method_name, synchronize(original))
                asset = db.session.get(model, asset_id)
                station = db.session.get(Workstation, station_id)
                technician = db.session.get(Usuario, self.technician_id)
                try:
                    getattr(service, f'assign_{kind}_to_workstation')(asset, station, technician,
                                                                  {'movement_reason': 'Concurrent fixture'})
                    result = {'outcome': 'success'}
                except Exception as error:
                    result = {'outcome': 'conflict', 'type': type(error).__name__,
                              'controlled': isinstance(error, ValueError)}  # vigente: recusa de regra após a trava, sem erro de banco
                # Do not repair the Session here: successful SQL and another
                # committed operation must work after the service's cleanup.
                db.session.add(Laboratory(code=f'RECOVER-{index}', name='Recovery', pavilion='P3'))
                db.session.commit()
                result['session_recovered'] = True
                return result

        if http:
            repository_class = type(getattr(InventoryService(), repository_name))
            original = getattr(repository_class, method_name)
            # Explicit descriptor preserves self on each distinct instance.
            def synchronized(repository, *args, **kwargs):
                result = original(repository, *args, **kwargs)
                # GET lists and the conflict page also call this repository.
                # Synchronize only the first allocation SELECT of each POST.
                if has_request_context() and request.method == 'POST' and not getattr(repository, '_fixture_synchronized', False):
                    repository._fixture_synchronized = True
                return result
            context = patch.object(repository_class, method_name, synchronized)
        else:
            from contextlib import nullcontext
            context = nullcontext()
        with context, ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, (0, 1)))
        state = self._snapshot(kind)
        self._record(kind, {'same_asset':same_asset, 'http':http, 'results':results, 'state':state})
        self.assertEqual(['conflict', 'success'], sorted(row['outcome'] for row in results))
        conflict = next(row for row in results if row['outcome'] == 'conflict')
        self.assertTrue(conflict['controlled'], results)
        self.assertFalse(any(row.get('sql_leaked') for row in results))
        self._assert_consistent(kind)

    def test_distinct_assets_compete_for_same_station(self):
        self._race_assignments('computer_case', False)

    def test_distinct_monitors_compete_for_same_station(self):
        self._race_assignments('monitor', False)

    def test_same_case_competes_for_distinct_stations(self):
        self._race_assignments('computer_case', True)

    def test_same_monitor_competes_for_distinct_stations(self):
        self._race_assignments('monitor', True)

    def test_http_case_conflict_is_controlled_with_real_csrf(self):
        self._race_assignments('computer_case', False, http=True)

    def test_http_monitor_conflict_is_controlled_with_real_csrf(self):
        self._race_assignments('monitor', False, http=True)

    def test_direct_concurrent_inserts_are_arbitrated_by_each_partial_index(self):
        for kind, spec in KINDS.items():
            allocation, asset_fk = spec[1:3]
            for same_asset in (False, True):
                with self.subTest(kind=kind, same_asset=same_asset):
                    with self.engine.begin() as connection:
                        connection.execute(allocation.__table__.delete())
                    barrier = Barrier(2, timeout=20)
                    def insert_row(index):
                        try:
                            with self.engine.begin() as connection:
                                barrier.wait()
                                connection.execute(insert(allocation), {
                                    getattr(allocation, asset_fk).property.columns[0].name:self.asset_ids[kind][0 if same_asset else index],
                                    'id_estacao':self.station_ids[index if same_asset else 0],
                                    'id_tecnico_responsavel':self.technician_id})
                            return {'outcome':'success'}
                        except IntegrityError as error:
                            return {'outcome':'conflict', 'constraint':error.orig.diag.constraint_name,
                                    'sqlstate':error.orig.pgcode}
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        results = list(pool.map(insert_row, (0, 1)))
                    self._record(kind + str(same_asset), results)
                    self.assertEqual(['conflict','success'], sorted(row['outcome'] for row in results))
                    conflict = next(row for row in results if row['outcome']=='conflict')
                    column = 'asset' if same_asset else 'station'
                    self.assertEqual(f'uq_{kind}_allocation_open_{column}', conflict['constraint'])
                    self.assertEqual('23505', conflict['sqlstate'])

    def test_sequential_release_reuse_and_closed_history_remain_valid(self):
        with self.app.app_context():
            service = InventoryService()
            for kind, spec in KINDS.items():
                asset = db.session.get(spec[0], self.asset_ids[kind][0])
                station = db.session.get(Workstation, self.station_ids[0])
                technician = db.session.get(Usuario, self.technician_id)
                for cycle in range(2):
                    getattr(service, f'assign_{kind}_to_workstation')(asset, station, technician,
                                                                  {'movement_reason': 'Install'})
                    getattr(service, f'unassign_{kind}_from_workstation')(station, technician,
                        {'movement_reason':'Remove', 'operational_status':'FUNCIONAL_DESALOCADO'})
                getattr(service, f'assign_{kind}_to_workstation')(asset, station, technician,
                                                              {'movement_reason':'Reuse'})
                state = self._assert_consistent(kind)
                self.assertEqual(2, sum(row[3] is not None for row in state['history']))
            # A case and monitor may occupy the very same station.
            self._assert_consistent('computer_case')
            self._assert_consistent('monitor')

    def test_post_flush_failure_rolls_back_each_assignment_and_unassignment(self):
        with self.app.app_context():
            for kind, spec in KINDS.items():
                service = InventoryService()
                asset = db.session.get(spec[0], self.asset_ids[kind][0])
                station = db.session.get(Workstation, self.station_ids[0])
                technician = db.session.get(Usuario, self.technician_id)
                repository = getattr(service, spec[4])
                def fail_after_flush(*args):
                    db.session.flush()
                    raise RuntimeError('Synthetic failure after flush')
                before = self._snapshot(kind)
                with patch.object(repository, 'commit', side_effect=fail_after_flush):
                    with self.assertRaisesRegex(RuntimeError, 'Synthetic'):
                        getattr(service, f'assign_{kind}_to_workstation')(asset, station, technician,
                                                                      {'movement_reason':'Install'})
                self.assertEqual(before, self._snapshot(kind))
                getattr(service, f'assign_{kind}_to_workstation')(asset, station, technician,
                                                              {'movement_reason':'Install'})
                before = self._snapshot(kind)
                with patch.object(repository, 'commit', side_effect=fail_after_flush):
                    with self.assertRaisesRegex(RuntimeError, 'Synthetic'):
                        getattr(service, f'unassign_{kind}_from_workstation')(station, technician,
                            {'movement_reason':'Remove', 'operational_status':'FUNCIONAL_DESALOCADO'})
                self.assertEqual(before, self._snapshot(kind))
                getattr(service, f'unassign_{kind}_from_workstation')(station, technician,
                    {'movement_reason':'Remove', 'operational_status':'FUNCIONAL_DESALOCADO'})
                self._assert_consistent(kind, expected_open=0)

    def test_unexpected_integrity_error_is_not_reported_as_allocation_conflict(self):
        from types import SimpleNamespace
        with self.app.app_context():
            service = InventoryService()
            for kind, spec in KINDS.items():
                before = self._snapshot(kind)
                # Vigente: ator inexistente é recusado antes de qualquer escrita (require_actor).
                with self.assertRaises(PermissionError):
                    getattr(service, f'assign_{kind}_to_workstation')(
                        db.session.get(spec[0], self.asset_ids[kind][0]),
                        db.session.get(Workstation, self.station_ids[0]), SimpleNamespace(id=999999),
                        {'movement_reason':'Foreign key fixture'})
                self.assertEqual(before, self._snapshot(kind))
                self.assertEqual(1, db.session.execute(select(1)).scalar_one())

    def test_assignment_admission_preserves_pending_bulk_and_caller_decision(self):
        for kind, spec in KINDS.items():
            for api in ('bulk_save_objects', 'bulk_insert_mappings', 'bulk_update_mappings'):
                for decision in ('commit', 'rollback'):
                    for valid in (False, True):
                        with self.subTest(kind=kind, api=api, decision=decision, valid=valid), self.app.app_context():
                            service = InventoryService()
                            asset = db.session.get(spec[0], self.asset_ids[kind][0])
                            station = db.session.get(Workstation, self.station_ids[0])
                            technician = db.session.get(Usuario, self.technician_id)
                            session = db.session()
                            if api == 'bulk_save_objects':
                                session.bulk_save_objects([Laboratory(code='CALLER', name='Synthetic', pavilion='P3', notes='PENDING')])
                            elif api == 'bulk_insert_mappings':
                                session.bulk_insert_mappings(Laboratory, [dict(code='CALLER', name='Synthetic', pavilion='P3', notes='PENDING')])
                            else:
                                session.bulk_update_mappings(Laboratory, [dict(id=self.laboratory_id, notes='PENDING')])
                            target = 'P3-LAB' if api == 'bulk_update_mappings' else 'CALLER'
                            query = select(Laboratory.notes).where(Laboratory.code == target)
                            self.assertEqual('PENDING', session.execute(query).scalar_one())
                            with self.engine.connect() as reader:
                                self.assertIsNone(reader.execute(query).scalar_one_or_none())
                            transaction = session.get_transaction()
                            with patch.object(session,'commit',wraps=session.commit) as commits, patch.object(session,'rollback',wraps=session.rollback) as rollbacks:
                                with self.assertRaisesRegex(ValueError,'Finish pending Session work'):
                                    getattr(service,f'assign_{kind}_to_workstation')(asset,station,technician,
                                        {'movement_reason':'Install' if valid else ''})
                                commits.assert_not_called()
                                rollbacks.assert_not_called()
                            self.assertIs(transaction,session.get_transaction())
                            self.assertEqual('PENDING',session.execute(query).scalar_one())
                            getattr(session,decision)()
                            with self.engine.connect() as reader:
                                self.assertEqual('PENDING' if decision=='commit' else None,reader.execute(query).scalar_one_or_none())
                            self._assert_consistent(kind, expected_open=0)
                            session.execute(Laboratory.__table__.delete().where(Laboratory.code=='CALLER'))
                            session.execute(Laboratory.__table__.update().where(Laboratory.id==self.laboratory_id).values(observacao=None))
                            session.commit()

    def test_commit_failure_recovers_session_without_partial_effects(self):
        with self.app.app_context():
            for kind,spec in KINDS.items():
                service=InventoryService()
                asset=db.session.get(spec[0],self.asset_ids[kind][0])
                station=db.session.get(Workstation,self.station_ids[0])
                technician=db.session.get(Usuario,self.technician_id)
                session=db.session()
                before=self._snapshot(kind)
                def fail_commit(session):
                    session.flush()
                    raise RuntimeError('Synthetic commit failure')
                event.listen(session,'before_commit',fail_commit)
                try:
                    with self.assertRaisesRegex(RuntimeError,'Synthetic commit failure'):
                        getattr(service,f'assign_{kind}_to_workstation')(asset,station,technician,
                                                                      {'movement_reason':'Install'})
                finally:
                    event.remove(session,'before_commit',fail_commit)
                self.assertEqual(before,self._snapshot(kind))
                getattr(service,f'assign_{kind}_to_workstation')(asset,station,technician,
                                                              {'movement_reason':'Install'})
                self._assert_consistent(kind)


if __name__ == '__main__':
    unittest.main()
