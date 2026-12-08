"""Inactive persistence structure; business transitions belong to future services."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.domain.enums import ServiceOrderTargetType, ServiceBehavior, AttendanceResult


# TABELA os_atendimento: cada atendimento de uma OS em um alvo (o que foi feito, resultado e evidência).
class ServiceOrderAttendance(db.Model):
    __tablename__ = 'os_atendimento'

    # The PK also participates in the completion FK; keep its generated identity.
    id = db.Column('id', db.Integer, nullable=False, primary_key=True, autoincrement="ignore_fk")
    service_order_id = db.Column('os_id', db.Integer, nullable=False)
    target_type = db.Column('alvo_tipo', db.Enum(ServiceOrderTargetType, native_enum=False, create_constraint=True, validate_strings=True, length=40, name='ck_attendance_target_type', values_callable=lambda kind: [item.value for item in kind]), nullable=False)
    computer_case_id = db.Column('id_gabinete', db.Integer, nullable=True)
    monitor_id = db.Column('id_monitor', db.Integer, nullable=True)
    workstation_id = db.Column('id_estacao', db.Integer, nullable=True)
    laboratory_id = db.Column('id_laboratorio', db.Integer, nullable=True)
    registered_at = db.Column('registrado_em', db.DateTime(timezone=True), nullable=False)
    context = db.Column('contexto', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=False)
    required_behavior = db.Column('comportamento_exigido', db.Enum(ServiceBehavior, native_enum=False, create_constraint=True, validate_strings=True, length=16, name='ck_attendance_behavior', values_callable=lambda kind: [item.value for item in kind]), nullable=False)
    reference_configuration_id = db.Column('configuracao_referencia_id', db.Integer, nullable=True)
    divergence_source_collection_id = db.Column('coleta_origem_divergencia_id', db.Integer, nullable=True)
    actions = db.Column('acoes', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=False)
    result_code = db.Column('resultado_codigo', db.Enum(AttendanceResult, native_enum=False, create_constraint=True, validate_strings=True, length=24, name='ck_attendance_result', values_callable=lambda kind: [item.value for item in kind]), nullable=True)
    result_description = db.Column('resultado_relato', db.Text, nullable=True)
    responsible_technician_id = db.Column('responsavel_id', db.Integer, nullable=True)
    serviced_at = db.Column('atendido_em', db.DateTime(timezone=True), nullable=True)
    intervention_at = db.Column('intervencao_em', db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column('concluido_em', db.DateTime(timezone=True), nullable=True)
    completion_collection_id = db.Column('coleta_conclusao_id', db.Integer, nullable=True)
    completion_decision_at = db.Column('decisao_conclusao_em', db.DateTime(timezone=True), nullable=True)
    proposed_power_supply_model = db.Column('fonte_modelo_proposto', db.Text, nullable=True)
    proposed_power_supply_watts = db.Column('fonte_watts_propostos', db.Integer, nullable=True)
    proposed_power_supply_dual_voltage = db.Column('fonte_bivolt_proposto', db.Boolean, nullable=True)
    previous_power_supply = db.Column('fonte_antes', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)
    resulting_power_supply = db.Column('fonte_depois', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=True)

    # SQL handles row-local shape and identity. Actor eligibility, JSON element
    # semantics, approval and observation timing require future service checks.
    __table_args__ = (
        db.UniqueConstraint('id', 'id_gabinete', name='uq_attendance_id_case'),
        db.UniqueConstraint('id', 'os_id', 'id_gabinete', name='uq_attendance_id_order_case'),
        # O alvo do atendimento é exatamente um: gabinete, monitor, estação ou laboratório.
        db.CheckConstraint("(alvo_tipo = 'COMPUTER_CASE' AND id_gabinete IS NOT NULL AND id_monitor IS NULL AND id_estacao IS NULL AND id_laboratorio IS NULL) OR (alvo_tipo = 'MONITOR' AND id_monitor IS NOT NULL AND id_gabinete IS NULL AND id_estacao IS NULL AND id_laboratorio IS NULL) OR (alvo_tipo = 'WORKSTATION' AND id_estacao IS NOT NULL AND id_gabinete IS NULL AND id_monitor IS NULL AND id_laboratorio IS NULL) OR (alvo_tipo = 'LABORATORY' AND id_laboratorio IS NOT NULL AND id_gabinete IS NULL AND id_monitor IS NULL AND id_estacao IS NULL)", name='ck_attendance_exact_target'),
        # Atendimento que exige coleta ou fonte é sempre de gabinete.
        db.CheckConstraint("comportamento_exigido = 'REGISTRO' OR id_gabinete IS NOT NULL", name='ck_attendance_behavior_case'),
        # Atendimento observável guarda a configuração de referência (o "antes").
        db.CheckConstraint("comportamento_exigido <> 'OBSERVAVEL' OR configuracao_referencia_id IS NOT NULL", name='ck_attendance_observable_base'),
        db.CheckConstraint('(configuracao_referencia_id IS NULL AND coleta_origem_divergencia_id IS NULL) OR id_gabinete IS NOT NULL', name='ck_attendance_reference_case'),
        # A coleta de conclusão e a data da decisão andam juntas.
        db.CheckConstraint('(coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL) OR (coleta_conclusao_id IS NOT NULL AND decisao_conclusao_em IS NOT NULL)', name='ck_attendance_completion_pair'),
        # Atendimento aberto não tem dados de conclusão.
        db.CheckConstraint('concluido_em IS NOT NULL OR (coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL AND fonte_antes IS NULL AND fonte_depois IS NULL)', name='ck_attendance_open_fields'),
        # Atendimento concluído precisa de resultado, relato, responsável e data.
        db.CheckConstraint('concluido_em IS NULL OR (resultado_codigo IS NOT NULL AND resultado_relato IS NOT NULL AND length(trim(resultado_relato)) > 0 AND responsavel_id IS NOT NULL AND atendido_em IS NOT NULL)', name='ck_attendance_completed_fields'),
        # EVIDÊNCIA NO BANCO: observável concluído exige data da intervenção e coleta (ou decisão); fonte exige antes e depois da fonte; registro não usa coleta.
        db.CheckConstraint("concluido_em IS NULL OR CASE comportamento_exigido WHEN 'OBSERVAVEL' THEN intervencao_em IS NOT NULL AND (coleta_conclusao_id IS NOT NULL OR decisao_conclusao_em IS NOT NULL) WHEN 'FONTE' THEN fonte_modelo_proposto IS NOT NULL AND length(trim(fonte_modelo_proposto)) > 0 AND fonte_watts_propostos IS NOT NULL AND fonte_antes IS NOT NULL AND fonte_depois IS NOT NULL AND coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL WHEN 'REGISTRO' THEN coleta_conclusao_id IS NULL AND decisao_conclusao_em IS NULL ELSE FALSE END", name='ck_attendance_completed_behavior'),
        db.CheckConstraint("comportamento_exigido = 'FONTE' OR (fonte_modelo_proposto IS NULL AND fonte_watts_propostos IS NULL AND fonte_bivolt_proposto IS NULL AND fonte_antes IS NULL AND fonte_depois IS NULL)", name='ck_attendance_power_supply_scope'),
        # Potência proposta da fonte maior que zero.
        db.CheckConstraint('fonte_watts_propostos IS NULL OR fonte_watts_propostos > 0', name='ck_attendance_power_supply_watts'),
        # Campos JSON no formato certo.
        db.CheckConstraint("contexto IS NULL OR (jsonb_typeof(contexto) = 'object')", name='ck_attendance_contexto_shape').ddl_if(dialect="postgresql"),
        db.CheckConstraint("acoes IS NULL OR (jsonb_typeof(acoes) = 'array')", name='ck_attendance_acoes_shape').ddl_if(dialect="postgresql"),
        db.CheckConstraint("fonte_antes IS NULL OR (jsonb_typeof(fonte_antes) = 'object')", name='ck_attendance_fonte_antes_shape').ddl_if(dialect="postgresql"),
        db.CheckConstraint("fonte_depois IS NULL OR (jsonb_typeof(fonte_depois) = 'object')", name='ck_attendance_fonte_depois_shape').ddl_if(dialect="postgresql"),
        db.ForeignKeyConstraint(['os_id'], ['ordem_servico.id_ordem_servico'], name='fk_attendance_order'),
        db.ForeignKeyConstraint(['id_gabinete'], ['gabinete.id_gabinete'], name='fk_attendance_case'),
        db.ForeignKeyConstraint(['id_monitor'], ['monitor.id_monitor'], name='fk_attendance_monitor'),
        db.ForeignKeyConstraint(['id_estacao'], ['estacao_trabalho.id_estacao'], name='fk_attendance_workstation'),
        db.ForeignKeyConstraint(['id_laboratorio'], ['laboratorio.id_laboratorio'], name='fk_attendance_laboratory'),
        db.ForeignKeyConstraint(['responsavel_id'], ['usuario.id'], name='fk_attendance_responsible'),
        db.ForeignKeyConstraint(['configuracao_referencia_id', 'id_gabinete'], ['configuracao_gabinete.id', 'configuracao_gabinete.id_gabinete'], name='fk_attendance_reference_case'),
        db.ForeignKeyConstraint(['coleta_origem_divergencia_id', 'id_gabinete'], ['coleta.id', 'coleta.id_gabinete'], name='fk_attendance_origin_case'),
        # A coleta de conclusão precisa ser uma evidência ligada a este atendimento.
        db.ForeignKeyConstraint(['id', 'coleta_conclusao_id'], ['os_evidencia.atendimento_id', 'os_evidencia.coleta_id'], name='fk_attendance_completion_evidence', use_alter=True),
        db.ForeignKeyConstraint(['coleta_conclusao_id', 'id_gabinete', 'decisao_conclusao_em'], ['coleta.id', 'coleta.id_gabinete', 'coleta.revisao_decidida_em'], name='fk_attendance_completion_decision'),
        # Índices para buscar atendimentos por OS e por alvo.
        db.Index('ix_attendance_order', 'os_id'),
        db.Index('ix_attendance_case', 'id_gabinete'),
        db.Index('ix_attendance_monitor', 'id_monitor'),
        db.Index('ix_attendance_workstation', 'id_estacao'),
        db.Index('ix_attendance_laboratory', 'id_laboratorio'),
    )

    # All navigation is read-only. Future services stage explicit scalar IDs;
    # loading a relationship must never null or rewrite retained history.
    service_order = db.relationship("ServiceOrder", foreign_keys=[service_order_id], viewonly=True)
    computer_case = db.relationship("ComputerCase", foreign_keys=[computer_case_id], viewonly=True)
    monitor = db.relationship("Monitor", foreign_keys=[monitor_id], viewonly=True)
    workstation = db.relationship("Workstation", foreign_keys=[workstation_id], viewonly=True)
    laboratory = db.relationship("Laboratory", foreign_keys=[laboratory_id], viewonly=True)
    responsible_technician = db.relationship("Usuario", foreign_keys=[responsible_technician_id], viewonly=True)
    reference_configuration = db.relationship("CaseConfiguration", viewonly=True,
        primaryjoin="and_(ServiceOrderAttendance.reference_configuration_id == CaseConfiguration.id, ServiceOrderAttendance.computer_case_id == CaseConfiguration.computer_case_id)",
        foreign_keys=[reference_configuration_id, computer_case_id])
    divergence_source_collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(ServiceOrderAttendance.divergence_source_collection_id == Collection.id, ServiceOrderAttendance.computer_case_id == Collection.computer_case_id)",
        foreign_keys=[divergence_source_collection_id, computer_case_id])
    completion_collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(ServiceOrderAttendance.completion_collection_id == Collection.id, ServiceOrderAttendance.computer_case_id == Collection.computer_case_id, ServiceOrderAttendance.completion_decision_at == Collection.review_decided_at)",
        foreign_keys=[completion_collection_id, computer_case_id, completion_decision_at])
    completion_evidence = db.relationship("ServiceOrderEvidence", viewonly=True, uselist=False,
        primaryjoin="and_(ServiceOrderAttendance.id == ServiceOrderEvidence.attendance_id, ServiceOrderAttendance.completion_collection_id == ServiceOrderEvidence.collection_id)",
        foreign_keys=[id, completion_collection_id])
    evidences = db.relationship("ServiceOrderEvidence", viewonly=True,
        primaryjoin="and_(ServiceOrderAttendance.id == ServiceOrderEvidence.attendance_id, ServiceOrderAttendance.computer_case_id == ServiceOrderEvidence.computer_case_id)",
        foreign_keys="[ServiceOrderEvidence.attendance_id, ServiceOrderEvidence.computer_case_id]")
