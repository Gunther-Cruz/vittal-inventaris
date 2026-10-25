from datetime import datetime, timezone

from app.domain.enums import MaintenanceType, ServiceOrderStatus, ServiceOrderTargetType
from app.extensions import db


class ServiceOrder(db.Model):
    """Technical execution record for a ticket or standalone maintenance work."""

    __tablename__ = "ordem_servico"

    id = db.Column("id_ordem_servico", db.Integer, primary_key=True)
    ticket_id = db.Column(
        "id_chamado",
        db.Integer,
        db.ForeignKey("chamado.id_chamado"),
        nullable=True,
        index=True,
    )
    technician_id = db.Column(
        "id_tecnico_responsavel",
        db.Integer,
        db.ForeignKey("usuario.id"),
        nullable=False,
        index=True,
    )
    problem_type_id = db.Column(
        "id_tipo_problema",
        db.Integer,
        db.ForeignKey("tipo_problema.id_tipo_problema"),
        nullable=False,
        index=True,
    )
    target_type = db.Column(
        "alvo_tipo",
        db.Enum(ServiceOrderTargetType, name="alvo_tipo_os", native_enum=False, length=40),
        nullable=False,
        index=True,
    )
    computer_case_id = db.Column(
        "id_gabinete",
        db.Integer,
        db.ForeignKey("gabinete.id_gabinete"),
        nullable=True,
        index=True,
    )
    monitor_id = db.Column(
        "id_monitor",
        db.Integer,
        db.ForeignKey("monitor.id_monitor"),
        nullable=True,
        index=True,
    )
    laboratory_id = db.Column(
        "id_laboratorio",
        db.Integer,
        db.ForeignKey("laboratorio.id_laboratorio"),
        nullable=True,
        index=True,
    )
    workstation_id = db.Column(
        "id_estacao",
        db.Integer,
        db.ForeignKey("estacao_trabalho.id_estacao"),
        nullable=True,
        index=True,
    )
    status = db.Column(
        "status_os",
        db.Enum(ServiceOrderStatus, name="status_os", native_enum=False, length=40),
        nullable=False,
        default=ServiceOrderStatus.ABERTA,
        index=True,
    )
    maintenance_type = db.Column(
        "tipo_manutencao",
        db.Enum(MaintenanceType, name="tipo_manutencao", native_enum=False, length=40),
        nullable=False,
    )
    opened_at = db.Column(
        "data_abertura_os",
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    closed_at = db.Column("data_fechamento_os", db.DateTime(timezone=True), nullable=True)
    diagnosis = db.Column("diagnostico", db.Text, nullable=True)
    performed_service = db.Column("servico_executado", db.Text, nullable=True)
    notes = db.Column("observacao", db.Text, nullable=True)

    ticket = db.relationship("Ticket")
    technician = db.relationship("Usuario")
    problem_type = db.relationship("ProblemType")
    computer_case = db.relationship("ComputerCase")
    monitor = db.relationship("Monitor")
    laboratory = db.relationship("Laboratory")
    workstation = db.relationship("Workstation")

    def __repr__(self) -> str:
        return (
            f"<ServiceOrder id={self.id!r} target_type={self.target_type.value!r} "
            f"status={self.status.value!r}>"
        )
