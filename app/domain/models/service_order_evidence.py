"""Inactive persistence structure; business transitions belong to future services."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db


# TABELA os_evidencia: liga uma coleta a um atendimento como evidência (e quais componentes ela cobre).
class ServiceOrderEvidence(db.Model):
    __tablename__ = 'os_evidencia'

    id = db.Column('id', db.Integer, nullable=False, primary_key=True)
    attendance_id = db.Column('atendimento_id', db.Integer, nullable=False)
    computer_case_id = db.Column('id_gabinete', db.Integer, nullable=False)
    collection_id = db.Column('coleta_id', db.Integer, nullable=False)
    compared_configuration_id = db.Column('configuracao_comparada_id', db.Integer, nullable=False)
    related_components = db.Column('componentes_relacionados', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=False)
    detected_components = db.Column('componentes_detectados', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=False)
    comparison_version = db.Column('versao_comparacao', db.Integer, nullable=False)
    linked_at = db.Column('vinculada_em', db.DateTime(timezone=True), nullable=False)

    # SQL handles row-local shape and identity. Actor eligibility, JSON element
    # semantics, approval and observation timing require future service checks.
    __table_args__ = (
        # A mesma coleta não entra duas vezes como evidência do mesmo atendimento.
        db.UniqueConstraint('atendimento_id', 'coleta_id', name='uq_evidence_attendance_collection'),
        # Versão da regra de comparação usada.
        db.CheckConstraint('versao_comparacao > 0', name='ck_evidence_comparison_version'),
        db.CheckConstraint("componentes_relacionados IS NULL OR (CASE WHEN jsonb_typeof(componentes_relacionados) = 'array' THEN jsonb_array_length(componentes_relacionados) > 0 ELSE FALSE END)", name='ck_evidence_componentes_relacionados_shape').ddl_if(dialect="postgresql"),
        db.CheckConstraint("componentes_detectados IS NULL OR (jsonb_typeof(componentes_detectados) = 'array')", name='ck_evidence_componentes_detectados_shape').ddl_if(dialect="postgresql"),
        # Atendimento, coleta e configuração comparada sempre do mesmo gabinete.
        db.ForeignKeyConstraint(['atendimento_id', 'id_gabinete'], ['os_atendimento.id', 'os_atendimento.id_gabinete'], name='fk_evidence_attendance_case', use_alter=True),
        db.ForeignKeyConstraint(['id_gabinete'], ['gabinete.id_gabinete'], name='fk_evidence_case'),
        db.ForeignKeyConstraint(['coleta_id', 'id_gabinete'], ['coleta.id', 'coleta.id_gabinete'], name='fk_evidence_collection_case'),
        db.ForeignKeyConstraint(['configuracao_comparada_id', 'id_gabinete'], ['configuracao_gabinete.id', 'configuracao_gabinete.id_gabinete'], name='fk_evidence_configuration_case'),
        # Índices de busca.
        db.Index('ix_evidence_attendance', 'atendimento_id'),
        db.Index('ix_evidence_collection', 'coleta_id'),
        db.Index('ix_evidence_configuration', 'configuracao_comparada_id'),
    )

    # Composite references share the case identity; scalar IDs are the only
    # persistence path, avoiding competing relationship writers and cascades.
    attendance = db.relationship("ServiceOrderAttendance", viewonly=True,
        primaryjoin="and_(ServiceOrderEvidence.attendance_id == ServiceOrderAttendance.id, ServiceOrderEvidence.computer_case_id == ServiceOrderAttendance.computer_case_id)",
        foreign_keys=[attendance_id, computer_case_id])
    computer_case = db.relationship("ComputerCase", foreign_keys=[computer_case_id], viewonly=True)
    collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(ServiceOrderEvidence.collection_id == Collection.id, ServiceOrderEvidence.computer_case_id == Collection.computer_case_id)",
        foreign_keys=[collection_id, computer_case_id])
    compared_configuration = db.relationship("CaseConfiguration", viewonly=True,
        primaryjoin="and_(ServiceOrderEvidence.compared_configuration_id == CaseConfiguration.id, ServiceOrderEvidence.computer_case_id == CaseConfiguration.computer_case_id)",
        foreign_keys=[compared_configuration_id, computer_case_id])
