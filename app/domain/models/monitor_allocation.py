from datetime import datetime, timezone

from app.extensions import db


# TABELA alocacao_monitor_estacao: HISTÓRICO DE MOVIMENTAÇÃO do monitor (mesmas regras do gabinete).
class MonitorAllocation(db.Model):
    """Historical allocation of a monitor to a workstation."""

    __tablename__ = "alocacao_monitor_estacao"
    # The monitor slot is independent of the case slot on the same workstation.
    __table_args__ = (
        # Um monitor só pode ter UMA alocação aberta.
        db.Index('uq_monitor_allocation_open_asset', 'id_monitor', unique=True,
                 postgresql_where=db.text('data_fim IS NULL'), sqlite_where=db.text('data_fim IS NULL')),
        # Uma estação só pode ter UM monitor com alocação aberta.
        db.Index('uq_monitor_allocation_open_station', 'id_estacao', unique=True,
                 postgresql_where=db.text('data_fim IS NULL'), sqlite_where=db.text('data_fim IS NULL')),
        # Alocação fechada precisa de quem retirou e do motivo.
        db.CheckConstraint(
            "(data_fim IS NULL AND id_tecnico_retirada IS NULL AND motivo_retirada IS NULL "
            "AND observacao_retirada IS NULL AND NOT encerramento_legado "
            "AND motivo_encerramento_legado IS NULL AND observacao_encerramento_legado IS NULL) "
            "OR (data_fim IS NOT NULL AND encerramento_legado AND id_tecnico_retirada IS NULL "
            "AND motivo_retirada IS NULL AND observacao_retirada IS NULL) "
            "OR (data_fim IS NOT NULL AND NOT encerramento_legado AND id_tecnico_retirada IS NOT NULL "
            "AND motivo_retirada IS NOT NULL AND length(trim(motivo_retirada)) > 0 "
            "AND motivo_encerramento_legado IS NULL AND observacao_encerramento_legado IS NULL)",
            name="ck_monitor_allocation_closure_shape",
        ),
    )

    id = db.Column("id_alocacao_monitor", db.Integer, primary_key=True)
    monitor_id = db.Column(
        "id_monitor",
        db.Integer,
        db.ForeignKey("monitor.id_monitor"),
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

    monitor = db.relationship("Monitor", back_populates="allocations")
    workstation = db.relationship("Workstation", back_populates="monitor_allocations")
    technician = db.relationship("Usuario", foreign_keys=[technician_id])
    withdrawal_technician = db.relationship("Usuario", foreign_keys=[withdrawal_technician_id])

    def __repr__(self) -> str:
        return (
            f"<MonitorAllocation id={self.id!r} monitor_id={self.monitor_id!r} "
            f"workstation_id={self.workstation_id!r} end_at={self.end_at!r}>"
        )
