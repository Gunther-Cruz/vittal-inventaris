"""Service rules and historical OS classification; empty transition only.

Revision ID: 9c712ab830e4
Revises: 7b29c4180d3e
"""
from alembic import op, context
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '9c712ab830e4'
down_revision = '7b29c4180d3e'
branch_labels = None
depends_on = None

CHECKS = {'tipo_problema': {'ck_service_scope': "escopo IN ('LABORATORY','WORKSTATION','COMPUTER_CASE','MONITOR')", 'ck_service_actions_array': "jsonb_typeof(acoes_permitidas) = 'array'", 'ck_service_behavior_scope': "comportamento = 'REGISTRO' OR escopo = 'COMPUTER_CASE'", 'ck_service_behavior': "comportamento IN ('REGISTRO', 'OBSERVAVEL', 'FONTE')"}, 'ordem_servico': {'ck_order_lifecycle': "(status_os IN ('ABERTA','EM_EXECUCAO','AGUARDANDO_MANUTENCAO') AND data_fechamento_os IS NULL AND encerrado_por_id IS NULL AND motivo_cancelamento IS NULL) OR (status_os = 'FINALIZADA' AND data_fechamento_os IS NOT NULL AND encerrado_por_id IS NOT NULL AND id_tecnico_responsavel IS NOT NULL AND id_tipo_problema IS NOT NULL AND tipo_manutencao IS NOT NULL AND diagnostico IS NOT NULL AND length(trim(diagnostico)) > 0 AND servico_executado IS NOT NULL AND length(trim(servico_executado)) > 0 AND motivo_cancelamento IS NULL) OR (status_os = 'CANCELADA' AND data_fechamento_os IS NOT NULL AND encerrado_por_id IS NOT NULL AND motivo_cancelamento IS NOT NULL AND length(trim(motivo_cancelamento)) > 0)", 'ck_order_rules_object': "regras_classificacao IS NULL OR jsonb_typeof(regras_classificacao) = 'object'", 'ck_order_behavior_target': "comportamento_exigido = 'REGISTRO' OR alvo_tipo = 'COMPUTER_CASE'", 'ck_order_target_presence': "(alvo_tipo = 'COMPUTER_CASE' AND id_gabinete IS NOT NULL) OR (alvo_tipo = 'MONITOR' AND id_monitor IS NOT NULL) OR (alvo_tipo = 'WORKSTATION' AND id_estacao IS NOT NULL) OR (alvo_tipo = 'LABORATORY' AND id_laboratorio IS NOT NULL)", 'ck_order_behavior': "comportamento_exigido IN ('REGISTRO', 'OBSERVAVEL', 'FONTE')", 'ck_order_classification_pair': '(id_tipo_problema IS NULL AND regras_classificacao IS NULL) OR (id_tipo_problema IS NOT NULL AND regras_classificacao IS NOT NULL)', 'ck_order_origin': "origem IN ('MANUAL', 'COLETA')", 'ck_order_manual_fields': "origem <> 'MANUAL' OR (id_tecnico_responsavel IS NOT NULL AND id_tipo_problema IS NOT NULL AND tipo_manutencao IS NOT NULL)", 'ck_order_collection_fields': "origem <> 'COLETA' OR (comportamento_exigido = 'OBSERVAVEL' AND alvo_tipo = 'COMPUTER_CASE')", 'ck_order_target_domain': "alvo_tipo IN ('LABORATORY','WORKSTATION','COMPUTER_CASE','MONITOR')", 'ck_order_maintenance_domain': "tipo_manutencao IS NULL OR tipo_manutencao IN ('CORRETIVA','PREVENTIVA','INSPECAO')"}}

def _preflight(direction):
    # Both directions are intentionally limited to an empty transition. No
    # meaning, authorship, snapshot or replacement data is inferred/deleted.
    if context.is_offline_mode():
        raise RuntimeError('Service rules migration requires an online empty-data preflight.')
    bind = op.get_bind()
    counts = {table:bind.execute(sa.text('SELECT count(*) FROM ' + table)).scalar_one()
              for table in ('tipo_problema','ordem_servico','os_atendimento','os_evidencia','os_classificacao_historico')}
    if any(counts.values()):
        detail = ', '.join(table + '=' + str(count) for table,count in counts.items() if count)
        raise RuntimeError('Service rules ' + direction + ' requires empty service/OS tables and compatible dependencies: ' + detail)


def upgrade():
    _preflight('upgrade')  # Must precede every DDL statement.
    op.add_column('tipo_problema', sa.Column('comportamento', sa.String(16), nullable=False))
    op.add_column('tipo_problema', sa.Column('acoes_permitidas', postgresql.JSONB(none_as_null=True), nullable=False))
    op.add_column('ordem_servico', sa.Column('origem', sa.String(16), nullable=False))
    op.add_column('ordem_servico', sa.Column('comportamento_exigido', sa.String(16), nullable=False))
    op.add_column('ordem_servico', sa.Column('regras_classificacao', postgresql.JSONB(none_as_null=True), nullable=True))
    op.add_column('ordem_servico', sa.Column('encerrado_por_id', sa.Integer(), nullable=True))
    op.add_column('ordem_servico', sa.Column('motivo_cancelamento', sa.Text(), nullable=True))
    for name in ('id_tecnico_responsavel','id_tipo_problema','tipo_manutencao'):
        op.alter_column('ordem_servico', name, nullable=True)
    op.create_foreign_key('fk_order_closed_by','ordem_servico','usuario',['encerrado_por_id'],['id'])
    for table,checks in CHECKS.items():
        for name,expression in checks.items():
            op.create_check_constraint(name,table,expression)


def downgrade():
    _preflight('downgrade')  # Also rejects null-bearing automatic records, before DDL.
    for table,checks in CHECKS.items():
        for name in checks:
            op.drop_constraint(name,table,type_='check')
    op.drop_constraint('fk_order_closed_by','ordem_servico',type_='foreignkey')
    for name in ('id_tecnico_responsavel','id_tipo_problema','tipo_manutencao'):
        op.alter_column('ordem_servico', name, nullable=False)
    for name in ('origem','comportamento_exigido','regras_classificacao','encerrado_por_id','motivo_cancelamento'):
        op.drop_column('ordem_servico',name)
    op.drop_column('tipo_problema','comportamento')
    op.drop_column('tipo_problema','acoes_permitidas')
