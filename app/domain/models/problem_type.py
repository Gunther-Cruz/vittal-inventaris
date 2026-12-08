from app.domain.enums import ProblemScope, ServiceBehavior
from sqlalchemy.dialects.postgresql import JSONB
from app.extensions import db


# TABELA tipo_problema: catálogo de serviços de manutenção (escopo, comportamento e ações permitidas).
class ProblemType(db.Model):
    """Technical maintenance classification used by future triage and service orders."""

    __tablename__ = "tipo_problema"
    __table_args__ = (
        # Escopos possíveis: laboratório, estação, gabinete ou monitor.
        db.CheckConstraint("escopo IN ('LABORATORY','WORKSTATION','COMPUTER_CASE','MONITOR')", name='ck_service_scope'),
        # Serviço que exige coleta ou fonte só vale para gabinete.
        db.CheckConstraint("comportamento = 'REGISTRO' OR escopo = 'COMPUTER_CASE'", name='ck_service_behavior_scope'),
        # Ações permitidas guardadas como lista JSON.
        db.CheckConstraint("jsonb_typeof(acoes_permitidas) = 'array'", name='ck_service_actions_array').ddl_if(dialect='postgresql'),
    )
    behavior = db.Column('comportamento', db.Enum(ServiceBehavior, native_enum=False, create_constraint=True,
        validate_strings=True, length=16, name='ck_service_behavior', values_callable=lambda e: [v.value for v in e]), nullable=False)
    allowed_actions = db.Column('acoes_permitidas', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), 'sqlite'), nullable=False)

    id = db.Column("id_tipo_problema", db.Integer, primary_key=True)
    code = db.Column("codigo", db.Integer, nullable=False, unique=True, index=True)
    name = db.Column("nome", db.String(160), nullable=False)
    description = db.Column("descricao", db.Text, nullable=True)
    scope = db.Column(
        "escopo",
        db.Enum(ProblemScope, name="escopo_tipo_problema", native_enum=False, length=40),
        nullable=False,
        index=True,
    )
    active = db.Column("ativo", db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column("criado_em", db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    updated_at = db.Column(
        "atualizado_em",
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
        onupdate=db.func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<ProblemType id={self.id!r} code={self.code!r} "
            f"scope={self.scope!r} active={self.active!r}>"
        )
