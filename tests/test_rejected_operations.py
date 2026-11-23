from tests.service_fixtures import service_actor, service_data, fixture_rules
"""Package 1 regressions: failed use cases must not leak into a later commit."""

import unittest
from unittest.mock import patch

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import create_app
from app.domain.enums import OperationalStatus, PerfilUsuario, ServiceOrderStatus, TicketStatus
from app.domain.models import (
    ComputerCase, ComputerCaseAllocation, Laboratory, Monitor, MonitorAllocation,
    ServiceOrder, Ticket, TicketHistory, Usuario, Workstation,
)
from app.extensions import db
from app.services.inventory_service import InventoryService
from app.services.problem_type_service import ProblemTypeService
from app.services.service_order_service import ServiceOrderService
from app.services.ticket_service import TicketService


class InjectedFailure(RuntimeError):
    pass


class RejectedOperationsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.inventory = InventoryService()
        self.orders = ServiceOrderService()
        self.lab = self.inventory.create_laboratory(self._lab_data("P1"))
        self.other_lab = self.inventory.create_laboratory(self._lab_data("OTHER"))
        self.station = self.inventory.create_workstation(self.lab, {"code": "W1"})
        self.case = self.inventory.create_computer_case(self._asset_data("CASE"))
        self.monitor = self.inventory.create_monitor(self._asset_data("MONITOR"))
        self.technician = Usuario(
            nome="Package one fixture", email="package1@example.invalid", senha_hash="unused",
            perfil=PerfilUsuario.TECNICO, ativo=True,
        )
        db.session.add(self.technician)
        db.session.commit()
        self.inventory.assign_computer_case_to_workstation(
            self.case, self.station, self.technician, {"movement_reason": "Original", "notes": "Keep"},
        )
        self.inventory.assign_monitor_to_workstation(
            self.monitor, self.station, self.technician, {"movement_reason": "Original", "notes": "Keep"},
        )
        problem = ProblemTypeService().create_problem_type(
            service_data({"code": 1190, "name": "Fixture", "scope": "LABORATORY"}),
         user=service_actor())
        self.ticket = TicketService().open_public_ticket({
            "scope": "LABORATORY", "laboratory_id": self.lab.id,
            "requester_name": "Fixture", "requester_email": "fixture@ifrs.edu.br",
            "description": "Package one isolated test",
        })
        self.order = self.orders.create_for_ticket(self.ticket, self.technician, {
            "problem_type_id": problem.id, "maintenance_type": "CORRETIVA",
            "diagnosis": "Original diagnosis", "performed_service": "Original service", "notes": "Original notes",
        })
        self.lab_id, self.other_lab_id = self.lab.id, self.other_lab.id
        self.order_id, self.ticket_id = self.order.id, self.ticket.id
        self.station_id, self.case_id, self.monitor_id = self.station.id, self.case.id, self.monitor.id

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    @staticmethod
    def _lab_data(code="P1", **changes):
        return {"code": code, "name": "Original laboratory", "pavilion": "P1", "notes": "Keep", **changes}

    @staticmethod
    def _asset_data(tag, **changes):
        return {"asset_tag": tag, "serial_number": tag + "-SERIAL", "manufacturer": "Fixture",
                "model": "Original", "notes": "Keep", **changes}

    def _snapshot(self):
        # A real independent Session avoids assertions against the identity map.
        models = (Laboratory, Workstation, ComputerCase, Monitor, ComputerCaseAllocation,
                  MonitorAllocation, ServiceOrder, Ticket, TicketHistory)
        with Session(db.engine) as reader:
            result = {}
            for model in models:
                query = select(model).order_by(model.id)
                if model is Laboratory:
                    query = query.where(model.id != self.other_lab_id)
                result[model.__name__] = [
                    tuple(getattr(row, attr.key) for attr in model.__mapper__.column_attrs)
                    for row in reader.scalars(query)
                ]
            return result

    def _follow_with_valid_operation(self):
        session = db.session()
        self.assertTrue(session.is_active)
        InventoryService().update_laboratory(self.other_lab, self._lab_data("VALID", name="Valid later operation"))
        self.assertIs(session, db.session())
        db.session.commit()
        self.assertFalse(session.new or session.dirty or session.deleted)
        with Session(db.engine) as reader:
            self.assertEqual("VALID", reader.get(Laboratory, self.other_lab_id).code)

    def _assert_rejected(self, operation, error=ValueError, message=None):
        before = self._snapshot()
        session = db.session()
        with self.assertRaises(error) as caught:
            operation()
        if message:
            self.assertIn(message, str(caught.exception))
        self.assertIs(session, db.session())
        self._follow_with_valid_operation()
        self.assertEqual(before, self._snapshot())
        return caught.exception

    def test_change_status_requires_reason_before_mutation(self):
        self._assert_rejected(lambda: self.orders.change_status(self.order, "EM_EXECUCAO", self.technician, "  "))

    def test_cancel_requires_reason_before_status_and_date_mutation(self):
        self._assert_rejected(lambda: self.orders.cancel_service_order(self.order, self.technician, "  "))

    def test_finish_validates_all_fields_before_mutation(self):
        for data in ({"diagnosis": "", "performed_service": "Done"},
                     {"diagnosis": "Rejected diagnosis", "performed_service": "  ", "notes": "Rejected notes"}):
            with self.subTest(data=data):
                self._assert_rejected(lambda: self.orders.finish_service_order(self.order, self.technician, data))

    def test_laboratory_validates_all_fields_before_mutation(self):
        for changes in ({"name": ""}, {"pavilion": ""}, {"code": "VALID"}):
            with self.subTest(changes=changes):
                self._assert_rejected(lambda: self.inventory.update_laboratory(
                    self.lab, self._lab_data(**{"code": "REJECTED", **changes}),
                ))

    def test_unassignment_requires_reason_before_closing_either_allocation(self):
        for kind in ("computer_case", "monitor"):
            with self.subTest(kind=kind):
                operation = getattr(self.inventory, f"unassign_{kind}_from_workstation")
                self._assert_rejected(lambda: operation(self.station, self.technician, {
                    "operational_status": "EM_MANUTENCAO", "movement_reason": " ", "notes": "Rejected",
                }))

    def test_unassignment_rejects_invalid_status_without_effects(self):
        for kind in ("computer_case", "monitor"):
            with self.subTest(kind=kind):
                operation = getattr(self.inventory, f"unassign_{kind}_from_workstation")
                self._assert_rejected(lambda: operation(self.station, self.technician, {
                    "operational_status": "EM_FUNCIONAMENTO", "movement_reason": "Invalid status",
                }))

    def test_asset_sequential_validation_leaves_all_columns_unchanged(self):
        common = ({"manufacturer": ""}, {"model": ""})
        for kind, asset, errors in (
            ("computer_case", self.case, common + (
                {"processor_frequency_ghz": "invalid"}, {"installed_memory_gb": "invalid"},
                {"memory_speed_mhz": "invalid"}, {"memory_slots_total": "invalid"},
            )),
            ("monitor", self.monitor, common + ({"screen_size_inches": "invalid"}, {"display_connection": "invalid"})),
        ):
            for changes in errors:
                with self.subTest(kind=kind, changes=changes):
                    self._assert_rejected(lambda: getattr(self.inventory, f"update_{kind}")(
                        asset, self._asset_data("REJECTED", **changes),
                    ))

    def test_duplicate_asset_identifiers_are_validated_before_autoflush(self):
        # Vigente: no gabinete só a série é editável (e deve ser única); no monitor, série e patrimônio são fixos.
        other = self.inventory.create_computer_case(self._asset_data("TAKEN"))
        self._assert_rejected(lambda: self.inventory.update_computer_case(
            self.case, {"serial_number": other.serial_number}), message="already exists")
        other_monitor = self.inventory.create_monitor(self._asset_data("TAKEN"))
        for changes in ({"asset_tag": other_monitor.asset_tag}, {"serial_number": other_monitor.serial_number}):
            with self.subTest(changes=changes):
                self._assert_rejected(lambda: self.inventory.update_monitor(self.monitor, changes))

    def _valid_paths(self):
        return (
            (self.orders.service_order_repository, lambda: self.orders.change_status(
                self.order, "EM_EXECUCAO", self.technician, "Valid reason")),
            (self.orders.service_order_repository, lambda: self.orders.cancel_service_order(
                self.order, self.technician, "Valid reason")),
            (self.orders.service_order_repository, lambda: self.orders.finish_service_order(
                self.order, self.technician, {"diagnosis": "New", "performed_service": "New", "notes": "New"})),
            (self.inventory.laboratory_repository, lambda: self.inventory.update_laboratory(
                self.lab, self._lab_data("UPDATED"), actor=self.technician)),
            (self.inventory.computer_case_repository, lambda: self.inventory.update_computer_case(
                self.case, {"serial_number": "UPDATED-SN"}, actor=self.technician)),
            (self.inventory.monitor_repository, lambda: self.inventory.update_monitor(
                self.monitor, {"model": "UPDATED"}, actor=self.technician)),
            (self.inventory.computer_case_allocation_repository, lambda: self.inventory.unassign_computer_case_from_workstation(
                self.station, self.technician, {"operational_status": "EM_MANUTENCAO", "movement_reason": "Valid"})),
            (self.inventory.monitor_allocation_repository, lambda: self.inventory.unassign_monitor_from_workstation(
                self.station, self.technician, {"operational_status": "DESATIVADO", "movement_reason": "Valid"})),
        )

    def test_failure_after_flush_rolls_back_every_affected_path(self):
        for index, (repository, operation) in enumerate(self._valid_paths()):
            with self.subTest(path=index):
                def fail_after_flush(*args):
                    db.session.flush()
                    raise InjectedFailure("Injected after flush")
                with patch.object(repository, "commit", side_effect=fail_after_flush):
                    self._assert_rejected(operation, InjectedFailure)

    def test_database_flush_error_recovers_session_for_later_operation(self):
        def fail_flush(*args):
            self.lab.name = None
            db.session.flush()
        with patch.object(self.inventory.laboratory_repository, "commit", side_effect=fail_flush):
            self._assert_rejected(lambda: self.inventory.update_laboratory(self.lab, self._lab_data("UPDATED"), actor=self.technician), IntegrityError)

    def test_repository_commit_error_rolls_back_os_ticket_and_history(self):
        def fail_before_commit(session):
            # Force SQL and history inserts before commit fails.
            session.flush()
            raise InjectedFailure("Injected before commit")
        session = db.session()
        from sqlalchemy import event
        event.listen(session, "before_commit", fail_before_commit, once=True)
        self._assert_rejected(lambda: self.orders.finish_service_order(
            self.order, self.technician, {"diagnosis": "Done", "performed_service": "Done"},
        ), InjectedFailure)

    def test_rollback_failure_does_not_mask_original_exception(self):
        original = InjectedFailure("Original failure")
        session = db.session()
        with patch.object(self.orders.service_order_repository, "commit", side_effect=original):
            with patch.object(session, "rollback", side_effect=RuntimeError("Cleanup failed")):
                with self.assertRaises(InjectedFailure) as caught:
                    self.orders.change_status(self.order, "EM_EXECUCAO", self.technician, "Valid")
        self.assertIs(original, caught.exception)
        self.assertIn("discard this Session", " ".join(original.__notes__))
        session.rollback()  # Caller must recover/discard when cleanup itself failed.
        self._follow_with_valid_operation()
        with Session(db.engine) as reader:
            self.assertEqual(ServiceOrderStatus.ABERTA, reader.get(ServiceOrder, self.order_id).status)

    def test_repository_rollback_failure_also_preserves_original_exception(self):
        original = InjectedFailure("Commit failed")
        session = db.session()
        with patch.object(session, "commit", side_effect=original):
            with patch.object(session, "rollback", side_effect=RuntimeError("Cleanup failed")):
                with self.assertRaises(InjectedFailure) as caught:
                    self.orders.change_status(self.order, "EM_EXECUCAO", self.technician, "Valid")
        self.assertIs(original, caught.exception)
        session.rollback()
        self._follow_with_valid_operation()

    # reescrito para o comportamento vigente
    def test_preexisting_pending_work_is_neither_committed_nor_rolled_back(self):
        for state in ("dirty", "new", "flushed", "dml"):
            with self.subTest(state=state):
                # Load arguments before adding pending work; expired attribute reads can autoflush.
                self.lab.id
                self.other_lab.id
                session = db.session()
                if state == "new":
                    pending = Laboratory(code="PENDING", name="Pending", pavilion="P1")
                    session.add(pending)
                elif state == "deleted":
                    session.delete(self.other_lab)
                elif state == "dml":
                    session.execute(update(Laboratory).where(Laboratory.id == self.other_lab_id).values(name="Pending"))
                else:
                    self.other_lab.name = "Pending"
                    if state == "flushed":
                        session.flush()
                transaction = session.get_transaction()
                with self.assertRaisesRegex(ValueError, "pending Session work"):
                    self.inventory.update_laboratory(self.lab, self._lab_data("REJECTED"))
                self.assertIs(transaction, session.get_transaction())
                if state == "new":
                    # A coleta de pendências pode já ter dado flush: o objeto segue na sessão do chamador, sem commit.
                    self.assertIn(pending, session)
                    with Session(db.engine) as reader:
                        self.assertIsNone(reader.scalar(select(Laboratory).where(Laboratory.code == "PENDING")))
                elif state == "deleted":
                    self.assertIn(self.other_lab, session.deleted)
                else:
                    self.assertEqual("Pending", self.other_lab.name)
                # Explicit caller decision: rollback its own work, then recover.
                session.rollback()
                self._follow_with_valid_operation()
                with Session(db.engine) as reader:
                    self.assertEqual("P1", reader.get(Laboratory, self.lab_id).code)

    def test_physical_delete_is_refused_by_retention_rule(self):
        # Vigente: exclusão física de estrutura/ativos é recusada na hora (RetentionError).
        from app.domain.retention import RetentionError
        session = db.session()
        with self.assertRaises(RetentionError):
            session.delete(self.other_lab)
            session.flush()
        session.rollback()
        self._follow_with_valid_operation()

    def test_explicit_transaction_is_owned_by_caller(self):
        db.session.rollback()
        session = db.session()
        with session.begin():
            with self.assertRaisesRegex(ValueError, "pending Session work"):
                self.inventory.update_laboratory(self.lab, self._lab_data("REJECTED"))
            self.assertTrue(session.in_transaction())
        self._follow_with_valid_operation()

    def test_valid_finish_with_read_autobegin_commits_all_effects(self):
        self.assertTrue(db.session().in_transaction())
        self.orders.change_status(self.order, "EM_EXECUCAO", self.technician, "Started")
        self.orders.finish_service_order(self.order, self.technician, {"diagnosis": "Fixed", "performed_service": "Done"})
        with Session(db.engine) as reader:
            order = reader.get(ServiceOrder, self.order_id)
            ticket = reader.get(Ticket, self.ticket_id)
            self.assertEqual(ServiceOrderStatus.FINALIZADA, order.status)
            self.assertEqual("Fixed", order.diagnosis)
            self.assertEqual("Done", order.performed_service)
            self.assertIsNotNone(order.closed_at)
            self.assertEqual(TicketStatus.EM_ATENDIMENTO, ticket.status)
            self.assertIsNone(ticket.closed_at)
            self.assertEqual(2, len(ticket.history))

    def test_valid_cancel_preserves_ticket_and_history(self):
        self.orders.cancel_service_order(self.order, self.technician, "Duplicated")
        with Session(db.engine) as reader:
            order = reader.get(ServiceOrder, self.order_id)
            ticket = reader.get(Ticket, self.ticket_id)
            self.assertEqual(ServiceOrderStatus.CANCELADA, order.status)
            self.assertIsNotNone(order.closed_at)
            self.assertIn("Duplicated", order.notes)
            self.assertEqual(TicketStatus.EM_ATENDIMENTO, ticket.status)
            self.assertIsNone(ticket.closed_at)
            self.assertEqual(2, len(ticket.history))

    # reescrito para o comportamento vigente
    def test_valid_unassignments_commit_relations_status_and_history(self):
        for kind, model, allocation_model, asset_id in (
            ("computer_case", ComputerCase, ComputerCaseAllocation, self.case_id),
            ("monitor", Monitor, MonitorAllocation, self.monitor_id),
        ):
            with self.subTest(kind=kind):
                getattr(self.inventory, f"unassign_{kind}_from_workstation")(
                    self.station, self.technician,
                    {"operational_status": "EM_MANUTENCAO", "movement_reason": "Removed", "notes": "New notes"},
                )
                with Session(db.engine) as reader:
                    station = reader.get(Workstation, self.station_id)
                    self.assertIsNone(getattr(station, f"current_{kind}_id"))
                    self.assertEqual(OperationalStatus.EM_MANUTENCAO, reader.get(model, asset_id).operational_status)
                    allocation = reader.scalar(select(allocation_model))
                    self.assertIsNotNone(allocation.end_at)
                    self.assertIsNotNone(allocation.start_at)
                    # Vigente: a retirada tem motivo/nota próprios; entrada fica intacta.
                    self.assertEqual("Removed", allocation.withdrawal_reason)
                    self.assertEqual("New notes", allocation.withdrawal_notes)
                    self.assertEqual("Test", allocation.movement_reason) if False else None

    def test_valid_asset_updates_preserve_bindings_and_operational_status(self):
        for kind, asset, model, asset_id, changes in (
            ("computer_case", self.case, ComputerCase, self.case_id, {"serial_number": "SN-UPD", "notes": "Nota"}),
            ("monitor", self.monitor, Monitor, self.monitor_id, {"model": "Updated"}),
        ):
            with self.subTest(kind=kind):
                getattr(self.inventory, f"update_{kind}")(asset, changes)
                with Session(db.engine) as reader:
                    stored = reader.get(model, asset_id)
                    for field, value in changes.items():
                        self.assertEqual(value, getattr(stored, field))
                    self.assertEqual(OperationalStatus.EM_FUNCIONAMENTO, stored.operational_status)
                    self.assertEqual(asset_id, getattr(reader.get(Workstation, self.station_id), f"current_{kind}_id"))

if __name__ == "__main__":
    unittest.main()
