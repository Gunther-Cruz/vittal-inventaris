from datetime import datetime, timezone

from app.domain.enums import MaintenanceType, ServiceOrderStatus, ServiceOrderTargetType, ServiceBehavior, ServiceOrderOrigin
from sqlalchemy.dialects.postgresql import JSONB
from app.extensions import db


# TABELA ordem_servico: a OS (alvo, classificação, técnico, status e encerramento).
class ServiceOrder(db.Model):
    """Technical execution record for a ticket or standalone maintenance work."""

    __tablename__ = "ordem_servico"
    __table_args__ = (
        # Serviço que exige coleta ou fonte só vale para gabinete.
        db.CheckConstraint("comportamento_exigido = 'REGISTRO' OR alvo_tipo = 'COMPUTER_CASE'", name='ck_order_behavior_target'),
        # O alvo da OS precisa estar preenchido conforme o tipo (gabinete, monitor, estação ou laboratório).
        db.CheckConstraint("(alvo_tipo = 'COMPUTER_CASE' AND id_gabinete IS NOT NULL) OR (alvo_tipo = 'MONITOR' AND id_monitor IS NOT NULL) OR (alvo_tipo = 'WORKSTATION' AND id_estacao IS NOT NULL) OR (alvo_tipo = 'LABORATORY' AND id_laboratorio IS NOT NULL)", name='ck_order_target_presence'),
        # Tipo de problema e regras de classificação andam juntos.
        db.CheckConstraint("(id_tipo_problema IS NULL AND regras_classificacao IS NULL) OR (id_tipo_problema IS NOT NULL AND regras_classificacao IS NOT NULL)", name='ck_order_classification_pair'),
        # OS manual já nasce com técnico, tipo de problema e tipo de manutenção.
        db.CheckConstraint("origem <> 'MANUAL' OR (id_tecnico_responsavel IS NOT NULL AND id_tipo_problema IS NOT NULL AND tipo_manutencao IS NOT NULL)", name='ck_order_manual_fields'),
        # OS automática (de coleta) é sempre de gabinete e observável.
        db.CheckConstraint("origem <> 'COLETA' OR (comportamento_exigido = 'OBSERVAVEL' AND alvo_tipo = 'COMPUTER_CASE')", name='ck_order_collection_fields'),
        db.CheckConstraint("alvo_tipo IN ('LABORATORY','WORKSTATION','COMPUTER_CASE','MONITOR')", name='ck_order_target_domain'),
        # Tipos de manutenção: corretiva, preventiva ou inspeção.
        db.CheckConstraint("tipo_manutencao IS NULL OR tipo_manutencao IN ('CORRETIVA','PREVENTIVA','INSPECAO')", name='ck_order_maintenance_domain'),
        # CICLO DE VIDA NO BANCO: OS aberta não tem fechamento; FINALIZADA exige data, quem encerrou, técnico, diagnóstico e serviço executado; CANCELADA exige motivo.
        db.CheckConstraint("(status_os IN ('ABERTA','EM_EXECUCAO','AGUARDANDO_MANUTENCAO') AND data_fechamento_os IS NULL AND encerrado_por_id IS NULL AND motivo_cancelamento IS NULL) OR (status_os = 'FINALIZADA' AND data_fechamento_os IS NOT NULL AND encerrado_por_id IS NOT NULL AND id_tecnico_responsavel IS NOT NULL AND id_tipo_problema IS NOT NULL AND tipo_manutencao IS NOT NULL AND diagnostico IS NOT NULL AND length(trim(diagnostico)) > 0 AND servico_executado IS NOT NULL AND length(trim(servico_executado)) > 0 AND motivo_cancelamento IS NULL) OR (status_os = 'CANCELADA' AND data_fechamento_os IS NOT NULL AND encerrado_por_id IS NOT NULL AND motivo_cancelamento IS NOT NULL AND length(trim(motivo_cancelamento)) > 0)", name='ck_order_lifecycle'),
        db.CheckConstraint("regras_classificacao IS NULL OR jsonb_typeof(regras_classificacao) = 'object'", name='ck_order_rules_object').ddl_if(dialect='postgresql'),
    )
    origin = db.Column('origem', db.Enum(ServiceOrderOrigin, native_enum=False, create_constraint=True, validate_strings=True,
        length=16, name='ck_order_origin', values_callable=lambda e: [v.value for v in e]), nullable=False)
    required_behavior = db.Column('comportamento_exigido', db.Enum(ServiceBehavior, native_enum=False, create_constraint=True,
        validate_strings=True, length=16, name='ck_order_behavior', values_callable=lambda e: [v.value for v in e]), nullable=False)
    classification_rules = db.Column('regras_classificacao', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), 'sqlite'), nullable=True)
    closed_by_id = db.Column('encerrado_por_id', db.Integer, db.ForeignKey('usuario.id', name='fk_order_closed_by'), nullable=True)
    cancellation_reason = db.Column('motivo_cancelamento', db.Text, nullable=True)
    closed_by = db.relationship('Usuario', foreign_keys=[closed_by_id])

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
        nullable=True,
        index=True,
    )
    problem_type_id = db.Column(
        "id_tipo_problema",
        db.Integer,
        db.ForeignKey("tipo_problema.id_tipo_problema"),
        nullable=True,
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
        nullable=True,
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
    technician = db.relationship("Usuario", foreign_keys=[technician_id])
    problem_type = db.relationship("ProblemType")
    computer_case = db.relationship("ComputerCase")
    monitor = db.relationship("Monitor")
    laboratory = db.relationship("Laboratory")
    workstation = db.relationship("Workstation")

    @property
    # Nome do serviço gravado na classificação (para o histórico).
    def historical_service_label(self):
        rules = self.classification_rules
        return f"{rules['codigo']} - {rules['nome']}" if rules else 'Aguardando classificação'

    def __repr__(self) -> str:
        return (
            f"<ServiceOrder id={self.id!r} target_type={self.target_type.value!r} "
            f"status={self.status.value!r}>"
        )
