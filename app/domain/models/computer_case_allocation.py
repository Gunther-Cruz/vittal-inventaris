from datetime import datetime, timezone

from app.extensions import db


# TABELA alocacao_gabinete_estacao: HISTÓRICO DE MOVIMENTAÇÃO do gabinete (entrou quando, saiu quando, quem e por quê).
class ComputerCaseAllocation(db.Model):
    """Historical allocation of a computer case to a workstation."""

    __tablename__ = "alocacao_gabinete_estacao"
    # Only open history participates: closed movements may repeat indefinitely.
    __table_args__ = (
        # Um gabinete só pode ter UMA alocação aberta (sem data de fim).
        db.Index('uq_computer_case_allocation_open_asset', 'id_gabinete', unique=True,
                 postgresql_where=db.text('data_fim IS NULL'), sqlite_where=db.text('data_fim IS NULL')),
        # Uma estação só pode ter UM gabinete com alocação aberta.
        db.Index('uq_computer_case_allocation_open_station', 'id_estacao', unique=True,
                 postgresql_where=db.text('data_fim IS NULL'), sqlite_where=db.text('data_fim IS NULL')),
        # Alocação aberta não tem dados de retirada; fechada precisa de quem retirou e do motivo (ou é um encerramento antigo).
        db.CheckConstraint(
            "(data_fim IS NULL AND id_tecnico_retirada IS NULL AND motivo_retirada IS NULL "
            "AND observacao_retirada IS NULL AND NOT encerramento_legado "
            "AND motivo_encerramento_legado IS NULL AND observacao_encerramento_legado IS NULL) "
            "OR (data_fim IS NOT NULL AND encerramento_legado AND id_tecnico_retirada IS NULL "
            "AND motivo_retirada IS NULL AND observacao_retirada IS NULL) "
            "OR (data_fim IS NOT NULL AND NOT encerramento_legado AND id_tecnico_retirada IS NOT NULL "
            "AND motivo_retirada IS NOT NULL AND length(trim(motivo_retirada)) > 0 "
            "AND motivo_encerramento_legado IS NULL AND observacao_encerramento_legado IS NULL)",
            name="ck_computer_case_allocation_closure_shape",
        ),
    )

    id = db.Column("id_alocacao_gabinete", db.Integer, primary_key=True)
    computer_case_id = db.Column(
        "id_gabinete",
        db.Integer,
        db.ForeignKey("gabinete.id_gabinete"),
        nullable=False,
        index=True,
    )
    workstation_id = db.Column(
        "id_estacao",
        db.Integer,
        db.ForeignKey("estacao_trabalho.id_estacao"),
        nullable=False,
        index=True,
    )
    technician_id = db.Column(
        "id_tecnico_responsavel",
        db.Integer,
        db.ForeignKey("usuario.id"),
        nullable=False,
        index=True,
    )
    start_at = db.Column(
        "data_inicio",
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    end_at = db.Column("data_fim", db.DateTime(timezone=True), nullable=True, index=True)
    movement_reason = db.Column("motivo_movimentacao", db.String(255), nullable=True)
    notes = db.Column("observacao", db.Text, nullable=True)

    # Entry data (technician_id, start_at, movement_reason, notes) is never
    # overwritten by the withdrawal, which has its own author and text.
    withdrawal_technician_id = db.Column(
        "id_tecnico_retirada",
        db.Integer,
        db.ForeignKey("usuario.id"),
        nullable=True,
        index=True,
    )
    withdrawal_reason = db.Column("motivo_retirada", db.String(255), nullable=True)
    withdrawal_notes = db.Column("observacao_retirada", db.Text, nullable=True)
    # Closed rows written before the split kept one text pair of uncertain
    # origin (entry or withdrawal) and no withdrawal author.
    legacy_closure = db.Column(
        "encerramento_legado", db.Boolean, nullable=False, default=False, server_default=db.false(),
    )
    legacy_closure_reason = db.Column("motivo_encerramento_legado", db.String(255), nullable=True)
    legacy_closure_notes = db.Column("observacao_encerramento_legado", db.Text, nullable=True)

    computer_case = db.relationship("ComputerCase", back_populates="allocations")
    workstation = db.relationship("Workstation", back_populates="computer_case_allocations")
    technician = db.relationship("Usuario", foreign_keys=[technician_id])
    withdrawal_technician = db.relationship("Usuario", foreign_keys=[withdrawal_technician_id])

    def __repr__(self) -> str:
        return (
            f"<ComputerCaseAllocation id={self.id!r} computer_case_id={self.computer_case_id!r} "
            f"workstation_id={self.workstation_id!r} end_at={self.end_at!r}>"
        )
