from collections.abc import Mapping
from datetime import datetime, timezone
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe

from flask import current_app
from sqlalchemy.exc import IntegrityError

from app.domain.enums import PerfilUsuario
from app.domain.field_limits import USER_NAME_MAX
from app.domain.institutional_email import normalize_email
from app.domain.models.access_request import AccessRequest
from app.domain.models.usuario import Usuario
from app.repositories.access_request_repository import AccessRequestRepository, is_email_uniqueness_conflict
from app.repositories.usuario_repository import UsuarioRepository
from app.services.auth_service import AuthService
from app.services.service_authorization import require_actor
from app.transactions import atomic_service_operation


REQUESTABLE_ROLES = (PerfilUsuario.PROFESSOR, PerfilUsuario.TECNICO)
COORDINATOR_ONLY = (PerfilUsuario.COORDENADOR,)


class AccessRequestService:
    def __init__(self):
        self.requests = AccessRequestRepository()
        self.users = UsuarioRepository()

    def submit(self, data: Mapping[str, str]) -> str:
        code = token_urlsafe(16)
        try:
            self._submit(data, sha256(code.encode("ascii")).hexdigest())
        except IntegrityError as error:
            if not is_email_uniqueness_conflict(error, "access_request", "uq_access_request_pending_email"):
                raise
            # The atomic guard already rolled back a competing submission.
        # Unused codes are indistinguishable in the public response. Only the
        # code tied to the retained request can authorize that request.
        return code

    @atomic_service_operation
    def _submit(self, data: Mapping[str, str], verification_digest: str) -> None:
        role = next((role for role in REQUESTABLE_ROLES if role.value == data.get("perfil")), None)
        if role is None:
            raise ValueError("Selecione Professor ou Técnico.")
        name = data.get("nome", "").strip()
        if (
            not name or len(name) > USER_NAME_MAX
            or any(not char.isprintable() for char in name)
        ):
            raise ValueError(f"Informe um nome válido de até {USER_NAME_MAX} caracteres.")
        try:
            email = normalize_email(data.get("email", ""), current_app.config["ACCESS_REQUEST_EMAIL_DOMAINS"])
        except ValueError:
            raise ValueError("Informe um e-mail com um dos domínios permitidos.") from None
        password = data.get("senha", "")
        if not 8 <= len(password) <= 128:
            raise ValueError("A senha deve ter de 8 a 128 caracteres.")
        if password != data.get("confirmacao_senha", ""):
            raise ValueError("A confirmação da senha não confere.")
        if self.users.buscar_por_email(email) is not None or self.requests.has_pending(email):
            return

        self.requests.save(AccessRequest(
            name=name, email=email, requested_role=role.value,
            password_hash=AuthService.gerar_hash_senha(password),
            verification_digest=verification_digest,
            status="PENDING", requested_at=datetime.now(timezone.utc),
        ))

    def list_requests(self, actor: Usuario, status: str | None) -> list[AccessRequest]:
        require_actor(actor, COORDINATOR_ONLY)
        return self.requests.list_requests(status)

    def count_pending(self, actor: Usuario) -> int:
        require_actor(actor, COORDINATOR_ONLY)
        return self.requests.count_pending()

    @atomic_service_operation
    def decide(self, request_id: int, actor: Usuario, *, decision: str, verified: bool, code: str) -> None:
        require_actor(actor, COORDINATOR_ONLY)
        if decision not in {"approve", "refuse"}:
            raise ValueError("Selecione uma decisão válida.")
        access_request = self.requests.lock(request_id)
        if access_request is None:
            raise LookupError("Solicitação não encontrada.")
        coordinator = require_actor(actor, COORDINATOR_ONLY)
        if access_request.status != "PENDING":
            raise ValueError("Esta solicitação já foi decidida. Confira a fila atual.")

        new_user = None
        if decision == "approve":
            if verified is not True:
                raise ValueError("Confirme a conferência institucional antes de aprovar.")
            code = code.strip()
            if (
                len(code) != 22 or not code.isascii()
                or not compare_digest(sha256(code.encode("ascii")).hexdigest(), access_request.verification_digest)
            ):
                raise ValueError("O código não corresponde a esta solicitação.")
            role = PerfilUsuario(access_request.requested_role)
            if role not in REQUESTABLE_ROLES:
                raise ValueError("Perfil solicitado não permitido.")
            normalize_email(access_request.email, current_app.config["ACCESS_REQUEST_EMAIL_DOMAINS"])
            if self.users.buscar_por_email(access_request.email) is not None:
                raise ValueError("Já existe uma conta para este e-mail. Confira a conta antes de decidir.")
            new_user = Usuario(
                nome=access_request.name, email=access_request.email,
                senha_hash=access_request.password_hash, perfil=role, ativo=True,
                pode_visualizar_dashboard=False,
            )

        try:
            recorded = self.requests.record_decision(
                request_id, coordinator.id, datetime.now(timezone.utc), new_user,
            )
        except IntegrityError as error:
            if is_email_uniqueness_conflict(error, "usuario", "ix_usuario_email"):
                raise ValueError("Já existe uma conta para este e-mail. Confira a conta antes de decidir.") from None
            raise
        if not recorded:
            raise ValueError("Esta solicitação já foi decidida. Confira a fila atual.")
