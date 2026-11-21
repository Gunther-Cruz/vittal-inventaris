"""Retain physical structure/assets/movements and separate withdrawal data.

Revision ID: b7c8d9e0f1a2
Revises: 81d55c2743b0
Create Date: 2026-11-20

Two independent changes, applied together because they share the two movement
tables:

1. Withdrawal data gets its own columns (author, reason, notes). Until now the
   closing UPDATE overwrote the entry reason/notes and never stored who closed
   the movement. Allocations already CLOSED keep a single text pair whose origin
   (entry or withdrawal) cannot be determined, so it is moved to dedicated
   "legacy" columns and the row is flagged. The text is neither lost nor
   presented as the original entry reason, and no withdrawal author is
   inferred. OPEN allocations are left exactly as they are.
2. PostgreSQL rejects physical DELETE/TRUNCATE on laboratories, workstations,
   computer cases, monitors and both movement tables, including rows without
   history. Laboratories are deactivated, stations archived and assets
   discarded through their own flows.

No data row is deleted. This revision is written but not applied by DEV.
"""

from alembic import op
import sqlalchemy as sa


revision = "b7c8d9e0f1a2"
down_revision = "81d55c2743b0"
branch_labels = None
depends_on = None

MOVEMENT_TABLES = (
    ("alocacao_gabinete_estacao", "ck_computer_case_allocation_closure_shape"),
    ("alocacao_monitor_estacao", "ck_monitor_allocation_closure_shape"),
)
PROTECTED_TABLES = (
    "laboratorio",
    "estacao_trabalho",
    "gabinete",
    "monitor",
    "alocacao_gabinete_estacao",
    "alocacao_monitor_estacao",
)
CLOSURE_SHAPE = (
    "(data_fim IS NULL AND id_tecnico_retirada IS NULL AND motivo_retirada IS NULL "
    "AND observacao_retirada IS NULL AND NOT encerramento_legado "
    "AND motivo_encerramento_legado IS NULL AND observacao_encerramento_legado IS NULL) "
    "OR (data_fim IS NOT NULL AND encerramento_legado AND id_tecnico_retirada IS NULL "
    "AND motivo_retirada IS NULL AND observacao_retirada IS NULL) "
    "OR (data_fim IS NOT NULL AND NOT encerramento_legado AND id_tecnico_retirada IS NOT NULL "
    "AND motivo_retirada IS NOT NULL AND length(trim(motivo_retirada)) > 0 "
    "AND motivo_encerramento_legado IS NULL AND observacao_encerramento_legado IS NULL)"
)
GUARD_FUNCTION = "vittal_bloquear_exclusao_fisica"


def _is_postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade():
    for table, constraint in MOVEMENT_TABLES:
        op.add_column(table, sa.Column(
            "id_tecnico_retirada", sa.Integer(), sa.ForeignKey("usuario.id"), nullable=True,
        ))
        op.add_column(table, sa.Column("motivo_retirada", sa.String(255), nullable=True))
        op.add_column(table, sa.Column("observacao_retirada", sa.Text(), nullable=True))
        op.add_column(table, sa.Column(
            "encerramento_legado", sa.Boolean(), nullable=False, server_default=sa.false(),
        ))
        op.add_column(table, sa.Column("motivo_encerramento_legado", sa.String(255), nullable=True))
        op.add_column(table, sa.Column("observacao_encerramento_legado", sa.Text(), nullable=True))
        op.create_index(f"ix_{table}_id_tecnico_retirada", table, ["id_tecnico_retirada"])

        # Closed rows only: move the single uncertain text pair aside and flag
        # the row. Every right-hand side reads the pre-update value of the row.
        op.execute(sa.text(
            f"UPDATE {table} SET encerramento_legado = TRUE, "
            "motivo_encerramento_legado = motivo_movimentacao, "
            "observacao_encerramento_legado = observacao, "
            "motivo_movimentacao = NULL, observacao = NULL "
            "WHERE data_fim IS NOT NULL"
        ))
        op.create_check_constraint(constraint, table, CLOSURE_SHAPE)

    if not _is_postgresql():
        return
    op.execute(sa.text(
        f"""
        CREATE FUNCTION {GUARD_FUNCTION}() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Registros de % sao preservados e nao podem ser excluidos.', TG_TABLE_NAME
                USING ERRCODE = 'restrict_violation';
        END;
        $$
        """
    ))
    for table in PROTECTED_TABLES:
        op.execute(sa.text(
            f"CREATE TRIGGER trg_{table}_retencao_delete BEFORE DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION {GUARD_FUNCTION}()"
        ))
        op.execute(sa.text(
            f"CREATE TRIGGER trg_{table}_retencao_truncate BEFORE TRUNCATE ON {table} "
            f"FOR EACH STATEMENT EXECUTE FUNCTION {GUARD_FUNCTION}()"
        ))


def downgrade():
    if _is_postgresql():
        for table in PROTECTED_TABLES:
            op.execute(sa.text(f"DROP TRIGGER IF EXISTS trg_{table}_retencao_truncate ON {table}"))
            op.execute(sa.text(f"DROP TRIGGER IF EXISTS trg_{table}_retencao_delete ON {table}"))
        op.execute(sa.text(f"DROP FUNCTION IF EXISTS {GUARD_FUNCTION}()"))

    for table, constraint in MOVEMENT_TABLES:
        op.drop_constraint(constraint, table, type_="check")
        # Restore the previous single-text shape. Rows closed in the new format
        # return to the old semantics (closing text replaces entry text); their
        # entry text and the withdrawal author cannot be represented there.
        op.execute(sa.text(
            f"UPDATE {table} SET "
            "motivo_movimentacao = CASE WHEN encerramento_legado THEN motivo_encerramento_legado "
            "ELSE motivo_retirada END, "
            "observacao = CASE WHEN encerramento_legado THEN observacao_encerramento_legado "
            "ELSE observacao_retirada END "
            "WHERE data_fim IS NOT NULL"
        ))
        op.drop_index(f"ix_{table}_id_tecnico_retirada", table_name=table)
        for column in (
            "observacao_encerramento_legado", "motivo_encerramento_legado", "encerramento_legado",
            "observacao_retirada", "motivo_retirada", "id_tecnico_retirada",
        ):
            op.drop_column(table, column)
