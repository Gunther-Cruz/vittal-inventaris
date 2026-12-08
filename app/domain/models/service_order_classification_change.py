"""Inactive persistence structure; business transitions belong to future services."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db


# TABELA os_classificacao_historico: cada reclassificação da OS (antes, depois, quem e motivo).
class ServiceOrderClassificationChange(db.Model):
    __tablename__ = 'os_classificacao_historico'

    id = db.Column('id', db.Integer, nullable=False, primary_key=True)
    service_order_id = db.Column('os_id', db.Integer, nullable=False)
    previous_service_type_id = db.Column('tipo_anterior_id', db.Integer, nullable=True)
    new_service_type_id = db.Column('tipo_novo_id', db.Integer, nullable=False)
    changed_by_id = db.Column('alterado_por_id', db.Integer, nullable=False)
    changed_at = db.Column('alterado_em', db.DateTime(timezone=True), nullable=False)
    reason = db.Column('motivo', db.Text, nullable=False)
    previous_rules = db.Column('regras_anteriores', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    new_rules = db.Column('regras_novas', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=False)
    adjustment_context = db.Column('contexto_ajuste', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)

    # SQL handles row-local shape and identity. Actor eligibility, JSON element
    # semantics, approval and observation timing require future service checks.
    __table_args__ = (
        # Tipo e regras anteriores andam juntos.
        db.CheckConstraint('(tipo_anterior_id IS NULL AND regras_anteriores IS NULL) OR (tipo_anterior_id IS NOT NULL AND regras_anteriores IS NOT NULL)', name='ck_classification_previous_pair'),
        # O motivo da reclassificação é obrigatório.
        db.CheckConstraint('length(trim(motivo)) > 0', name='ck_classification_reason'),
        db.CheckConstraint("regras_anteriores IS NULL OR (jsonb_typeof(regras_anteriores) = 'object')", name='ck_classification_regras_anteriores_shape').ddl_if(dialect="postgresql"),
        db.CheckConstraint("regras_novas IS NULL OR (jsonb_typeof(regras_novas) = 'object')", name='ck_classification_regras_novas_shape').ddl_if(dialect="postgresql"),
        db.CheckConstraint("contexto_ajuste IS NULL OR (jsonb_typeof(contexto_ajuste) = 'object')", name='ck_classification_contexto_ajuste_shape').ddl_if(dialect="postgresql"),
        db.ForeignKeyConstraint(['os_id'], ['ordem_servico.id_ordem_servico'], name='fk_classification_order'),
        db.ForeignKeyConstraint(['tipo_anterior_id'], ['tipo_problema.id_tipo_problema'], name='fk_classification_previous_type'),
        db.ForeignKeyConstraint(['tipo_novo_id'], ['tipo_problema.id_tipo_problema'], name='fk_classification_new_type'),
        db.ForeignKeyConstraint(['alterado_por_id'], ['usuario.id'], name='fk_classification_actor'),
        # Índice para mostrar o histórico em ordem.
        db.Index('ix_classification_order_chronology', 'os_id', 'alterado_em', 'id'),
    )

    # Explicit FK paths disambiguate the two service types. Read navigation
    # cannot propagate deletion or replace snapshots when a type is edited.
    service_order = db.relationship("ServiceOrder", foreign_keys=[service_order_id], viewonly=True)
    previous_service_type = db.relationship("ProblemType", foreign_keys=[previous_service_type_id], viewonly=True)
    new_service_type = db.relationship("ProblemType", foreign_keys=[new_service_type_id], viewonly=True)
    changed_by = db.relationship("Usuario", foreign_keys=[changed_by_id], viewonly=True)
