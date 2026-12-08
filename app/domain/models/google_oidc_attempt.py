from sqlalchemy import false

from app.extensions import db


# TABELA google_oidc_local_session: sessão local criada depois do login pelo Google.
class GoogleOIDCLocalSession(db.Model):
    """Server-side authorization to start links from one password session."""

    __tablename__ = "google_oidc_local_session"

    session_digest = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False)
    expires_at = db.Column(db.BigInteger, nullable=False, index=True)


# TABELA google_oidc_attempt: cada tentativa de login pelo Google (para conferir state e nonce).
class GoogleOIDCAttempt(db.Model):
    """Short-lived, single-use correlation data for a Google callback."""

    __tablename__ = "google_oidc_attempt"
    __table_args__ = (
        # Tentativa já usada não guarda mais os dados secretos; tentativa aberta precisa deles.
        db.CheckConstraint(
            "(claimed AND nonce IS NULL AND code_verifier IS NULL AND password_digest IS NULL) OR "
            "(NOT claimed AND nonce IS NOT NULL AND code_verifier IS NOT NULL "
            "AND ((user_id IS NULL) = (password_digest IS NULL)))",
            name="ck_google_oidc_attempt_claim_material",
        ),
        # Usuário e sessão local aparecem juntos ou não aparecem.
        db.CheckConstraint(
            "(user_id IS NULL) = (local_session_digest IS NULL)", name="ck_google_oidc_attempt_local_session",
        ),
    )

    state_digest = db.Column(db.String(64), primary_key=True)
    browser_digest = db.Column(db.String(64), nullable=False, index=True)
    nonce = db.Column(db.String(43))
    code_verifier = db.Column(db.String(43))
    expires_at = db.Column(db.BigInteger, nullable=False, index=True)
    claimed = db.Column(db.Boolean, nullable=False, server_default=false())
    user_id = db.Column(db.Integer, db.ForeignKey("usuario.id", ondelete="CASCADE"))
    local_session_digest = db.Column(
        db.String(64), db.ForeignKey("google_oidc_local_session.session_digest", ondelete="CASCADE"),
        index=True,
    )
    password_digest = db.Column(db.String(64))
