"""Move o resumo da RAM confirmada do gabinete para cada versão da configuração.

Antes (45e6c97bf2a3) o resumo ficava em `gabinete` e descrevia só a versão
atual. Agora cada linha de `configuracao_gabinete` guarda o resumo da sua
própria versão, calculado dos módulos da coleta de origem dessa versão.

Revision ID: b3e8d41c7a20
Revises: 45e6c97bf2a3
"""

from alembic import op
import sqlalchemy as sa


revision = "b3e8d41c7a20"
down_revision = "45e6c97bf2a3"
branch_labels = None
depends_on = None


def _summary(modules):
    # Mesma regra de app.domain.ram.summarize_memory, repetida aqui para a
    # migration não depender do código da aplicação.
    modules = [m for m in (modules or []) if isinstance(m, dict)]
    if not modules:
        raise RuntimeError("Configuration version without RAM modules in its origin collection.")
    total = sum(int(m["capacidade_bytes"]) for m in modules)
    manufacturers = {m.get("fabricante") for m in modules}
    frequencies = {m.get("frequencia_hz") for m in modules}
    return {
        "manufacturer": next(iter(manufacturers)) if len(manufacturers) == 1 else None,
        "total": total,
        "frequency": next(iter(frequencies)) if len(frequencies) == 1 else None,
    }


def upgrade():
    op.add_column("configuracao_gabinete", sa.Column("ram_fabricante", sa.Text(), nullable=True))
    op.add_column("configuracao_gabinete", sa.Column("ram_capacidade_total_bytes", sa.BigInteger(), nullable=True))
    op.add_column("configuracao_gabinete", sa.Column("ram_frequencia_hz", sa.BigInteger(), nullable=True))

    bind = op.get_bind()
    rows = bind.execute(sa.text(
        "SELECT c.id, k.relatorio->'dados'->'configuracao'->'memoria'->'modulos' AS modulos "
        "FROM configuracao_gabinete c JOIN coleta k "
        "ON k.id = c.coleta_origem_id AND k.id_gabinete = c.id_gabinete"
    )).mappings().all()
    for row in rows:
        summary = _summary(row["modulos"])
        bind.execute(sa.text(
            "UPDATE configuracao_gabinete SET ram_fabricante = :manufacturer, "
            "ram_capacidade_total_bytes = :total, ram_frequencia_hz = :frequency WHERE id = :id"
        ), {**summary, "id": row["id"]})

    op.alter_column("configuracao_gabinete", "ram_capacidade_total_bytes", nullable=False)
    op.create_check_constraint(
        "ck_config_ram_summary", "configuracao_gabinete",
        "ram_capacidade_total_bytes > 0 AND (ram_frequencia_hz IS NULL OR ram_frequencia_hz > 0)",
    )
    op.drop_column("gabinete", "ram_frequencia_hz")
    op.drop_column("gabinete", "ram_capacidade_total_bytes")
    op.drop_column("gabinete", "ram_fabricante")


def downgrade():
    op.add_column("gabinete", sa.Column("ram_fabricante", sa.Text(), nullable=True))
    op.add_column("gabinete", sa.Column("ram_capacidade_total_bytes", sa.BigInteger(), nullable=True))
    op.add_column("gabinete", sa.Column("ram_frequencia_hz", sa.BigInteger(), nullable=True))
    # O gabinete volta a guardar o resumo da sua versão mais recente.
    op.execute(
        "UPDATE gabinete g SET ram_fabricante = c.ram_fabricante, "
        "ram_capacidade_total_bytes = c.ram_capacidade_total_bytes, ram_frequencia_hz = c.ram_frequencia_hz "
        "FROM (SELECT DISTINCT ON (id_gabinete) id_gabinete, ram_fabricante, ram_capacidade_total_bytes, ram_frequencia_hz "
        "FROM configuracao_gabinete ORDER BY id_gabinete, numero DESC) c WHERE c.id_gabinete = g.id_gabinete"
    )
    op.drop_constraint("ck_config_ram_summary", "configuracao_gabinete", type_="check")
    op.drop_column("configuracao_gabinete", "ram_frequencia_hz")
    op.drop_column("configuracao_gabinete", "ram_capacidade_total_bytes")
    op.drop_column("configuracao_gabinete", "ram_fabricante")
