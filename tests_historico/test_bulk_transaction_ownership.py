"""QA-P1-01: bulk writes remain owned by the caller until its explicit decision."""

import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import UnmappedClassError, UnmappedInstanceError
from sqlalchemy.pool import NullPool

from app.domain.models import (
    ComputerCase, ComputerCaseAllocation, Laboratory, Monitor, MonitorAllocation,
    ServiceOrder, Ticket, TicketHistory, Workstation,
)
from app.extensions import db
from tests import test_rejected_operations as fixtures


APIS = ("bulk_save_objects", "bulk_insert_mappings", "bulk_update_mappings")
PATHS = ("change_status", "cancel_service_order", "finish_service_order", "update_laboratory",
         "update_computer_case", "update_monitor", "unassign_computer_case", "unassign_monitor")
WRITE_KEY = "vittal_transaction_has_writes"


class BulkTransactionOwnershipTestCase(unittest.TestCase):
    def setUp(self):
        # Reuse the original package fixture, without inheriting/repeating its tests.
        self.fixture = fixtures.RejectedOperationsTestCase()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        if db.engine.url.get_backend_name() == "sqlite" and db.engine.url.database in (None, "", ":memory:"):
            self.skipTest("Independent pre-commit readers require PostgreSQL or a disposable SQLite file.")
        self.reader = create_engine(db.engine.url, poolclass=NullPool)
        self.addCleanup(self.reader.dispose)
        self.sentinel = self.fixture.inventory.create_laboratory(self.fixture._lab_data("SENTINEL", notes="ORIGINAL"))
        self.sentinel_id = self.sentinel.id
        self.evidence = {}

    def _notes(self, code, *, independent=False):
        query = select(Laboratory.notes).where(Laboratory.code == code)
        if independent:
            with self.reader.connect() as connection:
                return connection.scalar(query)
        return db.session.scalar(query)

    def _snapshot(self):
        models = (Laboratory, Workstation, ComputerCase, Monitor, ComputerCaseAllocation,
                  MonitorAllocation, ServiceOrder, Ticket, TicketHistory)
        with self.reader.connect() as connection:
            result = {}
            for model in models:
                table = model.__table__
                query = table.select().order_by(*table.primary_key.columns)
                if model is Laboratory:
                    query = query.where(Laboratory.id != self.sentinel_id, Laboratory.code != "BULK-INSERT")
                result[model.__name__] = [dict(row._mapping) for row in connection.execute(query)]
            return result

    def _bulk_write(self, api):
        session = db.session()
        if api == "bulk_save_objects":
            session.bulk_save_objects([Laboratory(code="BULK-INSERT", name="Bulk fixture", pavilion="P1", notes="PENDING")])
            return "BULK-INSERT"
        if api == "bulk_insert_mappings":
            session.bulk_insert_mappings(Laboratory, [dict(code="BULK-INSERT", name="Bulk fixture", pavilion="P1", notes="PENDING")])
            return "BULK-INSERT"
        session.bulk_update_mappings(Laboratory, [dict(id=self.sentinel_id, notes="PENDING")])
        return "SENTINEL"

    def _invalid_operation(self, path):
        f = self.fixture
        if path == 0:
            return lambda: f.orders.change_status(f.order, "EM_EXECUCAO", f.technician, " ")
        if path == 1:
            return lambda: f.orders.cancel_service_order(f.order, f.technician, " ")
        if path == 2:
            return lambda: f.orders.finish_service_order(f.order, f.technician, {"diagnosis": "New", "performed_service": " "})
        if path == 3:
            return lambda: f.inventory.update_laboratory(f.lab, f._lab_data("REJECTED", name=""))
        if path == 4:
            return lambda: f.inventory.update_computer_case(f.case, f._asset_data("REJECTED", manufacturer=""))
        if path == 5:
            return lambda: f.inventory.update_monitor(f.monitor, f._asset_data("REJECTED", manufacturer=""))
        method = (f.inventory.unassign_computer_case_from_workstation if path == 6
                  else f.inventory.unassign_monitor_from_workstation)
        return lambda: method(f.station, f.technician, {"operational_status": "EM_MANUTENCAO", "movement_reason": " "})

    def _check_admission(self, api, path, valid, decision):
        session = db.session()
        before = self._snapshot()
        code = self._bulk_write(api)
        original = "ORIGINAL" if api == "bulk_update_mappings" else None
        self.assertEqual("PENDING", self._notes(code))  # Real SQL, not a blocked API or identity-map value.
        self.assertEqual(original, self._notes(code, independent=True))
        self.assertFalse(session.new or session.dirty or session.deleted)
        transaction = session.get_transaction()
        operation = self.fixture._valid_paths()[path][1] if valid else self._invalid_operation(path)
        error = None
        with patch.object(session, "commit", wraps=session.commit) as commit_spy:
            with patch.object(session, "rollback", wraps=session.rollback) as rollback_spy:
                try:
                    operation()
                except Exception as caught:
                    error = caught
                # Capture the historical failure *before* asserting admission.
                self.evidence = {
                    "api": api, "path": PATHS[path], "input": "valid" if valid else "invalid", "decision": decision,
                    "service_error": type(error).__name__ if error else None, "message": str(error) if error else None,
                    "service_commit_calls": commit_spy.call_count, "service_rollback_calls": rollback_spy.call_count,
                    "same_transaction": session.get_transaction() is transaction,
                    "pending_before": "PENDING", "pending_after": self._notes(code),
                    "independent_before": original, "independent_after": self._notes(code, independent=True),
                    "protected_before": before, "protected_after": self._snapshot(),
                }
                self.assertIsInstance(error, ValueError)
                self.assertIn("pending Session work", str(error))
                self.assertEqual(0, commit_spy.call_count)
                self.assertEqual(0, rollback_spy.call_count)
        self.assertIs(transaction, session.get_transaction())
        self.assertTrue(session.is_active)
        self.assertEqual("PENDING", self._notes(code))
        self.assertEqual(original, self._notes(code, independent=True))
        self.assertEqual(before, self._snapshot())
        getattr(session, decision)()  # Only the caller decides here.
        expected = "PENDING" if decision == "commit" else original
        self.assertEqual(expected, self._notes(code, independent=True))
        self.assertFalse(session.info.get(WRITE_KEY))
        self.assertEqual(before, self._snapshot())
        self.evidence["independent_after_caller_decision"] = expected
        self.evidence["marker_cleared"] = True
        self.fixture._follow_with_valid_operation()

    def test_bulk_apis_work_normally_and_preserve_options(self):
        session = db.session()
        first = Laboratory(code="DEFAULTS", name="Defaults", pavilion="P1")
        self.assertIsNone(session.bulk_save_objects(
            (item for item in [first]), return_defaults=True, update_changed_only=False, preserve_order=False,
        ))
        self.assertIsNotNone(first.id)
        self.assertNotIn(first, session)
        mappings = [dict(code="MAPPINGS", name="Mappings", pavilion="P1", notes=None)]
        self.assertIsNone(session.bulk_insert_mappings(
            Laboratory.__mapper__, (item for item in mappings), return_defaults=True, render_nulls=True,
        ))
        self.assertIsNotNone(mappings[0]["id"])
        self.assertIsNone(session.bulk_update_mappings(
            Laboratory.__mapper__, (item for item in [dict(id=self.sentinel_id, notes="UPDATED")]),
        ))
        session.commit()
        with self.reader.connect() as connection:
            self.assertEqual(1, len(connection.execute(select(Laboratory.id).where(Laboratory.code == "DEFAULTS")).all()))
            self.assertEqual(1, len(connection.execute(select(Laboratory.id).where(Laboratory.code == "MAPPINGS")).all()))
        self.assertEqual("UPDATED", self._notes("SENTINEL", independent=True))
        self.assertFalse(session.info.get(WRITE_KEY))
        # bulk_save_objects must also retain UPDATE behavior for detached objects.
        loaded = session.get(Laboratory, self.sentinel_id)
        session.expunge(loaded)
        loaded.notes = "DETACHED UPDATE"
        session.bulk_save_objects([loaded])
        session.commit()
        self.assertEqual("DETACHED UPDATE", self._notes("SENTINEL", independent=True))

    def test_failed_bulk_calls_remain_recoverable(self):
        for api in APIS:
            with self.subTest(api=api):
                session = db.session()
                try:
                    if api == "bulk_save_objects":
                        session.bulk_save_objects([Laboratory(code="BAD", name=None, pavilion="P1")])
                    elif api == "bulk_insert_mappings":
                        session.bulk_insert_mappings(Laboratory, [dict(code="BAD", name=None, pavilion="P1")])
                    else:
                        session.bulk_update_mappings(Laboratory, [dict(id=self.sentinel_id, name=None)])
                except IntegrityError:
                    pass
                else:
                    self.fail("The original bulk API must raise its database integrity error.")
                self.assertFalse(session.is_active)
                with self.assertRaisesRegex(ValueError, "pending Session work"):
                    self.fixture._valid_paths()[3][1]()
                self.assertFalse(session.is_active)  # The service must not recover caller-owned failure.
                session.rollback()
                self.assertTrue(session.is_active)
                self.assertFalse(session.info.get(WRITE_KEY))
                self.fixture._follow_with_valid_operation()

    def test_root_cleanup_after_commit_rollback_close_and_remove(self):
        for api in APIS:
            for action in ("commit", "rollback", "close", "remove"):
                with self.subTest(api=api, action=action):
                    session = db.session()
                    self._bulk_write(api)
                    self.assertTrue(session.info.get(WRITE_KEY))
                    if action == "remove":
                        db.session.remove()
                    else:
                        getattr(session, action)()
                    self.assertFalse(session.info.get(WRITE_KEY))
                    self.fixture.other_lab = db.session.get(Laboratory, self.fixture.other_lab_id)
                    self.fixture._follow_with_valid_operation()
                    # Keep the next insertion independent from the previous subcase.
                    db.session.query(Laboratory).filter_by(code="BULK-INSERT").delete()
                    db.session.commit()

    def test_nested_bulk_marker_lasts_until_root_ends(self):
        for api in APIS:
            for decision in ("commit", "rollback"):
                with self.subTest(api=api, decision=decision):
                    session = db.session()
                    nested = session.begin_nested()
                    self._bulk_write(api)
                    getattr(nested, decision)()
                    self.assertTrue(session.info.get(WRITE_KEY))
                    with self.assertRaisesRegex(ValueError, "pending Session work"):
                        self.fixture._valid_paths()[3][1]()
                    session.rollback()
                    self.assertFalse(session.info.get(WRITE_KEY))
                    self.fixture._follow_with_valid_operation()

    def test_empty_bulk_inputs_do_not_block_idle_or_read_autobegin(self):
        for api in APIS:
            with self.subTest(api=api):
                db.session.rollback()
                session = db.session()
                if api == "bulk_save_objects":
                    session.bulk_save_objects(iter(()))
                else:
                    getattr(session, api)(Laboratory, iter(()))
                self.assertFalse(session.info.get(WRITE_KEY))
                self.fixture._valid_paths()[3][1]()
                session.scalar(select(Laboratory.id).where(Laboratory.id == self.sentinel_id))
                self.fixture._valid_paths()[3][1]()

    def test_input_failure_before_transaction_does_not_leave_stale_marker(self):
        for api in APIS:
            with self.subTest(api=api):
                db.session.rollback()
                session = db.session()
                # bulk_save_objects exposes AttributeError for unmapped inputs
                # in SQLAlchemy 2.0.49; keep that native exception unwrapped.
                with self.assertRaises((AttributeError, UnmappedClassError, UnmappedInstanceError)):
                    if api == "bulk_save_objects":
                        session.bulk_save_objects([object()])
                    else:
                        getattr(session, api)(object, [dict(id=1, notes="Unmapped input")])
                self.assertFalse(session.in_transaction())
                self.assertFalse(session.info.get(WRITE_KEY))
                self.fixture._follow_with_valid_operation()

    def test_bulk_generator_failure_preserves_native_recovery_contract(self):
        def partial_objects():
            yield Laboratory(code="BULK-INSERT", name="Partial", pavilion="P1", notes="PENDING")
            # A second mapper causes the first group to be executed before the
            # source iterable fails while SQLAlchemy prepares the next group.
            yield Monitor(asset_tag="PARTIAL", manufacturer="Fixture", model="Fixture")
            raise RuntimeError("Input generator failed")
        session = db.session()
        with self.assertRaisesRegex(RuntimeError, "Input generator failed"):
            session.bulk_save_objects(partial_objects())
        # Native bulk processing rolls back on a later batch error and leaves
        # the root inactive. The override must preserve that original behavior.
        self.assertFalse(session.is_active)
        with self.assertRaisesRegex(ValueError, "pending Session work"):
            self.fixture._valid_paths()[3][1]()
        session.rollback()
        self.assertIsNone(self._notes("BULK-INSERT", independent=True))
        self.assertFalse(session.info.get(WRITE_KEY))
        self.fixture._follow_with_valid_operation()


def _matrix_test(api, path, valid, decision):
    def test(self):
        self._check_admission(api, path, valid, decision)
    return test


for _api in APIS:
    for _path, _name in enumerate(PATHS):
        for _valid in (True, False):
            for _decision in ("commit", "rollback"):
                _test_name = f"test_admission_{_api}_{_name}_{'valid' if _valid else 'invalid'}_caller_{_decision}"
                setattr(BulkTransactionOwnershipTestCase, _test_name, _matrix_test(_api, _path, _valid, _decision))


if __name__ == "__main__":
    unittest.main()
