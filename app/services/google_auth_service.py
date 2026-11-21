import hashlib
import hmac
import re
import secrets
import time

from sqlalchemy.exc import IntegrityError

from app.domain.models import GoogleOIDCAttempt, Usuario
from app.repositories.google_oidc_attempt_repository import GoogleOIDCAttemptRepository
from app.repositories.usuario_repository import UsuarioRepository
from app.security.google_oidc import GoogleIdentity, GoogleOIDC, GoogleOIDCRejected
from app.services.auth_service import AuthService
from app.transactions import atomic_service_operation


GOOGLE_ATTEMPT_MAX_AGE = 300
_CORRELATION_VALUE = re.compile(r"[A-Za-z0-9_-]{43}")


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _browser_digest(browser: str, local_session: str | None) -> str:
    return _digest(f"{browser}:{local_session or ''}")


class GoogleAuthService:
    def __init__(self) -> None:
        self.attempts = GoogleOIDCAttemptRepository()
        self.users = UsuarioRepository()

    @atomic_service_operation
    def open_local_session(self, user_id: int, lifetime: int) -> str:
        nonce = secrets.token_urlsafe(32)
        self.attempts.open_local_session(_digest(nonce), user_id, int(time.time()) + lifetime)
        return nonce

    @atomic_service_operation
    def close_local_session(self, local_session: str) -> None:
        self.attempts.close_local_session(_digest(local_session))

    @atomic_service_operation
    def start(
        self, provider: GoogleOIDC, prior_browser: str | None, *,
        user_id: int | None = None, local_session: str | None = None, password: str = "",
    ) -> tuple[str, str]:
        password_digest = None
        if user_id is not None:
            user = self.users.find_current_by_id(user_id)
            if (
                user is None or not user.ativo or user.google_subject is not None
                or not AuthService.verificar_senha(password, user.senha_hash)
            ):
                raise GoogleOIDCRejected
            password_digest = _digest(user.senha_hash)

        now = int(time.time())
        expires_at = now + GOOGLE_ATTEMPT_MAX_AGE
        local_session_digest = None
        if user_id is not None:
            if local_session is None:
                raise GoogleOIDCRejected
            local_session_digest = _digest(local_session)
            local_expiry = self.attempts.lock_local_session(local_session_digest, user_id, now)
            if local_expiry is None:
                raise GoogleOIDCRejected
            expires_at = min(expires_at, local_expiry)
        state, browser, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
        self.attempts.create(GoogleOIDCAttempt(
            state_digest=_digest(state),
            browser_digest=_browser_digest(browser, local_session),
            nonce=nonce,
            code_verifier=verifier,
            expires_at=expires_at,
            user_id=user_id,
            local_session_digest=local_session_digest,
            password_digest=password_digest,
        ), _browser_digest(prior_browser, local_session) if prior_browser else None)
        return provider.authorization_url(state, nonce, verifier), browser

    @atomic_service_operation
    def claim(self, state: str, browser: str, user_id: int | None, local_session: str | None):
        if not _CORRELATION_VALUE.fullmatch(state) or not _CORRELATION_VALUE.fullmatch(browser):
            raise GoogleOIDCRejected
        attempt = self.attempts.claim(
            _digest(state), _browser_digest(browser, local_session), int(time.time()), user_id,
            _digest(local_session) if local_session else None,
        )
        if attempt is None:
            raise GoogleOIDCRejected
        return attempt

    @atomic_service_operation
    def cancel(self, browser: str, local_session: str | None) -> None:
        if _CORRELATION_VALUE.fullmatch(browser):
            self.attempts.cancel(_browser_digest(browser, local_session))

    @atomic_service_operation
    def purge_expired(self) -> int:
        now = int(time.time())
        removed = self.attempts.purge_expired(now)
        self.attempts.commit()
        return removed

    @atomic_service_operation
    def finish(
        self, state: str, browser: str, user_id: int | None,
        local_session: str | None, identity: GoogleIdentity, password_digest: str | None,
    ) -> Usuario | None:
        if not self.attempts.finish(
            _digest(state), _browser_digest(browser, local_session), int(time.time()),
            _digest(local_session) if local_session else None,
        ):
            raise GoogleOIDCRejected
        if user_id is not None:
            self._link(user_id, identity, password_digest)
            return None

        user = self.users.find_by_google_subject(identity.subject)
        if user is None or not user.ativo:
            raise GoogleOIDCRejected
        self.attempts.commit()
        return user

    def _link(self, user_id: int, identity: GoogleIdentity, password_digest: str | None) -> None:
        user = self.users.find_current_by_id(user_id)
        if (
            user is None or not user.ativo or user.google_subject is not None
            or user.email.strip().lower() != identity.email
            or password_digest is None
            or not hmac.compare_digest(_digest(user.senha_hash), password_digest)
        ):
            raise GoogleOIDCRejected
        try:
            if not self.users.link_google_subject(user, identity.subject):
                raise GoogleOIDCRejected
        except IntegrityError as error:
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint == "uq_usuario_google_subject" or (
                getattr(error.orig, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE"
                and str(error.orig) == "UNIQUE constraint failed: usuario.google_subject"
            ):
                raise GoogleOIDCRejected from None
            raise
