"""Approved persistence structure; future services own transitions and JSON elements."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.domain.enums import (RegistrationStatus)


# TABELA solicitacao_cadastro: pedido de CADASTRO INICIAL de um gabinete novo, criado pela primeira coleta.
class RegistrationRequest(db.Model):
    __tablename__ = 'solicitacao_cadastro'

    id = db.Column('id', db.Integer, nullable=False, primary_key=True)
    asset_tag = db.Column('patrimonio', db.String(80), nullable=False)
    base_collection_id = db.Column('coleta_base_id', db.Integer, nullable=False)
    status = db.Column('estado', db.Enum(RegistrationStatus, native_enum=False, create_constraint=True, validate_strings=True, length=16, name='ck_solicitacao_estado', values_callable=lambda kind: [item.value for item in kind]), nullable=False)
    created_at = db.Column('criada_em', db.DateTime(timezone=True), nullable=False)
    decided_by_id = db.Column('decidido_por_id', db.Integer, nullable=True)
    decided_at = db.Column('decidido_em', db.DateTime(timezone=True), nullable=True)
    decision_reason = db.Column('motivo_decisao', db.Text, nullable=True)
    created_computer_case_id = db.Column('gabinete_criado_id', db.Integer, nullable=True)

    # PostgreSQL owns shape/row invariants. JSON element semantics, actor
    # permissions and approval across rows remain future service checks.
    __table_args__ = (
        # Cada coleta-base gera no máximo uma solicitação.
        db.UniqueConstraint('coleta_base_id', name='uq_solicitacao_base'),
        db.UniqueConstraint('id', 'patrimonio', name='uq_solicitacao_id_tag'),
        # Só uma solicitação pendente por patrimônio.
        db.Index('uq_solicitacao_pending_tag', 'patrimonio', unique=True, postgresql_where=db.text("estado = 'PENDENTE'"), sqlite_where=db.text("estado = 'PENDENTE'")),
        # O patrimônio não pode estar vazio.
        db.CheckConstraint('length(trim(patrimonio)) > 0', name='ck_solicitacao_tag_nonempty'),
        # Pendente não tem decisão; aprovada tem o gabinete criado; recusada tem o motivo.
        db.CheckConstraint("CASE estado WHEN 'PENDENTE' THEN decidido_por_id IS NULL AND decidido_em IS NULL AND motivo_decisao IS NULL AND gabinete_criado_id IS NULL WHEN 'APROVADA' THEN decidido_por_id IS NOT NULL AND decidido_em IS NOT NULL AND gabinete_criado_id IS NOT NULL WHEN 'RECUSADA' THEN decidido_por_id IS NOT NULL AND decidido_em IS NOT NULL AND motivo_decisao IS NOT NULL AND length(trim(motivo_decisao)) > 0 AND gabinete_criado_id IS NULL ELSE FALSE END", name='ck_solicitacao_decision_fields'),
        db.ForeignKeyConstraint(['coleta_base_id', 'patrimonio'], ['coleta.id', 'coleta.patrimonio'], name='fk_solicitacao_base_tag', use_alter=True),
        db.ForeignKeyConstraint(['gabinete_criado_id', 'patrimonio'], ['gabinete.id_gabinete', 'gabinete.num_patrimonio'], name='fk_solicitacao_created_case_tag'),
        db.ForeignKeyConstraint(['decidido_por_id'], ['usuario.id'], name='fk_solicitacao_decided_by'),
    )

    # Navigation is read-only: staged future writers set the IDs explicitly,
    # rather than having two relationships compete to synchronize the tag.
    base_collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(RegistrationRequest.base_collection_id == Collection.id, RegistrationRequest.asset_tag == Collection.asset_tag)",
        foreign_keys=[base_collection_id])
    created_computer_case = db.relationship("ComputerCase", viewonly=True,
        primaryjoin="and_(RegistrationRequest.created_computer_case_id == ComputerCase.id, RegistrationRequest.asset_tag == ComputerCase.asset_tag)",
        foreign_keys=[created_computer_case_id])
