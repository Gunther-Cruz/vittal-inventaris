"""Rotas críticas de coleta, cadastro por coleta, OS e saúde, por HTTP, contra PostgreSQL.

Cobre rotas que a suíte antiga não exercitava: /health, fila e processamento de coletas,
solicitações de cadastro (listar, abrir, aprovar), assumir/editar/mudar status/cancelar OS
automática e histórico do gabinete. Cada teste prepara seu próprio estado.
"""
import re
import unittest
from datetime import datetime, timedelta, timezone

from app import create_app
from flask import g
from app.domain.enums import RegistrationStatus
from app.domain.models import RegistrationRequest, ServiceOrder, Usuario
from app.extensions import db
from app.services.collection_service import CollectionService
from app.services.registration_service import RegistrationService
from app.services.usuario_service import UsuarioService
from tests import collection_factory as factory


def csrf(client, path):
    page = client.get(path)
    assert page.status_code == 200, (path, page.status_code)
    return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.get_data(as_text=True)).group(1)


class CriticalRoutesTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        if db.engine.dialect.name != "postgresql":
            self.skipTest("Rotas de coleta usam JSONB e travas de linha do PostgreSQL.")
        self.users = UsuarioService()
        self.tech = self.users.provisionar_usuario_administrativo(
            dict(nome="Tecnico Rotas", email="tec.rotas@ifrs.edu.br", senha="SenhaTec#2026", perfil="TECNICO"))
        self.coord = self.users.provisionar_usuario_administrativo(
            dict(nome="Coord Rotas", email="coord.rotas@ifrs.edu.br", senha="SenhaCoord#2026", perfil="COORDENADOR"))
        self.tech_id, self.coord_id = self.tech.id, self.coord.id
        self.receiver = CollectionService()
        self.registrations = RegistrationService()
        self.base_time = datetime.now(timezone.utc) - timedelta(days=5)

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def client(self, user_id):
        # O contexto de aplicação do teste é único: limpa o usuário e o token em cache do cliente anterior.
        g.pop("_login_user", None)
        g.pop("csrf_token", None)
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True
        return client

    def import_report(self, number, collected_at, cid, ram=8):
        state = factory.base_state(None, number)
        state["ram"] = ram
        raw = factory.dumps(factory.report(f"PAT-{number:06d}", cid, collected_at, state)).encode()
        tech = db.session.get(Usuario, self.tech_id)
        result = self.receiver.receive_report(raw, tech)
        return result.collection_id

    def register_case(self, number):
        tech = db.session.get(Usuario, self.tech_id)
        collection_id = self.import_report(number, self.base_time, f"base-{number}")
        request_id = self.registrations.route_collection(collection_id, tech)
        self.registrations.approve(request_id, tech, dict(manufacturer="Dell", model="OptiPlex",
            power_supply_model="Fonte 240W", power_supply_watts="240", power_supply_bivolt="true",
            serial_number=f"SN{number}", batch="L1"))
        return collection_id

    def test_health_is_public_and_reports_ok(self):
        response = self.app.test_client().get("/health")
        self.assertEqual(200, response.status_code)
        self.assertEqual("ok", response.get_json()["status"])

    def test_registration_queue_show_and_approve_by_http(self):
        client = self.client(self.tech_id)
        collection_id = self.import_report(1, self.base_time, "novo-1")
        tech = db.session.get(Usuario, self.tech_id)
        request_id = self.registrations.route_collection(collection_id, tech)
        self.assertEqual(200, client.get("/registrations").status_code)
        self.assertEqual(200, client.get(f"/registrations/{request_id}").status_code)
        token = csrf(client, f"/registrations/{request_id}")
        incomplete = client.post(f"/registrations/{request_id}/approve", data={"csrf_token": token})
        self.assertEqual(400, incomplete.status_code)  # fonte obrigatória
        response = client.post(f"/registrations/{request_id}/approve", data={
            "manufacturer": "Dell", "model": "OptiPlex", "power_supply_model": "Fonte 240W",
            "power_supply_watts": "240", "power_supply_bivolt": "true", "serial_number": "SN-HTTP",
            "batch": "L1", "csrf_token": token})
        self.assertEqual(302, response.status_code)
        db.session.expire_all()
        self.assertEqual(RegistrationStatus.APPROVED, db.session.get(RegistrationRequest, request_id).status)
        # Coordenador não opera cadastros.
        coordinator = self.client(self.coord_id)
        self.assertEqual(403, coordinator.get("/registrations").status_code)


    def test_registration_can_be_rejected_with_reason(self):
        client = self.client(self.tech_id)
        collection_id = self.import_report(2, self.base_time, "novo-2")
        request_id = self.registrations.route_collection(collection_id, db.session.get(Usuario, self.tech_id))
        token = csrf(client, f"/registrations/{request_id}")
        response = client.post(f"/registrations/{request_id}/reject", data={"reason": "Patrimônio duplicado", "csrf_token": token})
        self.assertEqual(302, response.status_code)
        db.session.expire_all()
        self.assertEqual(RegistrationStatus.REJECTED, db.session.get(RegistrationRequest, request_id).status)

    def test_process_collection_pending_queue_history_and_forbidden_roles(self):
        self.register_case(3)
        client = self.client(self.tech_id)
        collection_id = self.import_report(3, datetime.now(timezone.utc) - timedelta(hours=1), "mudanca-ram", ram=64)
        self.registrations.route_collection(collection_id, db.session.get(Usuario, self.tech_id))
        self.assertEqual(200, client.get("/collections/pending").status_code)
        self.assertEqual(200, client.get("/collections/pending?view=all").status_code)
        token = csrf(client, f"/collections/{collection_id}")
        response = client.post(f"/collections/{collection_id}/process", data={"csrf_token": token})
        self.assertEqual(302, response.status_code)
        self.assertEqual(200, client.get(f"/collections/{collection_id}").status_code)
        self.assertEqual(200, client.get("/collections/reviews").status_code)
        self.assertEqual(200, client.get(f"/collections/{collection_id}/review").status_code)
        # Mudança de RAM gerou OS automática.
        orders = db.session.query(ServiceOrder).all()
        self.assertEqual(1, len(orders))
        order = orders[0]
        case_id = order.computer_case_id
        self.assertEqual(200, client.get(f"/computer-cases/{case_id}/history").status_code)
        self.assertEqual(200, client.get(f"/collections/configurations/case/{case_id}").status_code)
        for role_id in (self.coord_id,):
            other = self.client(role_id)
            self.assertEqual(403, other.get("/collections/pending").status_code)
            self.assertEqual(403, other.post(f"/collections/{collection_id}/process",
                                             data={"csrf_token": csrf(other, "/auth/perfil")}).status_code)

    def test_automatic_order_assume_edit_status_and_cancel(self):
        self.register_case(4)
        client = self.client(self.tech_id)
        collection_id = self.import_report(4, datetime.now(timezone.utc) - timedelta(hours=1), "mudanca-ram-4", ram=64)
        self.registrations.route_collection(collection_id, db.session.get(Usuario, self.tech_id))
        client.post(f"/collections/{collection_id}/process", data={"csrf_token": csrf(client, f"/collections/{collection_id}")})
        order = db.session.query(ServiceOrder).one()
        order_id = order.id
        self.assertIsNone(order.technician_id)
        token = csrf(client, f"/service-orders/{order_id}")
        self.assertEqual(302, client.post(f"/service-orders/{order_id}/assume", data={"csrf_token": token}).status_code)
        db.session.expire_all()
        self.assertEqual(self.tech_id, db.session.get(ServiceOrder, order_id).technician_id)
        self.assertEqual(200, client.get(f"/service-orders/{order_id}/edit").status_code)
        cancel = client.post(f"/service-orders/{order_id}/cancel", data={"reason": "Teste de cancelamento", "csrf_token": token})
        self.assertEqual(302, cancel.status_code)
        db.session.expire_all()
        self.assertEqual("CANCELADA", db.session.get(ServiceOrder, order_id).status.value)
        # Coordenador não assume nem cancela.
        coordinator = self.client(self.coord_id)
        forged = csrf(coordinator, "/auth/perfil")
        self.assertEqual(403, coordinator.post(f"/service-orders/{order_id}/assume", data={"csrf_token": forged}).status_code)
        self.assertEqual(403, coordinator.post(f"/service-orders/{order_id}/cancel",
                                               data={"reason": "x", "csrf_token": forged}).status_code)


if __name__ == "__main__":
    unittest.main()
