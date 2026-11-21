"""Add the four collection/configuration structures without activating new writers.

Revision ID: 1df9f621c607
Revises: 5534c6651748
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '1df9f621c607'
down_revision = '5534c6651748'
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint('uq_gabinete_id_tag', 'gabinete', ['id_gabinete', 'num_patrimonio'])
    op.create_table('coleta',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('id_coleta', sa.Text(), nullable=False),
        sa.Column('conteudo_hash', sa.String(64), nullable=False),
        sa.Column('patrimonio', sa.String(80), nullable=True),
        sa.Column('versao_formato', sa.Integer(), nullable=True),
        sa.Column('coletado_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('recebido_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('origem', sa.Enum('LIVE_USB', 'AGENTE', name='ck_coleta_origem', native_enum=False, create_constraint=True, length=16), nullable=True),
        sa.Column('perfil', sa.Enum('PASSIVO', 'COM_CARGA', name='ck_coleta_perfil', native_enum=False, create_constraint=True, length=16), nullable=True),
        sa.Column('valida', sa.Boolean(), nullable=False),
        sa.Column('processamento', sa.Enum('RECEBIDA', 'BASE_CADASTRO', 'AGUARDANDO_CADASTRO', 'NAO_APLICADA_RECUSA', 'HISTORICA', 'PROCESSADA', name='ck_coleta_processamento', native_enum=False, create_constraint=True, length=24), nullable=False),
        sa.Column('processada_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('relatorio', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('erros_validacao', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('id_gabinete', sa.Integer(), nullable=True),
        sa.Column('solicitacao_id', sa.Integer(), nullable=True),
        sa.Column('versao_comparacao', sa.Integer(), nullable=True),
        sa.Column('assinatura_controlada', sa.String(64), nullable=True),
        sa.Column('cpu_nucleos', sa.Integer(), nullable=True),
        sa.Column('cpu_threads', sa.Integer(), nullable=True),
        sa.Column('cpu_arquitetura', sa.Text(), nullable=True),
        sa.Column('placa_slots_totais', sa.Integer(), nullable=True),
        sa.Column('kernel_versao', sa.Text(), nullable=True),
        sa.Column('boot_modo', sa.Text(), nullable=True),
        sa.Column('secure_boot_estado', sa.Enum('ATIVADO', 'DESATIVADO', name='ck_coleta_secure_boot', native_enum=False, create_constraint=True, length=16), nullable=True),
        sa.Column('aplicacao_automatica', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('revisao_estado', sa.Enum('PENDENTE', 'APROVADA', 'RECUSADA', 'ULTRAPASSADA', name='ck_coleta_revisao_estado', native_enum=False, create_constraint=True, length=16), nullable=True),
        sa.Column('revisao_criada_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('configuracao_referencia_id', sa.Integer(), nullable=True),
        sa.Column('proposta_controlada', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('componentes_diferentes', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('coleta_relevante_conferida_id', sa.Integer(), nullable=True),
        sa.Column('revisao_conferida_por_id', sa.Integer(), nullable=True),
        sa.Column('revisao_conferida_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revisao_decidida_por_id', sa.Integer(), nullable=True),
        sa.Column('revisao_decidida_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revisao_motivo', sa.Text(), nullable=True),
        sa.Column('configuracao_resultante_id', sa.Integer(), nullable=True),
        sa.Column('revisao_ultrapassada_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ajustes_observados_na_decisao', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('associacao_estado', sa.Enum('NAO_NECESSARIA', 'VINCULADA', 'DEFINICAO_TECNICA', name='ck_coleta_associacao_estado', native_enum=False, create_constraint=True, length=24), nullable=True),
        sa.Column('associacao_contexto', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('associacao_definida_por_id', sa.Integer(), nullable=True),
        sa.Column('associacao_definida_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('associacao_motivo', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("ajustes_observados_na_decisao IS NULL OR COALESCE(jsonb_typeof(ajustes_observados_na_decisao) = 'object' AND ajustes_observados_na_decisao->'versao' = '1'::jsonb AND jsonb_typeof(ajustes_observados_na_decisao->'eventos') = 'array', FALSE)", name='ck_coleta_ajustes_observados_na_decisao_events'),
        sa.CheckConstraint("aplicacao_automatica IS NULL OR COALESCE(jsonb_typeof(aplicacao_automatica) = 'object' AND aplicacao_automatica->'versao' = '1'::jsonb AND jsonb_typeof(aplicacao_automatica->'eventos') = 'array', FALSE)", name='ck_coleta_aplicacao_automatica_events'),
        sa.CheckConstraint("associacao_contexto IS NULL OR jsonb_typeof(associacao_contexto) = 'object'", name='ck_coleta_associacao_contexto_object'),
        sa.CheckConstraint("(associacao_estado IS NULL AND associacao_contexto IS NULL AND associacao_definida_por_id IS NULL AND associacao_definida_em IS NULL AND associacao_motivo IS NULL) OR (associacao_estado IS NOT NULL AND associacao_contexto IS NOT NULL AND ((associacao_definida_por_id IS NULL AND associacao_definida_em IS NULL AND associacao_motivo IS NULL) OR (associacao_estado = 'VINCULADA' AND associacao_definida_por_id IS NOT NULL AND associacao_definida_em IS NOT NULL AND associacao_motivo IS NOT NULL AND length(trim(associacao_motivo)) > 0)))", name='ck_coleta_association_fields'),
        sa.CheckConstraint("componentes_diferentes IS NULL OR (jsonb_typeof(componentes_diferentes) = 'array')", name='ck_coleta_componentes_diferentes_array'),
        sa.CheckConstraint('(coleta_relevante_conferida_id IS NULL AND revisao_conferida_por_id IS NULL AND revisao_conferida_em IS NULL) OR (coleta_relevante_conferida_id IS NOT NULL AND revisao_conferida_por_id IS NOT NULL AND revisao_conferida_em IS NOT NULL)', name='ck_coleta_conference_trio'),
        sa.CheckConstraint("erros_validacao IS NULL OR (jsonb_typeof(erros_validacao) = 'array')", name='ck_coleta_erros_validacao_array'),
        sa.CheckConstraint('length(trim(id_coleta)) > 0', name='ck_coleta_external_id_nonempty'),
        sa.CheckConstraint('length(trim(conteudo_hash)) > 0', name='ck_coleta_hash_nonempty'),
        sa.CheckConstraint("valida OR CASE WHEN jsonb_typeof(erros_validacao) = 'array' THEN jsonb_array_length(erros_validacao) > 0 ELSE FALSE END", name='ck_coleta_invalid_errors_nonempty'),
        sa.CheckConstraint("valida OR (processamento = 'RECEBIDA' AND processada_em IS NULL AND id_gabinete IS NULL AND solicitacao_id IS NULL AND aplicacao_automatica IS NULL AND revisao_estado IS NULL AND associacao_estado IS NULL AND revisao_criada_em IS NULL AND configuracao_referencia_id IS NULL AND proposta_controlada IS NULL AND componentes_diferentes IS NULL AND coleta_relevante_conferida_id IS NULL AND revisao_conferida_por_id IS NULL AND revisao_conferida_em IS NULL AND revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL AND associacao_contexto IS NULL AND associacao_definida_por_id IS NULL AND associacao_definida_em IS NULL AND associacao_motivo IS NULL AND erros_validacao IS NOT NULL)", name='ck_coleta_invalid_state'),
        sa.CheckConstraint('(versao_formato IS NULL OR versao_formato > 0) AND (versao_comparacao IS NULL OR versao_comparacao > 0) AND (cpu_nucleos IS NULL OR cpu_nucleos > 0) AND (cpu_threads IS NULL OR cpu_threads > 0) AND (placa_slots_totais IS NULL OR placa_slots_totais > 0)', name='ck_coleta_positive_projections'),
        sa.CheckConstraint("CASE WHEN processamento IN ('RECEBIDA','BASE_CADASTRO','AGUARDANDO_CADASTRO','NAO_APLICADA_RECUSA') THEN processada_em IS NULL AND aplicacao_automatica IS NULL AND (processamento = 'RECEBIDA' OR solicitacao_id IS NOT NULL) WHEN processamento = 'PROCESSADA' THEN processada_em IS NOT NULL AND aplicacao_automatica IS NOT NULL AND id_gabinete IS NOT NULL WHEN processamento = 'HISTORICA' THEN processada_em IS NOT NULL AND aplicacao_automatica IS NOT NULL AND COALESCE(aplicacao_automatica->'eventos' = '[]'::jsonb, FALSE) ELSE FALSE END", name='ck_coleta_processing_fields'),
        sa.CheckConstraint("proposta_controlada IS NULL OR jsonb_typeof(proposta_controlada) = 'object'", name='ck_coleta_proposta_controlada_object'),
        sa.CheckConstraint("relatorio IS NULL OR jsonb_typeof(relatorio) = 'object'", name='ck_coleta_relatorio_object'),
        sa.CheckConstraint('revisao_estado IS NULL OR (id_gabinete IS NOT NULL AND revisao_criada_em IS NOT NULL AND configuracao_referencia_id IS NOT NULL AND proposta_controlada IS NOT NULL AND componentes_diferentes IS NOT NULL)', name='ck_coleta_review_base'),
        sa.CheckConstraint("CASE revisao_estado WHEN 'PENDENTE' THEN revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL WHEN 'APROVADA' THEN revisao_decidida_por_id IS NOT NULL AND revisao_decidida_em IS NOT NULL AND configuracao_resultante_id IS NOT NULL AND ajustes_observados_na_decisao IS NOT NULL AND coleta_relevante_conferida_id IS NOT NULL AND revisao_conferida_por_id IS NOT NULL AND revisao_conferida_em IS NOT NULL AND revisao_ultrapassada_em IS NULL WHEN 'RECUSADA' THEN revisao_decidida_por_id IS NOT NULL AND revisao_decidida_em IS NOT NULL AND revisao_motivo IS NOT NULL AND length(trim(revisao_motivo)) > 0 AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL WHEN 'ULTRAPASSADA' THEN revisao_ultrapassada_em IS NOT NULL AND revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND ajustes_observados_na_decisao IS NULL ELSE revisao_estado IS NULL AND revisao_criada_em IS NULL AND configuracao_referencia_id IS NULL AND proposta_controlada IS NULL AND componentes_diferentes IS NULL AND coleta_relevante_conferida_id IS NULL AND revisao_conferida_por_id IS NULL AND revisao_conferida_em IS NULL AND revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL END", name='ck_coleta_review_fields'),
        sa.CheckConstraint('patrimonio IS NULL OR length(trim(patrimonio)) > 0', name='ck_coleta_tag_nonempty'),
        sa.CheckConstraint('NOT valida OR (patrimonio IS NOT NULL AND versao_formato IS NOT NULL AND coletado_em IS NOT NULL AND origem IS NOT NULL AND perfil IS NOT NULL AND relatorio IS NOT NULL AND versao_comparacao IS NOT NULL AND assinatura_controlada IS NOT NULL AND length(trim(assinatura_controlada)) > 0)', name='ck_coleta_valid_envelope'),
        sa.UniqueConstraint('id_coleta', name='uq_coleta_external_id'),
        sa.UniqueConstraint('id', 'id_gabinete', name='uq_coleta_id_case'),
        sa.UniqueConstraint('id', 'id_gabinete', 'revisao_decidida_em', name='uq_coleta_id_case_decision'),
        sa.UniqueConstraint('id', 'patrimonio', name='uq_coleta_id_tag'),
    )
    op.create_table('tentativa_coleta',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('recebida_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('resultado', sa.Enum('RECEBIDA', 'REENVIO', 'CONFLITO', 'INVALIDA', 'FALHA_PROCESSAMENTO', name='ck_tentativa_resultado', native_enum=False, create_constraint=True, length=24), nullable=False),
        sa.Column('coleta_id', sa.Integer(), nullable=True),
        sa.Column('id_coleta_informado', sa.Text(), nullable=True),
        sa.Column('hash_recebido', sa.String(64), nullable=True),
        sa.Column('erros', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("resultado NOT IN ('CONFLITO','INVALIDA','FALHA_PROCESSAMENTO') OR CASE WHEN jsonb_typeof(erros) = 'array' THEN jsonb_array_length(erros) > 0 ELSE FALSE END", name='ck_tentativa_error_nonempty'),
        sa.CheckConstraint("resultado NOT IN ('CONFLITO','INVALIDA','FALHA_PROCESSAMENTO') OR erros IS NOT NULL", name='ck_tentativa_error_required'),
        sa.CheckConstraint("erros IS NULL OR (jsonb_typeof(erros) = 'array')", name='ck_tentativa_errors_array'),
        sa.CheckConstraint("resultado NOT IN ('REENVIO','CONFLITO') OR coleta_id IS NOT NULL", name='ck_tentativa_identified_replay'),
    )
    op.create_index('ix_tentativa_collection_received', 'tentativa_coleta', ['coleta_id', 'recebida_em'], unique=False)
    op.create_index('ix_tentativa_result_received', 'tentativa_coleta', ['resultado', 'recebida_em'], unique=False)
    op.create_table('solicitacao_cadastro',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('patrimonio', sa.String(80), nullable=False),
        sa.Column('coleta_base_id', sa.Integer(), nullable=False),
        sa.Column('estado', sa.Enum('PENDENTE', 'APROVADA', 'RECUSADA', name='ck_solicitacao_estado', native_enum=False, create_constraint=True, length=16), nullable=False),
        sa.Column('criada_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('decidido_por_id', sa.Integer(), nullable=True),
        sa.Column('decidido_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('motivo_decisao', sa.Text(), nullable=True),
        sa.Column('gabinete_criado_id', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("CASE estado WHEN 'PENDENTE' THEN decidido_por_id IS NULL AND decidido_em IS NULL AND motivo_decisao IS NULL AND gabinete_criado_id IS NULL WHEN 'APROVADA' THEN decidido_por_id IS NOT NULL AND decidido_em IS NOT NULL AND gabinete_criado_id IS NOT NULL WHEN 'RECUSADA' THEN decidido_por_id IS NOT NULL AND decidido_em IS NOT NULL AND motivo_decisao IS NOT NULL AND length(trim(motivo_decisao)) > 0 AND gabinete_criado_id IS NULL ELSE FALSE END", name='ck_solicitacao_decision_fields'),
        sa.CheckConstraint('length(trim(patrimonio)) > 0', name='ck_solicitacao_tag_nonempty'),
        sa.UniqueConstraint('coleta_base_id', name='uq_solicitacao_base'),
        sa.UniqueConstraint('id', 'patrimonio', name='uq_solicitacao_id_tag'),
    )
    op.create_index('uq_solicitacao_pending_tag', 'solicitacao_cadastro', ['patrimonio'], unique=True, postgresql_where=sa.text("estado = 'PENDENTE'"))
    op.create_table('configuracao_gabinete',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('id_gabinete', sa.Integer(), nullable=False),
        sa.Column('numero', sa.Integer(), nullable=False),
        sa.Column('coleta_origem_id', sa.Integer(), nullable=False),
        sa.Column('confirmada_por_id', sa.Integer(), nullable=False),
        sa.Column('confirmada_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('cpu_fabricante', sa.Text(), nullable=False),
        sa.Column('cpu_modelo', sa.Text(), nullable=False),
        sa.Column('placa_fabricante', sa.Text(), nullable=False),
        sa.Column('placa_modelo', sa.Text(), nullable=False),
        sa.Column('bios_fabricante', sa.Text(), nullable=False),
        sa.Column('bios_versao', sa.Text(), nullable=False),
        sa.Column('bios_data', sa.Date(), nullable=False),
        sa.Column('so_identificador', sa.Text(), nullable=False),
        sa.Column('so_versao', sa.Text(), nullable=False),
        sa.Column('ram', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('discos', postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column('cpu_coleta_base_id', sa.Integer(), nullable=False),
        sa.Column('placa_coleta_base_id', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('length(trim(cpu_fabricante)) > 0 AND length(trim(cpu_modelo)) > 0 AND length(trim(placa_fabricante)) > 0 AND length(trim(placa_modelo)) > 0 AND length(trim(bios_fabricante)) > 0 AND length(trim(bios_versao)) > 0 AND length(trim(so_identificador)) > 0 AND length(trim(so_versao)) > 0', name='ck_config_comparators_nonempty'),
        sa.CheckConstraint("ram IS NULL OR (CASE WHEN jsonb_typeof(ram) = 'array' THEN jsonb_array_length(ram) > 0 ELSE FALSE END)", name='ck_config_memory_array'),
        sa.CheckConstraint('numero > 0', name='ck_config_positive_number'),
        sa.CheckConstraint("discos IS NULL OR (CASE WHEN jsonb_typeof(discos) = 'array' THEN jsonb_array_length(discos) > 0 ELSE FALSE END)", name='ck_config_storage_array'),
        sa.UniqueConstraint('id_gabinete', 'numero', name='uq_config_case_number'),
        sa.UniqueConstraint('id', 'id_gabinete', name='uq_config_id_case'),
        sa.UniqueConstraint('coleta_origem_id', name='uq_config_source'),
    )
    op.create_index('ix_config_case_latest', 'configuracao_gabinete', ['id_gabinete', sa.text('numero DESC')], unique=False)
    # Resolve the cycle only after every referenced PK/UNIQUE exists.
    op.create_foreign_key('fk_coleta_associacao_definida_por_id', 'coleta', 'usuario', ['associacao_definida_por_id'], ['id'])
    op.create_foreign_key('fk_coleta_case_tag', 'coleta', 'gabinete', ['id_gabinete', 'patrimonio'], ['id_gabinete', 'num_patrimonio'])
    op.create_foreign_key('fk_coleta_conference_case', 'coleta', 'coleta', ['coleta_relevante_conferida_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_coleta_reference_case', 'coleta', 'configuracao_gabinete', ['configuracao_referencia_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_coleta_request_tag', 'coleta', 'solicitacao_cadastro', ['solicitacao_id', 'patrimonio'], ['id', 'patrimonio'])
    op.create_foreign_key('fk_coleta_result_case', 'coleta', 'configuracao_gabinete', ['configuracao_resultante_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_coleta_revisao_conferida_por_id', 'coleta', 'usuario', ['revisao_conferida_por_id'], ['id'])
    op.create_foreign_key('fk_coleta_revisao_decidida_por_id', 'coleta', 'usuario', ['revisao_decidida_por_id'], ['id'])
    op.create_foreign_key('fk_tentativa_collection', 'tentativa_coleta', 'coleta', ['coleta_id'], ['id'])
    op.create_foreign_key('fk_solicitacao_base_tag', 'solicitacao_cadastro', 'coleta', ['coleta_base_id', 'patrimonio'], ['id', 'patrimonio'])
    op.create_foreign_key('fk_solicitacao_created_case_tag', 'solicitacao_cadastro', 'gabinete', ['gabinete_criado_id', 'patrimonio'], ['id_gabinete', 'num_patrimonio'])
    op.create_foreign_key('fk_solicitacao_decided_by', 'solicitacao_cadastro', 'usuario', ['decidido_por_id'], ['id'])
    op.create_foreign_key('fk_config_board_anchor_case', 'configuracao_gabinete', 'coleta', ['placa_coleta_base_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_config_case', 'configuracao_gabinete', 'gabinete', ['id_gabinete'], ['id_gabinete'])
    op.create_foreign_key('fk_config_confirmed_by', 'configuracao_gabinete', 'usuario', ['confirmada_por_id'], ['id'])
    op.create_foreign_key('fk_config_cpu_anchor_case', 'configuracao_gabinete', 'coleta', ['cpu_coleta_base_id', 'id_gabinete'], ['id', 'id_gabinete'])
    op.create_foreign_key('fk_config_source_case', 'configuracao_gabinete', 'coleta', ['coleta_origem_id', 'id_gabinete'], ['id', 'id_gabinete'])


def downgrade():
    # This discards the four tables' data. Remove cyclic FKs first; do not
    # touch any pre-existing allocation/index/permission constraint.
    op.drop_constraint('fk_config_source_case', 'configuracao_gabinete', type_='foreignkey')
    op.drop_constraint('fk_config_cpu_anchor_case', 'configuracao_gabinete', type_='foreignkey')
    op.drop_constraint('fk_config_confirmed_by', 'configuracao_gabinete', type_='foreignkey')
    op.drop_constraint('fk_config_case', 'configuracao_gabinete', type_='foreignkey')
    op.drop_constraint('fk_config_board_anchor_case', 'configuracao_gabinete', type_='foreignkey')
    op.drop_constraint('fk_solicitacao_decided_by', 'solicitacao_cadastro', type_='foreignkey')
    op.drop_constraint('fk_solicitacao_created_case_tag', 'solicitacao_cadastro', type_='foreignkey')
    op.drop_constraint('fk_solicitacao_base_tag', 'solicitacao_cadastro', type_='foreignkey')
    op.drop_constraint('fk_tentativa_collection', 'tentativa_coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_revisao_decidida_por_id', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_revisao_conferida_por_id', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_result_case', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_request_tag', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_reference_case', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_conference_case', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_case_tag', 'coleta', type_='foreignkey')
    op.drop_constraint('fk_coleta_associacao_definida_por_id', 'coleta', type_='foreignkey')
    op.drop_index('ix_config_case_latest', table_name='configuracao_gabinete')
    op.drop_index('uq_solicitacao_pending_tag', table_name='solicitacao_cadastro')
    op.drop_index('ix_tentativa_result_received', table_name='tentativa_coleta')
    op.drop_index('ix_tentativa_collection_received', table_name='tentativa_coleta')
    op.drop_table('configuracao_gabinete')
    op.drop_table('solicitacao_cadastro')
    op.drop_table('tentativa_coleta')
    op.drop_table('coleta')
    op.drop_constraint('uq_gabinete_id_tag', 'gabinete', type_='unique')
