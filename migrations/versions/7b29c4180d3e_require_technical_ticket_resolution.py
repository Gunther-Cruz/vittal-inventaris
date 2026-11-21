"""Require attribution and solution only for new technical resolution events.

Revision ID: 7b29c4180d3e
Revises: 4a8b5857d5ab
"""
from alembic import op

revision = "7b29c4180d3e"
down_revision = "4a8b5857d5ab"
branch_labels = None
depends_on = None


def upgrade():
    # Existing public/administrative events keep nullable authors. The event
    # enum is VARCHAR(40), without a native PostgreSQL enum to ALTER TYPE.
    op.create_check_constraint(
        "ck_ticket_history_resolution", "historico_chamado",
        "tipo_evento <> 'RESOLVED' OR (id_usuario_criador IS NOT NULL "
        "AND length(trim(descricao)) > 0 AND status_novo IS NOT NULL AND status_novo = 'RESOLVIDO')",
    )


def downgrade():
    op.drop_constraint("ck_ticket_history_resolution", "historico_chamado", type_="check")
