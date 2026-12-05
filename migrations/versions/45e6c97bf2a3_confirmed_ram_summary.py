"""Store only the confirmed RAM summary and read occurrences from the receipt."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "45e6c97bf2a3"
down_revision = "6a4f3cb915d2"
branch_labels = None
depends_on = None


def _require_empty_configuration_history():
    # This schema cut is for a clean installation, without a data backfill.
    op.execute("LOCK TABLE configuracao_gabinete IN ACCESS EXCLUSIVE MODE")
    existing = op.get_bind().scalar(sa.text("SELECT 1 FROM configuracao_gabinete LIMIT 1"))
    if existing is not None:
        raise RuntimeError("The RAM schema change requires an empty configuration history.")


def upgrade():
    _require_empty_configuration_history()
    op.add_column("gabinete", sa.Column("ram_fabricante", sa.Text(), nullable=True))
    op.add_column("gabinete", sa.Column("ram_capacidade_total_bytes", sa.BigInteger(), nullable=True))
    op.add_column("gabinete", sa.Column("ram_frequencia_hz", sa.BigInteger(), nullable=True))
    op.drop_constraint("ck_config_memory_array", "configuracao_gabinete", type_="check")
    op.drop_column("configuracao_gabinete", "ram")


def downgrade():
    _require_empty_configuration_history()
    op.add_column("configuracao_gabinete", sa.Column("ram", JSONB(none_as_null=True), nullable=False))
    op.create_check_constraint(
        "ck_config_memory_array", "configuracao_gabinete",
        "ram IS NULL OR (CASE WHEN jsonb_typeof(ram) = 'array' THEN jsonb_array_length(ram) > 0 ELSE FALSE END)",
    )
    op.drop_column("gabinete", "ram_frequencia_hz")
    op.drop_column("gabinete", "ram_capacidade_total_bytes")
    op.drop_column("gabinete", "ram_fabricante")
