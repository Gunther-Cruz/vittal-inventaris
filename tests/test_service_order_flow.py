from tests.service_fixtures import service_actor, service_data, fixture_rules
import re
import unittest

from app import create_app
from app.extensions import db
from app.services.inventory_service import InventoryService
from app.services.problem_type_service import ProblemTypeService
from app.services.service_order_service import ServiceOrderService
from app.services.ticket_service import TicketService
from app.services.usuario_service import UsuarioService


class ServiceOrderFlowTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()
        self.inventory_service = InventoryService()
        self.problem_type_service = ProblemTypeService()
        self.ticket_service = TicketService()
        self.service_order_service = ServiceOrderService()
        self.usuario_service = UsuarioService()
        self.laboratory = self.inventory_service.create_laboratory(
            {"code": "LAB-10", "name": "Laboratory 10", "pavilion": "Pavilion 10"}
        )
        self.workstation = self.inventory_service.create_workstation(self.laboratory, {"code": "E01"})
        self.technician = self.usuario_service.cadastrar_usuario(
            {"nome": "Tecnico IFRS", "email": "tecnico@ifrs.edu.br", "senha": "SenhaTeste123", "perfil": "TECNICO"}
        )
        self.coordinator = self.usuario_service.cadastrar_usuario(
            {"nome": "Coordenador IFRS", "email": "coord@ifrs.edu.br", "senha": "SenhaTeste123", "perfil": "COORDENADOR"}
        )
        self.professor = self.usuario_service.cadastrar_usuario(
            {"nome": "Professor IFRS", "email": "professor@ifrs.edu.br", "senha": "SenhaTeste123", "perfil": "PROFESSOR"}
        )
        self.problem_lab = self.problem_type_service.create_problem_type(
            service_data({"code": 1190, "scope": "LABORATORY", "name": "Laboratory issue"}),
            user=service_actor(),
        )
        self.problem_ws = self.problem_type_service.create_problem_type(
            service_data({"code": 2190, "scope": "WORKSTATION", "name": "Workstation issue"}),
            user=service_actor(),
        )

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_service_order_list_requires_login(self):
        response = self.client.get("/service-orders")

        self.assertEqual(302, response.status_code)
        self.assertIn("/auth/login", response.headers["Location"])

    def test_professor_cannot_access_service_orders(self):
        self._login("professor@ifrs.edu.br")

        response = self.client.get("/service-orders")

        self.assertEqual(403, response.status_code)

    def test_coordinator_views_but_cannot_create_service_orders(self):
        self._login("coord@ifrs.edu.br")

        list_response = self.client.get("/service-orders")
        new_response = self.client.get("/service-orders/new")

        self.assertEqual(200, list_response.status_code)
        self.assertEqual(403, new_response.status_code)

    def test_technician_creates_standalone_workstation_service_order(self):
        self._login("tecnico@ifrs.edu.br")
        csrf_token = self._csrf_token_from("/service-orders/new")

        response = self.client.post(
            "/service-orders/new",
            data={
                "target_type": "WORKSTATION",
                "workstation_id": self.workstation.id,
                "problem_type_id": self.problem_ws.id,
                "maintenance_type": "INSPECAO",
                "csrf_token": csrf_token,
            },
            follow_redirects=True,
        )

        self.assertEqual(200, response.status_code)
        self.assertIn("Ordem de serviço criada.".encode(), response.data)
        # Interface de 04/12: o alvo aparece com rótulo em português.
        self.assertIn("Estação".encode(), response.data)

    def test_technician_creates_service_order_from_ticket(self):
        ticket = self.ticket_service.open_public_ticket(
            {
                "scope": "LABORATORY",
                "laboratory_id": self.laboratory.id,
                "requester_name": "Aluno IFRS",
                "requester_email": "aluno@ifrs.edu.br",
                "description": "Laboratorio sem rede.",
            }
        )
        self._login("tecnico@ifrs.edu.br")
        csrf_token = self._csrf_token_from(f"/service-orders/tickets/{ticket.id}/new")

        response = self.client.post(
            f"/service-orders/tickets/{ticket.id}/new",
            data={
                "problem_type_id": self.problem_lab.id,
                "maintenance_type": "CORRETIVA",
                "csrf_token": csrf_token,
            },
            follow_redirects=True,
        )

        self.assertEqual(200, response.status_code)
        self.assertIn("Ordem de serviço criada para este chamado.".encode(), response.data)
        self.assertIn(ticket.protocol.encode(), response.data)

    def test_finish_service_order_updates_ticket(self):
        ticket = self.ticket_service.open_public_ticket(
            {
                "scope": "LABORATORY",
                "laboratory_id": self.laboratory.id,
                "requester_name": "Aluno IFRS",
                "requester_email": "aluno@ifrs.edu.br",
                "description": "Laboratorio sem energia.",
            }
        )
        service_order = self.service_order_service.create_for_ticket(
            ticket,
            self.technician,
            {"problem_type_id": self.problem_lab.id, "maintenance_type": "CORRETIVA"},
        )
        self._login("tecnico@ifrs.edu.br")
        csrf_token = self._csrf_token_from(f"/service-orders/{service_order.id}")

        response = self.client.post(
            f"/service-orders/{service_order.id}/finish",
            data={
                "diagnosis": "Disjuntor verificado.",
                "performed_service": "Energia restabelecida.",
                "csrf_token": csrf_token,
            },
            follow_redirects=True,
        )

        self.assertEqual(200, response.status_code)
        self.assertIn("Ordem de serviço concluída.".encode(), response.data)
        self.assertIn("Finalizada".encode(), response.data)
        self.assertEqual("EM_ATENDIMENTO", ticket.status.value)

    def test_mutation_requires_csrf(self):
        self._login("tecnico@ifrs.edu.br")

        response = self.client.post(
            "/service-orders/new",
            data={
                "target_type": "LABORATORY",
                "laboratory_id": self.laboratory.id,
                "problem_type_id": self.problem_lab.id,
                "maintenance_type": "CORRETIVA",
            },
        )

        self.assertEqual(400, response.status_code)

    def _login(self, email: str):
        csrf_token = self._csrf_token_from("/auth/login")
        return self.client.post(
            "/auth/login",
            data={"email": email, "senha": "SenhaTeste123", "csrf_token": csrf_token},
        )

    def _csrf_token_from(self, path: str) -> str:
        response = self.client.get(path)
        self.assertEqual(200, response.status_code)
        match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
        self.assertIsNotNone(match)
        return match.group(1).decode("utf-8")


if __name__ == "__main__":
    unittest.main()
