"""Remove the unused verification digest from local access requests."""

from alembic import op
import sqlalchemy as sa


revision = "6a4f3cb915d2"
down_revision = "2b6a9d8c4e71"
branch_labels = None
depends_on = None

_DECISION_CHECK = "ck_access_request_decision"


def upgrade():
    op.drop_constraint(_DECISION_CHECK, "access_request", type_="check")
    op.drop_column("access_request", "verification_digest")
    op.create_check_constraint(
        _DECISION_CHECK, "access_request",
        "(status = 'PENDING' AND password_hash IS NOT NULL AND decided_by_id IS NULL "
        "AND decided_at IS NULL AND approved_user_id IS NULL) OR "
        "(status IN ('APPROVED', 'REFUSED') AND password_hash IS NULL AND decided_by_id IS NOT NULL "
        "AND decided_at IS NOT NULL AND ((status = 'APPROVED' AND approved_user_id IS NOT NULL) OR "
        "(status = 'REFUSED' AND approved_user_id IS NULL)))",
    )


def downgrade():
    # The previous schema requires an original digest for each pending request.
    if op.get_bind().scalar(sa.text("SELECT 1 FROM access_request WHERE status = 'PENDING' LIMIT 1")):
        raise RuntimeError("Cannot restore verification for pending access requests without their original digests.")

    op.drop_constraint(_DECISION_CHECK, "access_request", type_="check")
    op.add_column("access_request", sa.Column("verification_digest", sa.String(64)))
    op.create_check_constraint(
        _DECISION_CHECK, "access_request",
        "(status = 'PENDING' AND password_hash IS NOT NULL AND verification_digest IS NOT NULL "
        "AND decided_by_id IS NULL AND decided_at IS NULL AND approved_user_id IS NULL) OR "
        "(status IN ('APPROVED', 'REFUSED') AND password_hash IS NULL AND verification_digest IS NULL "
        "AND decided_by_id IS NOT NULL AND decided_at IS NOT NULL "
        "AND ((status = 'APPROVED' AND approved_user_id IS NOT NULL) OR "
        "(status = 'REFUSED' AND approved_user_id IS NULL)))",
    )
