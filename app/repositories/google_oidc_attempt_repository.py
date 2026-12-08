from sqlalchemy import delete, exists, select, update

from app.domain.models.google_oidc_attempt import GoogleOIDCAttempt, GoogleOIDCLocalSession
from app.extensions import db


# ACESSO AO BANCO: tentativas de login pelo Google e sessões locais.
class GoogleOIDCAttemptRepository:
    # Registra uma tentativa de login que começou.
    def create(
        self, attempt: GoogleOIDCAttempt, previous_browser_digest: str | None,
    ) -> None:
        if previous_browser_digest is not None:
            self._delete_for_browser(previous_browser_digest)
        db.session.add(attempt)
        db.session.commit()

    def open_local_session(self, session_digest: str, user_id: int, expires_at: int) -> None:
        db.session.add(GoogleOIDCLocalSession(
            session_digest=session_digest, user_id=user_id, expires_at=expires_at,
        ))
        self.commit()

    def lock_local_session(self, session_digest: str, user_id: int, now: int) -> int | None:
        # Serialize only this OIDC context against logout, through insertion of
        # the attempt. No request to the provider runs under this lock.
        return db.session.execute(select(GoogleOIDCLocalSession.expires_at).where(
            GoogleOIDCLocalSession.session_digest == session_digest,
            GoogleOIDCLocalSession.user_id == user_id,
            GoogleOIDCLocalSession.expires_at > now,
        ).with_for_update()).scalar_one_or_none()

    # Usa a tentativa uma única vez (impede reaproveitar o retorno do Google).
    def claim(
        self, state_digest: str, browser_digest: str, now: int, user_id: int | None,
        local_session_digest: str | None,
    ):
        pending = (
            GoogleOIDCAttempt.state_digest == state_digest,
            GoogleOIDCAttempt.browser_digest == browser_digest,
            GoogleOIDCAttempt.expires_at > now,
            GoogleOIDCAttempt.user_id == user_id,
            GoogleOIDCAttempt.claimed.is_(False),
            *self._local_session_conditions(local_session_digest, now),
        )
        result = db.session.execute(
            select(
                GoogleOIDCAttempt.nonce, GoogleOIDCAttempt.code_verifier,
                GoogleOIDCAttempt.password_digest,
            ).where(*pending),
        ).one_or_none()
        if result is None:
            return None

        # A read alone cannot claim a row. Only the worker that wins this
        # conditional write can use the data it read. Keep the cancellation
        # marker but clear material the worker now owns before the HTTP call.
        claimed = db.session.execute(update(GoogleOIDCAttempt).where(*pending).values(
            claimed=True, nonce=None, code_verifier=None, password_digest=None,
        ).execution_options(synchronize_session=False)).rowcount == 1
        if not claimed:
            return None
        db.session.commit()
        return result

    def finish(
        self, state_digest: str, browser_digest: str, now: int, local_session_digest: str | None,
    ) -> bool:
        # The delete and any local link update commit together. Cancellation
        # competes for the same row, so a callback whose attempt was cancelled
        # during the provider call cannot complete afterwards.
        return db.session.execute(delete(GoogleOIDCAttempt).where(
            GoogleOIDCAttempt.state_digest == state_digest,
            GoogleOIDCAttempt.browser_digest == browser_digest,
            GoogleOIDCAttempt.expires_at > now,
            GoogleOIDCAttempt.claimed.is_(True),
            *self._local_session_conditions(local_session_digest, now),
        ).returning(GoogleOIDCAttempt.state_digest)).scalar_one_or_none() is not None

    def cancel(self, browser_digest: str) -> None:
        self._delete_for_browser(browser_digest)
        self.commit()

    def close_local_session(self, session_digest: str) -> None:
        # PostgreSQL uses the FK to cancel every attempt, including any whose
        # dedicated browser cookie the logout request has never received.
        db.session.execute(delete(GoogleOIDCLocalSession).where(
            GoogleOIDCLocalSession.session_digest == session_digest,
        ))
        self.commit()

    @staticmethod
    def _local_session_conditions(session_digest: str | None, now: int) -> tuple:
        context = GoogleOIDCAttempt.local_session_digest == session_digest
        if session_digest is None:
            return (context,)
        return context, exists().where(
            GoogleOIDCLocalSession.session_digest == session_digest,
            GoogleOIDCLocalSession.expires_at > now,
        )

    @staticmethod
    # Apaga tentativas e sessões vencidas.
    def purge_expired(now: int) -> int:
        # Lock expiring contexts before their children, matching logout and
        # link start. Count the attempts explicitly before cascading contexts.
        db.session.execute(select(GoogleOIDCLocalSession.session_digest).where(
            GoogleOIDCLocalSession.expires_at <= now,
        ).order_by(GoogleOIDCLocalSession.session_digest).with_for_update()).all()
        removed = db.session.execute(delete(GoogleOIDCAttempt).where(
            GoogleOIDCAttempt.expires_at <= now,
        )).rowcount
        db.session.execute(delete(GoogleOIDCLocalSession).where(
            GoogleOIDCLocalSession.expires_at <= now,
        ))
        return removed

    @staticmethod
    def _delete_for_browser(browser_digest: str) -> None:
        db.session.execute(delete(GoogleOIDCAttempt).where(
            GoogleOIDCAttempt.browser_digest == browser_digest,
        ))

    @staticmethod
    def commit() -> None:
        db.session.commit()
