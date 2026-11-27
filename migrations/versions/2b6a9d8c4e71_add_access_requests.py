"""Persist local access requests and their decisions."""

from alembic import op
import sqlalchemy as sa


revision = "2b6a9d8c4e71"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "access_request",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("requested_role", sa.String(20), nullable=False),
        sa.Column("password_hash", sa.String(255)),
        sa.Column("verification_digest", sa.String(64)),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decided_by_id", sa.Integer(), sa.ForeignKey("usuario.id")),
        sa.Column("approved_user_id", sa.Integer(), sa.ForeignKey("usuario.id")),
        sa.CheckConstraint("requested_role IN ('PROFESSOR', 'TECNICO')", name="ck_access_request_role"),
        sa.CheckConstraint(
            "(status = 'PENDING' AND password_hash IS NOT NULL AND verification_digest IS NOT NULL "
            "AND decided_by_id IS NULL "
            "AND decided_at IS NULL AND approved_user_id IS NULL) OR "
            "(status IN ('APPROVED', 'REFUSED') AND password_hash IS NULL AND verification_digest IS NULL "
            "AND decided_by_id IS NOT NULL "
            "AND decided_at IS NOT NULL AND ((status = 'APPROVED' AND approved_user_id IS NOT NULL) OR "
            "(status = 'REFUSED' AND approved_user_id IS NULL)))",
            name="ck_access_request_decision",
        ),
    )
    op.create_index(
        "uq_access_request_pending_email", "access_request", ["email"], unique=True,
        postgresql_where=sa.text("status = 'PENDING'"), sqlite_where=sa.text("status = 'PENDING'"),
    )


def downgrade():
    op.drop_table("access_request")
