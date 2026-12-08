from datetime import datetime, timezone

from app.domain.enums import PerfilUsuario
from app.extensions import db


# TABELA usuario: nome, e-mail, perfil, se está ativo e permissão de dashboard.
class Usuario(db.Model):
    __tablename__ = "usuario"
    # Uma conta Google só pode estar ligada a um usuário.
    __table_args__ = (db.UniqueConstraint("google_subject", name="uq_usuario_google_subject"),)

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    senha_hash = db.Column(db.String(255), nullable=False)
    google_subject = db.Column(db.String(255))
    perfil = db.Column(
        db.Enum(PerfilUsuario, name="perfil_usuario", native_enum=False, length=20),
        nullable=False,
    )
    pode_visualizar_dashboard = db.Column(db.Boolean, nullable=False, default=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Para o Flask-Login: todo usuário carregado da sessão conta como logado.
    @property
    def is_authenticated(self) -> bool:
        return True

    # Para o Flask-Login: usuário desativado não entra.
    @property
    def is_active(self) -> bool:
        return self.ativo

    # Para o Flask-Login: nunca é anônimo.
    @property
    def is_anonymous(self) -> bool:
        return False

    # Para o Flask-Login: id do usuário na sessão.
    def get_id(self) -> str:
        return str(self.id)

    def __repr__(self) -> str:
        return f"<Usuario id={self.id!r} email={self.email!r} perfil={self.perfil.value!r}>"
