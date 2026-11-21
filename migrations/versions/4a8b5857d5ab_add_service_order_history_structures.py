"""Add inactive attendance, evidence and classification history structures.

Revision ID: 4a8b5857d5ab
Revises: 1df9f621c607
Create Date: 2026-11-14
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '4a8b5857d5ab'
down_revision = '1df9f621c607'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('os_atendimento',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement="ignore_fk"),
        sa.Column('os_id', sa.Integer(), nullable=False),
        sa.Column('alvo_tipo', sa.Enum('LABORATORY', 'WORKSTATION', 'COMPUTER_CASE', 'MONITOR', name='ck_attendance_target_type', native_enum=False, create_constraint=True, length=40), nullable=False),
        sa.Column('id_gabinete', sa.Integer(), nullable=True),
        sa.Column('id_monitor', sa.Integer(), nullable=True),
        sa.Column('id_estacao', sa.Integer(), nullable=True),
        sa.Column('id_laboratorio', sa.Integer(), nullable=True),
        sa.Column('registrado_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('contexto', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('comportamento_exigido', sa.Enum('REGISTRO', 'OBSERVAVEL', 'FONTE', name='ck_attendance_behavior', native_enum=False, create_constraint=True, length=16), nullable=False),
        sa.Column('configuracao_referencia_id', sa.Integer(), nullable=True),
        sa.Column('coleta_origem_divergencia_id', sa.Integer(), nullable=True),
        sa.Column('acoes', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('resultado_codigo', sa.Enum('SERVICO_REGISTRADO', 'SEM_PROBLEMA', name='ck_attendance_result', native_enum=False, create_constraint=True, length=24), nullable=True),
        sa.Column('resultado_relato', sa.Text(), nullable=True),
        sa.Column('responsavel_id', sa.Integer(), nullable=True),
        sa.Column('atendido_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('intervencao_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('concluido_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('coleta_conclusao_id', sa.Integer(), nullable=True),
        sa.Column('decisao_conclusao_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fonte_modelo_proposto', sa.Text(), nullable=True),
        sa.Column('fonte_watts_propostos', sa.Integer(), nullable=True),
        sa.Column('fonte_bivolt_proposto', sa.Boolean(), nullable=True),
        sa.Column('fonte_antes', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('fonte_depois', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("acoes IS NULL OR (jsonb_typeof(acoes) = 'array')", name='ck_attendance_acoes_shape'),
        sa.CheckConstraint("comportamento_exigido = 'REGISTRO' OR id_gabinete IS NOT NULL", name='ck_attendance_behavior_case'),
        sa.CheckConstraint("concluido_em IS NULL OR CASE comportamento_exigido WHEN 'OBSERVAVEL' THEN intervencao_em IS NOT NULL AND (coleta_conclusao_id IS NOT NULL OR decisao_conclusao_em IS NOT NULL) WHEN 'FONTE' THEN fonte_modelo_proposto IS NOT NULL AND length(trim(fonte_modelo_proposto)) > 0 AND fonte_watts_propostos IS NOT NULL AND fonte_antes IS NOT NULL AND fonte_depois IS NOT NULL AND coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL WHEN 'REGISTRO' THEN coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL ELSE FALSE END", name='ck_attendance_completed_behavior'),
        sa.CheckConstraint('concluido_em IS NULL OR (resultado_codigo IS NOT NULL AND resultado_relato IS NOT NULL AND length(trim(resultado_relato)) > 0 AND responsavel_id IS NOT NULL AND atendido_em IS NOT NULL)', name='ck_attendance_completed_fields'),
        sa.CheckConstraint('(coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL) OR (coleta_conclusao_id IS NOT NULL AND decisao_conclusao_em IS NOT NULL)', name='ck_attendance_completion_pair'),
        sa.CheckConstraint("contexto IS NULL OR (jsonb_typeof(contexto) = 'object')", name='ck_attendance_contexto_shape'),
        sa.CheckConstraint("(alvo_tipo = 'COMPUTER_CASE' AND id_gabinete IS NOT NULL AND id_monitor IS NULL AND id_estacao IS NULL AND id_laboratorio IS NULL) OR (alvo_tipo = 'MONITOR' AND id_monitor IS NOT NULL AND id_gabinete IS NULL AND id_estacao IS NULL AND id_laboratorio IS NULL) OR (alvo_tipo = 'WORKSTATION' AND id_estacao IS NOT NULL AND id_gabinete IS NULL AND id_monitor IS NULL AND id_laboratorio IS NULL) OR (alvo_tipo = 'LABORATORY' AND id_laboratorio IS NOT NULL AND id_gabinete IS NULL AND id_monitor IS NULL AND id_estacao IS NULL)", name='ck_attendance_exact_target'),
        sa.CheckConstraint("fonte_antes IS NULL OR (jsonb_typeof(fonte_antes) = 'object')", name='ck_attendance_fonte_antes_shape'),
        sa.CheckConstraint("fonte_depois IS NULL OR (jsonb_typeof(fonte_depois) = 'object')", name='ck_attendance_fonte_depois_shape'),
        sa.CheckConstraint("comportamento_exigido <> 'OBSERVAVEL' OR configuracao_referencia_id IS NOT NULL", name='ck_attendance_observable_base'),
        sa.CheckConstraint('concluido_em IS NOT NULL OR (coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL AND fonte_antes IS NULL AND fonte_depois IS NULL)', name='ck_attendance_open_fields'),
        sa.CheckConstraint("comportamento_exigido = 'FONTE' OR (fonte_modelo_proposto IS NULL AND fonte_watts_propostos IS NULL AND fonte_bivolt_proposto IS NULL AND fonte_antes IS NULL AND fonte_depois IS NULL)", name='ck_attendance_power_supply_scope'),
        sa.CheckConstraint('fonte_watts_propostos IS NULL OR fonte_watts_propostos > 0', name='ck_attendance_power_supply_watts'),
        sa.CheckConstraint('(configuracao_referencia_id IS NULL AND coleta_origem_divergencia_id IS NULL) OR id_gabinete IS NOT NULL', name='ck_attendance_reference_case'),
        sa.UniqueConstraint('id', 'id_gabinete', name='uq_attendance_id_case'),
        sa.UniqueConstraint('id', 'os_id', 'id_gabinete', name='uq_attendance_id_order_case'),
    )
    op.create_index('ix_attendance_case', 'os_atendimento', ['id_gabinete'], unique=False)
    op.create_index('ix_attendance_laboratory', 'os_atendimento', ['id_laboratorio'], unique=False)
    op.create_index('ix_attendance_monitor', 'os_atendimento', ['id_monitor'], unique=False)
    op.create_index('ix_attendance_order', 'os_atendimento', ['os_id'], unique=False)
    op.create_index('ix_attendance_workstation', 'os_atendimento', ['id_estacao'], unique=False)
    op.create_table('os_evidencia',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('atendimento_id', sa.Integer(), nullable=False),
        sa.Column('id_gabinete', sa.Integer(), nullable=False),
        sa.Column('coleta_id', sa.Integer(), nullable=False),
        sa.Column('configuracao_comparada_id', sa.Integer(), nullable=False),
        sa.Column('componentes_relacionados', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('componentes_detectados', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('versao_comparacao', sa.Integer(), nullable=False),
        sa.Column('vinculada_em', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('versao_comparacao > 0', name='ck_evidence_comparison_version'),
        sa.CheckConstraint("componentes_detectados IS NULL OR (jsonb_typeof(componentes_detectados) = 'array')", name='ck_evidence_componentes_detectados_shape'),
        sa.CheckConstraint("componentes_relacionados IS NULL OR (CASE WHEN jsonb_typeof(componentes_relacionados) = 'array' THEN jsonb_array_length(componentes_relacionados) > 0 ELSE FALSE END)", name='ck_evidence_componentes_relacionados_shape'),
        sa.UniqueConstraint('atendimento_id', 'coleta_id', name='uq_evidence_attendance_collection'),
    )
    op.create_index('ix_evidence_attendance', 'os_evidencia', ['atendimento_id'], unique=False)
    op.create_index('ix_evidence_collection', 'os_evidencia', ['coleta_id'], unique=False)
    op.create_index('ix_evidence_configuration', 'os_evidencia', ['configuracao_comparada_id'], unique=False)
    op.create_table('os_classificacao_historico',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('os_id', sa.Integer(), nullable=False),
        sa.Column('tipo_anterior_id', sa.Integer(), nullable=True),
        sa.Column('tipo_novo_id', sa.Integer(), nullable=False),
        sa.Column('alterado_por_id', sa.Integer(), nullable=False),
        sa.Column('alterado_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('motivo', sa.Text(), nullable=False),
        sa.Column('regras_anteriores', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('regras_novas', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('contexto_ajuste', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("contexto_ajuste IS NULL OR (jsonb_typeof(contexto_ajuste) = 'object')", name='ck_classification_contexto_ajuste_shape'),
        sa.CheckConstraint('(tipo_anterior_id IS NULL AND regras_anteriores IS NULL) OR (tipo_anterior_id IS NOT NULL AND regras_anteriores IS NOT NULL)', name='ck_classification_previous_pair'),
        sa.CheckConstraint('length(trim(motivo)) > 0', name='ck_classification_reason'),
        sa.CheckConstraint("regras_anteriores IS NULL OR (jsonb_typeof(regras_anteriores) = 'object')", name='ck_classification_regras_anteriores_shape'),
        sa.CheckConstraint("regras_novas IS NULL OR (jsonb_typeof(regras_novas) = 'object')", name='ck_classification_regras_novas_shape'),
    )
    op.create_index('ix_classification_order_chronology', 'os_classificacao_historico', ['os_id', 'alterado_em', 'id'], unique=False)
    # Resolve the cycle only after every referenced PK/UNIQUE exists.
    op.create_foreign_key('fk_attendance_case', 'os_atendimento', 'gabinete', ['id_gabinete'], ['id_gabinete'])
    op.create_foreign_key('fk_attendance_completion_decision', 'os_atendimento', 'coleta', ['coleta_conclusao_id', 'id_gabinete', 'decisao_conclusao_em'], ['id', 'id_gabinete', 'revisao_decidida_em'])
    op.create_foreign_key('fk_attendance_completion_evidence', 'os_atendimento', 'os_evidencia', ['id', 'coleta_conclusao_id'], ['atendimento_id', 'coleta_id'])
    op.create_foreign_key('fk_attendance_laboratory', 'os_atendimento', 'laboratorio', ['id_laboratorio'], ['id_laboratorio'])
    op.create_foreign_key('fk_attendance_monitor', 'os_atendimento', 'monitor', ['id_monitor'], ['id_monitor'])
    op.create_foreign_key('fk_attendance_order', 'os_atendimento', 'ordem_servico', ['os_id'], ['id_ordem_servico'])
    op.create_foreign_key('fk_attendance_origin_case', 'os_atendimento', 'coleta', ['coleta_origem_divergencia_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_attendance_reference_case', 'os_atendimento', 'configuracao_gabinete', ['configuracao_referencia_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_attendance_responsible', 'os_atendimento', 'usuario', ['responsavel_id'], ['id'])
    op.create_foreign_key('fk_attendance_workstation', 'os_atendimento', 'estacao_trabalho', ['id_estacao'], ['id_estacao'])
    op.create_foreign_key('fk_evidence_attendance_case', 'os_evidencia', 'os_atendimento', ['atendimento_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_evidence_case', 'os_evidencia', 'gabinete', ['id_gabinete'], ['id_gabinete'])
    op.create_foreign_key('fk_evidence_collection_case', 'os_evidencia', 'coleta', ['coleta_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_evidence_configuration_case', 'os_evidencia', 'configuracao_gabinete', ['configuracao_comparada_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_classification_actor', 'os_classificacao_historico', 'usuario', ['alterado_por_id'], ['id'])
    op.create_foreign_key('fk_classification_new_type', 'os_classificacao_historico', 'tipo_problema', ['tipo_novo_id'], ['id_tipo_problema'])
    op.create_foreign_key('fk_classification_order', 'os_classificacao_historico', 'ordem_servico', ['os_id'], ['id_ordem_servico'])
    op.create_foreign_key('fk_classification_previous_type', 'os_classificacao_historico', 'tipo_problema', ['tipo_anterior_id'], ['id_tipo_problema'])


def downgrade():
    # This discards the three tables' data. Remove cyclic FKs first; do not
    # touch any pre-existing allocation/index/permission constraint.
    op.drop_constraint('fk_classification_previous_type', 'os_classificacao_historico', type_='foreignkey')
    op.drop_constraint('fk_classification_order', 'os_classificacao_historico', type_='foreignkey')
    op.drop_constraint('fk_classification_new_type', 'os_classificacao_historico', type_='foreignkey')
    op.drop_constraint('fk_classification_actor', 'os_classificacao_historico', type_='foreignkey')
    op.drop_constraint('fk_evidence_configuration_case', 'os_evidencia', type_='foreignkey')
    op.drop_constraint('fk_evidence_collection_case', 'os_evidencia', type_='foreignkey')
    op.drop_constraint('fk_evidence_case', 'os_evidencia', type_='foreignkey')
    op.drop_constraint('fk_evidence_attendance_case', 'os_evidencia', type_='foreignkey')
    op.drop_constraint('fk_attendance_workstation', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_responsible', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_reference_case', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_origin_case', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_order', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_monitor', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_laboratory', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_completion_evidence', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_completion_decision', 'os_atendimento', type_='foreignkey')
    op.drop_constraint('fk_attendance_case', 'os_atendimento', type_='foreignkey')
    op.drop_index('ix_classification_order_chronology', table_name='os_classificacao_historico')
    op.drop_index('ix_evidence_configuration', table_name='os_evidencia')
    op.drop_index('ix_evidence_collection', table_name='os_evidencia')
    op.drop_index('ix_evidence_attendance', table_name='os_evidencia')
    op.drop_index('ix_attendance_workstation', table_name='os_atendimento')
    op.drop_index('ix_attendance_order', table_name='os_atendimento')
    op.drop_index('ix_attendance_monitor', table_name='os_atendimento')
    op.drop_index('ix_attendance_laboratory', table_name='os_atendimento')
    op.drop_index('ix_attendance_case', table_name='os_atendimento')
    op.drop_table('os_classificacao_historico')
    op.drop_table('os_evidencia')
    op.drop_table('os_atendimento')
