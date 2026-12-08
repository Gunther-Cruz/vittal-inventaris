"""Approved persistence structure; future services own transitions and JSON elements."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.domain.enums import (CollectionAssociationStatus, CollectionOrigin, CollectionProcessingStatus, CollectionProfile, CollectionReviewStatus, SecureBootState)


# TABELA coleta: cada JSON recebido do coletor, com o resultado da validação, do processamento e da revisão.
class Collection(db.Model):
    __tablename__ = 'coleta'

    id = db.Column('id', db.Integer, nullable=False, primary_key=True)
    external_collection_id = db.Column('id_coleta', db.Text, nullable=False)
    content_hash = db.Column('conteudo_hash', db.String(64), nullable=False)
    asset_tag = db.Column('patrimonio', db.String(80), nullable=True)
    format_version = db.Column('versao_formato', db.Integer, nullable=True)
    collected_at = db.Column('coletado_em', db.DateTime(timezone=True), nullable=True)
    received_at = db.Column('recebido_em', db.DateTime(timezone=True), nullable=False)
    origin = db.Column('origem', db.Enum(CollectionOrigin, native_enum=False, create_constraint=True, validate_strings=True, length=16, name='ck_coleta_origem', values_callable=lambda kind: [item.value for item in kind]), nullable=True)
    profile = db.Column('perfil', db.Enum(CollectionProfile, native_enum=False, create_constraint=True, validate_strings=True, length=16, name='ck_coleta_perfil', values_callable=lambda kind: [item.value for item in kind]), nullable=True)
    is_valid = db.Column('valida', db.Boolean, nullable=False)
    processing_status = db.Column('processamento', db.Enum(CollectionProcessingStatus, native_enum=False, create_constraint=True, validate_strings=True, length=24, name='ck_coleta_processamento', values_callable=lambda kind: [item.value for item in kind]), nullable=False)
    processed_at = db.Column('processada_em', db.DateTime(timezone=True), nullable=True)
    report = db.Column('relatorio', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    validation_errors = db.Column('erros_validacao', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    computer_case_id = db.Column('id_gabinete', db.Integer, nullable=True)
    registration_request_id = db.Column('solicitacao_id', db.Integer, nullable=True)
    comparison_version = db.Column('versao_comparacao', db.Integer, nullable=True)
    controlled_signature = db.Column('assinatura_controlada', db.String(64), nullable=True)
    cpu_cores = db.Column('cpu_nucleos', db.Integer, nullable=True)
    cpu_threads = db.Column('cpu_threads', db.Integer, nullable=True)
    cpu_architecture = db.Column('cpu_arquitetura', db.Text, nullable=True)
    motherboard_total_memory_slots = db.Column('placa_slots_totais', db.Integer, nullable=True)
    kernel_version = db.Column('kernel_versao', db.Text, nullable=True)
    boot_mode = db.Column('boot_modo', db.Text, nullable=True)
    secure_boot_state = db.Column('secure_boot_estado', db.Enum(SecureBootState, native_enum=False, create_constraint=True, validate_strings=True, length=16, name='ck_coleta_secure_boot', values_callable=lambda kind: [item.value for item in kind]), nullable=True)
    automatic_application = db.Column('aplicacao_automatica', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    review_status = db.Column('revisao_estado', db.Enum(CollectionReviewStatus, native_enum=False, create_constraint=True, validate_strings=True, length=16, name='ck_coleta_revisao_estado', values_callable=lambda kind: [item.value for item in kind]), nullable=True)
    review_created_at = db.Column('revisao_criada_em', db.DateTime(timezone=True), nullable=True)
    reference_configuration_id = db.Column('configuracao_referencia_id', db.Integer, nullable=True)
    controlled_proposal = db.Column('proposta_controlada', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    different_components = db.Column('componentes_diferentes', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    reviewed_relevant_collection_id = db.Column('coleta_relevante_conferida_id', db.Integer, nullable=True)
    review_checked_by_id = db.Column('revisao_conferida_por_id', db.Integer, nullable=True)
    review_checked_at = db.Column('revisao_conferida_em', db.DateTime(timezone=True), nullable=True)
    review_decided_by_id = db.Column('revisao_decidida_por_id', db.Integer, nullable=True)
    review_decided_at = db.Column('revisao_decidida_em', db.DateTime(timezone=True), nullable=True)
    review_reason = db.Column('revisao_motivo', db.Text, nullable=True)
    resulting_configuration_id = db.Column('configuracao_resultante_id', db.Integer, nullable=True)
    review_superseded_at = db.Column('revisao_ultrapassada_em', db.DateTime(timezone=True), nullable=True)
    observation_adjustments_on_decision = db.Column('ajustes_observados_na_decisao', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    association_status = db.Column('associacao_estado', db.Enum(CollectionAssociationStatus, native_enum=False, create_constraint=True, validate_strings=True, length=24, name='ck_coleta_associacao_estado', values_callable=lambda kind: [item.value for item in kind]), nullable=True)
    association_context = db.Column('associacao_contexto', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    association_decided_by_id = db.Column('associacao_definida_por_id', db.Integer, nullable=True)
    association_decided_at = db.Column('associacao_definida_em', db.DateTime(timezone=True), nullable=True)
    association_reason = db.Column('associacao_motivo', db.Text, nullable=True)

    # PostgreSQL owns shape/row invariants. JSON element semantics, actor
    # permissions and approval across rows remain future service checks.
    __table_args__ = (
        # O id da coleta (gerado pelo coletor) não se repete: é o que detecta reenvio e conflito.
        db.UniqueConstraint('id_coleta', name='uq_coleta_external_id'),
        db.UniqueConstraint('id', 'id_gabinete', name='uq_coleta_id_case'),
        db.UniqueConstraint('id', 'patrimonio', name='uq_coleta_id_tag'),
        db.UniqueConstraint('id', 'id_gabinete', 'revisao_decidida_em', name='uq_coleta_id_case_decision'),
        # Id da coleta e hash do conteúdo não podem estar vazios.
        db.CheckConstraint('length(trim(id_coleta)) > 0', name='ck_coleta_external_id_nonempty'),
        db.CheckConstraint('length(trim(conteudo_hash)) > 0', name='ck_coleta_hash_nonempty'),
        db.CheckConstraint('patrimonio IS NULL OR length(trim(patrimonio)) > 0', name='ck_coleta_tag_nonempty'),
        db.CheckConstraint('(versao_formato IS NULL OR versao_formato > 0) AND (versao_comparacao IS NULL OR versao_comparacao > 0) AND (cpu_nucleos IS NULL OR cpu_nucleos > 0) AND (cpu_threads IS NULL OR cpu_threads > 0) AND (placa_slots_totais IS NULL OR placa_slots_totais > 0)', name='ck_coleta_positive_projections'),
        # Coleta válida precisa ter os campos principais preenchidos.
        db.CheckConstraint('NOT valida OR (patrimonio IS NOT NULL AND versao_formato IS NOT NULL AND coletado_em IS NOT NULL AND origem IS NOT NULL AND perfil IS NOT NULL AND relatorio IS NOT NULL AND versao_comparacao IS NOT NULL AND assinatura_controlada IS NOT NULL AND length(trim(assinatura_controlada)) > 0)', name='ck_coleta_valid_envelope'),
        # Coleta inválida não é processada nem ligada a gabinete.
        db.CheckConstraint("valida OR (processamento = 'RECEBIDA' AND processada_em IS NULL AND id_gabinete IS NULL AND solicitacao_id IS NULL AND aplicacao_automatica IS NULL AND revisao_estado IS NULL AND associacao_estado IS NULL AND revisao_criada_em IS NULL AND configuracao_referencia_id IS NULL AND proposta_controlada IS NULL AND componentes_diferentes IS NULL AND coleta_relevante_conferida_id IS NULL AND revisao_conferida_por_id IS NULL AND revisao_conferida_em IS NULL AND revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL AND associacao_contexto IS NULL AND associacao_definida_por_id IS NULL AND associacao_definida_em IS NULL AND associacao_motivo IS NULL AND erros_validacao IS NOT NULL)", name='ck_coleta_invalid_state'),
        # Cada estado de processamento exige ou proíbe certos campos.
        db.CheckConstraint("CASE WHEN processamento IN ('RECEBIDA','BASE_CADASTRO','AGUARDANDO_CADASTRO','NAO_APLICADA_RECUSA') THEN processada_em IS NULL AND aplicacao_automatica IS NULL AND (processamento = 'RECEBIDA' OR solicitacao_id IS NOT NULL) WHEN processamento = 'PROCESSADA' THEN processada_em IS NOT NULL AND aplicacao_automatica IS NOT NULL AND id_gabinete IS NOT NULL WHEN processamento = 'HISTORICA' THEN processada_em IS NOT NULL AND aplicacao_automatica IS NOT NULL AND COALESCE(aplicacao_automatica->'eventos' = '[]'::jsonb, FALSE) ELSE FALSE END", name='ck_coleta_processing_fields').ddl_if(dialect="postgresql"),
        db.CheckConstraint('(coleta_relevante_conferida_id IS NULL AND revisao_conferida_por_id IS NULL AND revisao_conferida_em IS NULL) OR (coleta_relevante_conferida_id IS NOT NULL AND revisao_conferida_por_id IS NOT NULL AND revisao_conferida_em IS NOT NULL)', name='ck_coleta_conference_trio'),
        # Estado da revisão: pendente não tem decisão; aprovada tem quem decidiu, quando e a versão criada; recusada tem o motivo.
        db.CheckConstraint('revisao_estado IS NULL OR (id_gabinete IS NOT NULL AND revisao_criada_em IS NOT NULL AND configuracao_referencia_id IS NOT NULL AND proposta_controlada IS NOT NULL AND componentes_diferentes IS NOT NULL)', name='ck_coleta_review_base'),
        db.CheckConstraint("CASE revisao_estado WHEN 'PENDENTE' THEN revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL WHEN 'APROVADA' THEN revisao_decidida_por_id IS NOT NULL AND revisao_decidida_em IS NOT NULL AND configuracao_resultante_id IS NOT NULL AND ajustes_observados_na_decisao IS NOT NULL AND coleta_relevante_conferida_id IS NOT NULL AND revisao_conferida_por_id IS NOT NULL AND revisao_conferida_em IS NOT NULL AND revisao_ultrapassada_em IS NULL WHEN 'RECUSADA' THEN revisao_decidida_por_id IS NOT NULL AND revisao_decidida_em IS NOT NULL AND revisao_motivo IS NOT NULL AND length(trim(revisao_motivo)) > 0 AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL WHEN 'ULTRAPASSADA' THEN revisao_ultrapassada_em IS NOT NULL AND revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND ajustes_observados_na_decisao IS NULL ELSE revisao_estado IS NULL AND revisao_criada_em IS NULL AND configuracao_referencia_id IS NULL AND proposta_controlada IS NULL AND componentes_diferentes IS NULL AND coleta_relevante_conferida_id IS NULL AND revisao_conferida_por_id IS NULL AND revisao_conferida_em IS NULL AND revisao_decidida_por_id IS NULL AND revisao_decidida_em IS NULL AND revisao_motivo IS NULL AND configuracao_resultante_id IS NULL AND revisao_ultrapassada_em IS NULL AND ajustes_observados_na_decisao IS NULL END", name='ck_coleta_review_fields'),
        db.CheckConstraint("(associacao_estado IS NULL AND associacao_contexto IS NULL AND associacao_definida_por_id IS NULL AND associacao_definida_em IS NULL AND associacao_motivo IS NULL) OR (associacao_estado IS NOT NULL AND associacao_contexto IS NOT NULL AND ((associacao_definida_por_id IS NULL AND associacao_definida_em IS NULL AND associacao_motivo IS NULL) OR (associacao_estado = 'VINCULADA' AND associacao_definida_por_id IS NOT NULL AND associacao_definida_em IS NOT NULL AND associacao_motivo IS NOT NULL AND length(trim(associacao_motivo)) > 0)))", name='ck_coleta_association_fields'),
        # Os campos JSON precisam ter o formato certo (objeto ou lista).
        db.CheckConstraint("relatorio IS NULL OR jsonb_typeof(relatorio) = 'object'", name='ck_coleta_relatorio_object').ddl_if(dialect="postgresql"),
        db.CheckConstraint("proposta_controlada IS NULL OR jsonb_typeof(proposta_controlada) = 'object'", name='ck_coleta_proposta_controlada_object').ddl_if(dialect="postgresql"),
        db.CheckConstraint("associacao_contexto IS NULL OR jsonb_typeof(associacao_contexto) = 'object'", name='ck_coleta_associacao_contexto_object').ddl_if(dialect="postgresql"),
        db.CheckConstraint("erros_validacao IS NULL OR (jsonb_typeof(erros_validacao) = 'array')", name='ck_coleta_erros_validacao_array').ddl_if(dialect="postgresql"),
        db.CheckConstraint("valida OR CASE WHEN jsonb_typeof(erros_validacao) = 'array' THEN jsonb_array_length(erros_validacao) > 0 ELSE FALSE END", name='ck_coleta_invalid_errors_nonempty').ddl_if(dialect="postgresql"),
        db.CheckConstraint("componentes_diferentes IS NULL OR (jsonb_typeof(componentes_diferentes) = 'array')", name='ck_coleta_componentes_diferentes_array').ddl_if(dialect="postgresql"),
        db.CheckConstraint("aplicacao_automatica IS NULL OR COALESCE(jsonb_typeof(aplicacao_automatica) = 'object' AND aplicacao_automatica->'versao' = '1'::jsonb AND jsonb_typeof(aplicacao_automatica->'eventos') = 'array', FALSE)", name='ck_coleta_aplicacao_automatica_events').ddl_if(dialect="postgresql"),
        db.CheckConstraint("ajustes_observados_na_decisao IS NULL OR COALESCE(jsonb_typeof(ajustes_observados_na_decisao) = 'object' AND ajustes_observados_na_decisao->'versao' = '1'::jsonb AND jsonb_typeof(ajustes_observados_na_decisao->'eventos') = 'array', FALSE)", name='ck_coleta_ajustes_observados_na_decisao_events').ddl_if(dialect="postgresql"),
        # A coleta aponta para o gabinete com o mesmo patrimônio.
        db.ForeignKeyConstraint(['id_gabinete', 'patrimonio'], ['gabinete.id_gabinete', 'gabinete.num_patrimonio'], name='fk_coleta_case_tag'),
        db.ForeignKeyConstraint(['solicitacao_id', 'patrimonio'], ['solicitacao_cadastro.id', 'solicitacao_cadastro.patrimonio'], name='fk_coleta_request_tag', use_alter=True),
        # Configuração de referência e resultante sempre do mesmo gabinete da coleta.
        db.ForeignKeyConstraint(['configuracao_referencia_id', 'id_gabinete'], ['configuracao_gabinete.id', 'configuracao_gabinete.id_gabinete'], name='fk_coleta_reference_case', use_alter=True),
        db.ForeignKeyConstraint(['configuracao_resultante_id', 'id_gabinete'], ['configuracao_gabinete.id', 'configuracao_gabinete.id_gabinete'], name='fk_coleta_result_case', use_alter=True),
        db.ForeignKeyConstraint(['coleta_relevante_conferida_id', 'id_gabinete'], ['coleta.id', 'coleta.id_gabinete'], name='fk_coleta_conference_case', use_alter=True),
        db.ForeignKeyConstraint(['revisao_conferida_por_id'], ['usuario.id'], name='fk_coleta_revisao_conferida_por_id'),
        db.ForeignKeyConstraint(['revisao_decidida_por_id'], ['usuario.id'], name='fk_coleta_revisao_decidida_por_id'),
        db.ForeignKeyConstraint(['associacao_definida_por_id'], ['usuario.id'], name='fk_coleta_associacao_definida_por_id'),
    )

    # Only the case ID has a relationship writer. The tag belongs to the
    # received envelope; other composite references are explicit column writes.
    computer_case = db.relationship("ComputerCase", back_populates="collections",
        primaryjoin="and_(Collection.computer_case_id == ComputerCase.id, Collection.asset_tag == ComputerCase.asset_tag)",
        foreign_keys=[computer_case_id])
    registration_request = db.relationship("RegistrationRequest", viewonly=True,
        primaryjoin="and_(Collection.registration_request_id == RegistrationRequest.id, Collection.asset_tag == RegistrationRequest.asset_tag)",
        foreign_keys=[registration_request_id])
    reference_configuration = db.relationship("CaseConfiguration", viewonly=True,
        primaryjoin="and_(Collection.reference_configuration_id == CaseConfiguration.id, Collection.computer_case_id == CaseConfiguration.computer_case_id)",
        foreign_keys=[reference_configuration_id])
    resulting_configuration = db.relationship("CaseConfiguration", viewonly=True,
        primaryjoin="and_(Collection.resulting_configuration_id == CaseConfiguration.id, Collection.computer_case_id == CaseConfiguration.computer_case_id)",
        foreign_keys=[resulting_configuration_id])
    reviewed_relevant_collection = db.relationship("Collection", viewonly=True, uselist=False,
        primaryjoin="and_(Collection.reviewed_relevant_collection_id == remote(Collection.id), Collection.computer_case_id == remote(Collection.computer_case_id))",
        foreign_keys=[reviewed_relevant_collection_id], remote_side=[id, computer_case_id])
