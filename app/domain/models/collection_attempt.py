"""Approved persistence structure; future services own transitions and JSON elements."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.domain.enums import (CollectionAttemptResult)


# TABELA tentativa_coleta: cada envio de JSON, inclusive reenvios, conflitos e rejeitados.
class CollectionAttempt(db.Model):
    __tablename__ = 'tentativa_coleta'

    id = db.Column('id', db.Integer, nullable=False, primary_key=True)
    received_at = db.Column('recebida_em', db.DateTime(timezone=True), nullable=False)
    result = db.Column('resultado', db.Enum(CollectionAttemptResult, native_enum=False, create_constraint=True, validate_strings=True, length=24, name='ck_tentativa_resultado', values_callable=lambda kind: [item.value for item in kind]), nullable=False)
    collection_id = db.Column('coleta_id', db.Integer, nullable=True)
    reported_collection_id = db.Column('id_coleta_informado', db.Text, nullable=True)
    received_hash = db.Column('hash_recebido', db.String(64), nullable=True)
    errors = db.Column('erros', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)

    # PostgreSQL owns shape/row invariants. JSON element semantics, actor
    # permissions and approval across rows remain future service checks.
    __table_args__ = (
        db.ForeignKeyConstraint(['coleta_id'], ['coleta.id'], name='fk_tentativa_collection'),
        # Reenvio e conflito precisam apontar a coleta original.
        db.CheckConstraint("resultado NOT IN ('REENVIO','CONFLITO') OR coleta_id IS NOT NULL", name='ck_tentativa_identified_replay'),
        # Conflito, inválido e falha precisam registrar os erros.
        db.CheckConstraint("resultado NOT IN ('CONFLITO','INVALIDA','FALHA_PROCESSAMENTO') OR erros IS NOT NULL", name='ck_tentativa_error_required'),
        db.CheckConstraint("erros IS NULL OR (jsonb_typeof(erros) = 'array')", name='ck_tentativa_errors_array').ddl_if(dialect="postgresql"),
        db.CheckConstraint("resultado NOT IN ('CONFLITO','INVALIDA','FALHA_PROCESSAMENTO') OR CASE WHEN jsonb_typeof(erros) = 'array' THEN jsonb_array_length(erros) > 0 ELSE FALSE END", name='ck_tentativa_error_nonempty').ddl_if(dialect="postgresql"),
        # Índices para listar as tentativas por coleta e por resultado.
        db.Index('ix_tentativa_collection_received', 'coleta_id', 'recebida_em'),
        db.Index('ix_tentativa_result_received', 'resultado', 'recebida_em'),
    )

    collection = db.relationship("Collection", foreign_keys=[collection_id])
