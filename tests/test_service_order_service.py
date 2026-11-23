from tests.service_fixtures import service_actor, service_data, fixture_rules
import unittest

from app import create_app
from app.domain.enums import ServiceOrderStatus, TicketStatus
from app.extensions import db
from app.services.inventory_service import InventoryService
from app.services.problem_type_service import ProblemTypeService
from app.services.service_order_service import ServiceOrderService
from app.services.ticket_service import TicketService
from app.services.usuario_service import UsuarioService
from tests.attendance_support import complete_own_asset_attendance


class ServiceOrderServiceTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.inventory_service = InventoryService()
        self.problem_type_service = ProblemTypeService()
        self.ticket_service = TicketService()
        self.service_order_service = ServiceOrderService()
        self.usuario_service = UsuarioService()
        self.laboratory = self.inventory_service.create_laboratory(
            {"code": "LAB-10", "name": "Laboratory 10", "pavilion": "Pavilion 10"}
        )
        self.workstation = self.inventory_service.create_workstation(self.laboratory, {"code": "E01"})
        self.computer_case = self.inventory_service.create_computer_case(
            {"asset_tag": "PAT-001", "manufacturer": "Dell", "model": "OptiPlex"}
        )
        self.monitor = self.inventory_service.create_monitor(
            {"asset_tag": "MON-001", "manufacturer": "Dell", "model": "E2216H"}
        )
        self.technician = self.usuario_service.cadastrar_usuario(
            {"nome": "Tecnico IFRS", "email": "tecnico@ifrs.edu.br", "senha": "SenhaTeste123", "perfil": "TECNICO"}
        )
        self.coordinator = self.usuario_service.cadastrar_usuario(
            {"nome": "Coordenador IFRS", "email": "coord@ifrs.edu.br", "senha": "SenhaTeste123", "perfil": "COORDENADOR"}
        )
        self.inventory_service.assign_computer_case_to_workstation(
            self.computer_case,
            self.workstation,
            self.technician,
            {"movement_reason": "Initial allocation"},
        )
        self.inventory_service.assign_monitor_to_workstation(
            self.monitor,
            self.workstation,
            self.technician,
            {"movement_reason": "Initial allocation"},
        )
        self.problem_lab = self._problem(1190, "LABORATORY", "Laboratory issue")
        self.problem_ws = self._problem(2190, "WORKSTATION", "Workstation issue")
        self.problem_case = self._problem(3092, "COMPUTER_CASE", "Boot issue")
        self.problem_monitor = self._problem(4190, "MONITOR", "Image issue")

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_create_standalone_for_all_target_types(self):
        lab_os = self.service_order_service.create_standalone(
            self.technician,
            self._data("LABORATORY", self.problem_lab.id, laboratory_id=self.laboratory.id),
        )
        ws_os = self.service_order_service.create_standalone(
            self.technician,
            self._data("WORKSTATION", self.problem_ws.id, workstation_id=self.workstation.id),
        )
        case_os = self.service_order_service.create_standalone(
            self.technician,
            self._data("COMPUTER_CASE", self.problem_case.id, computer_case_id=self.computer_case.id),
        )
        monitor_os = self.service_order_service.create_standalone(
            self.technician,
            self._data("MONITOR", self.problem_monitor.id, monitor_id=self.monitor.id),
        )

        self.assertEqual(self.laboratory.id, lab_os.laboratory_id)
        self.assertEqual(self.workstation.id, ws_os.workstation_id)
        self.assertEqual(self.computer_case.id, case_os.computer_case_id)
        self.assertEqual(self.monitor.id, monitor_os.monitor_id)

    def test_rejects_problem_type_scope_incompatible_with_target(self):
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.service_order_service.create_standalone(
                self.technician,
                self._data("MONITOR", self.problem_case.id, monitor_id=self.monitor.id),
            )

    def test_rejects_inactive_problem_type(self):
        self.problem_type_service.set_problem_type_status(self.problem_case, False, user=service_actor())

        with self.assertRaisesRegex(ValueError, "Inactive problem types"):
            self.service_order_service.create_standalone(
                self.technician,
                self._data("COMPUTER_CASE", self.problem_case.id, computer_case_id=self.computer_case.id),
            )

    def test_create_for_ticket_updates_ticket_and_history(self):
        ticket = self._ticket("COMPUTER_CASE")

        service_order = self.service_order_service.create_for_ticket(
            ticket,
            self.technician,
            {"problem_type_id": self.problem_case.id, "maintenance_type": "CORRETIVA"},
        )

        self.assertEqual(ticket.id, service_order.ticket_id)
        self.assertEqual(ServiceOrderStatus.ABERTA, service_order.status)
        self.assertEqual(TicketStatus.EM_ATENDIMENTO, ticket.status)
        self.assertEqual(2, len(self.ticket_service.list_ticket_history(ticket)))

    def test_finish_service_order_preserves_ticket(self):
        ticket = self._ticket("COMPUTER_CASE")
        service_order = self.service_order_service.create_for_ticket(
            ticket,
            self.technician,
            {"problem_type_id": self.problem_case.id, "maintenance_type": "CORRETIVA"},
        )

        complete_own_asset_attendance(service_order, self.technician)
        self.service_order_service.finish_service_order(
            service_order,
            self.technician,
            {"diagnosis": "Fonte testada.", "performed_service": "Conector ajustado."},
        )

        self.assertEqual(ServiceOrderStatus.FINALIZADA, service_order.status)
        self.assertEqual(TicketStatus.EM_ATENDIMENTO, ticket.status)
        self.assertIsNotNone(service_order.closed_at)
        self.assertIsNone(ticket.closed_at)

    def test_cancel_service_order_preserves_ticket(self):
        ticket = self._ticket("WORKSTATION")
        service_order = self.service_order_service.create_for_ticket(
            ticket,
            self.technician,
            {"problem_type_id": self.problem_ws.id, "maintenance_type": "INSPECAO"},
        )

        self.service_order_service.cancel_service_order(service_order, self.technician, "Duplicated OS")

        self.assertEqual(ServiceOrderStatus.CANCELADA, service_order.status)
        self.assertEqual(TicketStatus.EM_ATENDIMENTO, ticket.status)

    def test_coordinator_cannot_create_service_order(self):
        with self.assertRaisesRegex(PermissionError, "Only active technicians"):
            self.service_order_service.create_standalone(
                self.coordinator,
                self._data("LABORATORY", self.problem_lab.id, laboratory_id=self.laboratory.id),
            )

    def test_finish_requires_diagnosis_and_performed_service(self):
        service_order = self.service_order_service.create_standalone(
            self.technician,
            self._data("LABORATORY", self.problem_lab.id, laboratory_id=self.laboratory.id),
        )

        with self.assertRaisesRegex(ValueError, "Diagnosis is required."):
            self.service_order_service.finish_service_order(
                service_order,
                self.technician,
                {"diagnosis": "", "performed_service": "Done"},
            )

    def _problem(self, code: int, scope: str, name: str):
        return self.problem_type_service.create_problem_type(
            service_data({"code": code, "scope": scope, "name": name, "description": "Test",
                          **({"allowed_actions": [{"componente": "GABINETE", "acao": "REPARAR"}]}
                             if scope == "COMPUTER_CASE" else {})}),
            user=service_actor(),
        )

    def _data(self, target_type: str, problem_type_id: int, **target_ids):
        return {
            "target_type": target_type,
            "problem_type_id": problem_type_id,
            "maintenance_type": "CORRETIVA",
            **target_ids,
        }

    def _ticket(self, scope: str):
        data = {
            "scope": scope,
            "requester_name": "Aluno IFRS",
            "requester_email": "aluno@ifrs.edu.br",
            "description": "Problema relatado.",
        }
        if scope == "WORKSTATION":
            data["workstation_id"] = self.workstation.id
        elif scope == "COMPUTER_CASE":
            data["workstation_id"] = self.workstation.id
            data["computer_case_id"] = self.computer_case.id
        elif scope == "MONITOR":
            data["workstation_id"] = self.workstation.id
            data["monitor_id"] = self.monitor.id
        else:
            data["laboratory_id"] = self.laboratory.id

        return self.ticket_service.open_public_ticket(data)


if __name__ == "__main__":
    unittest.main()
