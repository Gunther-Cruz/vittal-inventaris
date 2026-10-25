"""create service order table

Revision ID: c1d2e3f4a5b6
Revises: b9d1e3f5a7c2
Create Date: 2026-06-26 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "c1d2e3f4a5b6"
down_revision = "b9d1e3f5a7c2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ordem_servico",
        sa.Column("id_ordem_servico", sa.Integer(), nullable=False),
        sa.Column("id_chamado", sa.Integer(), nullable=True),
        sa.Column("id_tecnico_responsavel", sa.Integer(), nullable=False),
        sa.Column("id_tipo_problema", sa.Integer(), nullable=False),
        sa.Column("alvo_tipo", sa.Enum("LABORATORY", "WORKSTATION", "COMPUTER_CASE", "MONITOR", name="alvo_tipo_os", native_enum=False, length=40), nullable=False),
        sa.Column("id_gabinete", sa.Integer(), nullable=True),
        sa.Column("id_monitor", sa.Integer(), nullable=True),
        sa.Column("id_laboratorio", sa.Integer(), nullable=True),
        sa.Column("id_estacao", sa.Integer(), nullable=True),
        sa.Column("status_os", sa.Enum("ABERTA", "EM_EXECUCAO", "AGUARDANDO_MANUTENCAO", "FINALIZADA", "CANCELADA", name="status_os", native_enum=False, length=40), nullable=False),
        sa.Column("tipo_manutencao", sa.Enum("CORRETIVA", "PREVENTIVA", "INSPECAO", name="tipo_manutencao", native_enum=False, length=40), nullable=False),
        sa.Column("data_abertura_os", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_fechamento_os", sa.DateTime(timezone=True), nullable=True),
        sa.Column("diagnostico", sa.Text(), nullable=True),
        sa.Column("servico_executado", sa.Text(), nullable=True),
        sa.Column("observacao", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["id_chamado"], ["chamado.id_chamado"]),
        sa.ForeignKeyConstraint(["id_estacao"], ["estacao_trabalho.id_estacao"]),
        sa.ForeignKeyConstraint(["id_gabinete"], ["gabinete.id_gabinete"]),
        sa.ForeignKeyConstraint(["id_laboratorio"], ["laboratorio.id_laboratorio"]),
        sa.ForeignKeyConstraint(["id_monitor"], ["monitor.id_monitor"]),
        sa.ForeignKeyConstraint(["id_tecnico_responsavel"], ["usuario.id"]),
        sa.ForeignKeyConstraint(["id_tipo_problema"], ["tipo_problema.id_tipo_problema"]),
        sa.PrimaryKeyConstraint("id_ordem_servico"),
    )
    op.create_index(op.f("ix_ordem_servico_alvo_tipo"), "ordem_servico", ["alvo_tipo"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_chamado"), "ordem_servico", ["id_chamado"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_estacao"), "ordem_servico", ["id_estacao"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_gabinete"), "ordem_servico", ["id_gabinete"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_laboratorio"), "ordem_servico", ["id_laboratorio"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_monitor"), "ordem_servico", ["id_monitor"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_tecnico_responsavel"), "ordem_servico", ["id_tecnico_responsavel"], unique=False)
    op.create_index(op.f("ix_ordem_servico_id_tipo_problema"), "ordem_servico", ["id_tipo_problema"], unique=False)
    op.create_index(op.f("ix_ordem_servico_status_os"), "ordem_servico", ["status_os"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_ordem_servico_status_os"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_tipo_problema"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_tecnico_responsavel"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_monitor"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_laboratorio"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_gabinete"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_estacao"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_id_chamado"), table_name="ordem_servico")
    op.drop_index(op.f("ix_ordem_servico_alvo_tipo"), table_name="ordem_servico")
    op.drop_table("ordem_servico")
