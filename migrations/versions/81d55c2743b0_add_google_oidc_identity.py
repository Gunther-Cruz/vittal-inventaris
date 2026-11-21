"""Add stable Google identity and one-time OIDC attempts."""

from alembic import op
import sqlalchemy as sa


revision = "81d55c2743b0"
down_revision = "cc4d55dbda16"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("usuario", sa.Column("google_subject", sa.String(255), nullable=True))
    op.create_unique_constraint("uq_usuario_google_subject", "usuario", ["google_subject"])
    op.create_table(
        "google_oidc_local_session",
        sa.Column("session_digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("usuario.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
    )
    op.create_index("ix_google_oidc_local_session_expires_at", "google_oidc_local_session", ["expires_at"])
    op.create_table(
        "google_oidc_attempt",
        sa.Column("state_digest", sa.String(64), primary_key=True),
        sa.Column("browser_digest", sa.String(64), nullable=False),
        sa.Column("nonce", sa.String(43)),
        sa.Column("code_verifier", sa.String(43)),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.Column("claimed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("usuario.id", ondelete="CASCADE")),
        sa.Column("local_session_digest", sa.String(64),
                  sa.ForeignKey("google_oidc_local_session.session_digest", ondelete="CASCADE")),
        sa.Column("password_digest", sa.String(64)),
        sa.CheckConstraint(
            "(claimed AND nonce IS NULL AND code_verifier IS NULL AND password_digest IS NULL) OR "
            "(NOT claimed AND nonce IS NOT NULL AND code_verifier IS NOT NULL "
            "AND ((user_id IS NULL) = (password_digest IS NULL)))",
            name="ck_google_oidc_attempt_claim_material",
        ),
        sa.CheckConstraint(
            "(user_id IS NULL) = (local_session_digest IS NULL)", name="ck_google_oidc_attempt_local_session",
        ),
    )
    op.create_index("ix_google_oidc_attempt_browser_digest", "google_oidc_attempt", ["browser_digest"])
    op.create_index("ix_google_oidc_attempt_expires_at", "google_oidc_attempt", ["expires_at"])
    op.create_index("ix_google_oidc_attempt_local_session_digest", "google_oidc_attempt", ["local_session_digest"])


def downgrade():
    op.drop_table("google_oidc_attempt")
    op.drop_table("google_oidc_local_session")
    op.drop_constraint("uq_usuario_google_subject", "usuario", type_="unique")
    op.drop_column("usuario", "google_subject")
