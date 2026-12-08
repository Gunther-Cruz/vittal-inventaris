from sqlalchemy import select, update

from app.domain.enums import PerfilUsuario
from app.domain.models import Usuario
from app.extensions import db


# ACESSO AO BANCO: usuários.
class UsuarioRepository:
    """Acesso persistente a usuarios do sistema."""

    def buscar_por_id(self, usuario_id: int) -> Usuario | None:
        return db.session.get(Usuario, usuario_id)

    # Relê o usuário do banco (perfil e situação atuais), usado na conferência de permissão.
    def find_current_by_id(self, user_id: int) -> Usuario | None:
        """Refresh persisted authorization state without committing caller work."""
        return db.session.get(Usuario, user_id, populate_existing=True)

    # Trava os coordenadores (garante que sempre sobra um coordenador ativo).
    def lock_coordenadores(self) -> list[Usuario]:
        """Trava todos os coordenadores (ativos ou nao) em ordem de id, com estado atual."""
        return list(db.session.execute(
            select(Usuario).where(Usuario.perfil == PerfilUsuario.COORDENADOR)
            .order_by(Usuario.id).with_for_update()
            .execution_options(populate_existing=True),
        ).scalars())

    # Busca pelo e-mail (login).
    def buscar_por_email(self, email: str) -> Usuario | None:
        return Usuario.query.filter_by(email=email.strip().lower()).first()

    # Busca pela conta Google.
    def find_by_google_subject(self, subject: str) -> Usuario | None:
        return db.session.execute(
            select(Usuario).where(Usuario.google_subject == subject)
            .execution_options(populate_existing=True),
        ).scalar_one_or_none()

    # Liga a conta Google ao usuário.
    def link_google_subject(self, user: Usuario, subject: str) -> bool:
        # Reconfirm the local prerequisites as part of the write. The unique
        # constraint, rather than a preflight lookup, guards different users.
        result = db.session.execute(update(Usuario).where(
            Usuario.id == user.id,
            Usuario.ativo.is_(True),
            Usuario.google_subject.is_(None),
            Usuario.email == user.email,
            Usuario.senha_hash == user.senha_hash,
        ).values(google_subject=subject).execution_options(synchronize_session=False))
        linked = result.rowcount == 1
        self.commit()
        return linked

    # Lista com filtros.
    def listar(self, filtros: dict | None = None) -> list[Usuario]:
        query = Usuario.query.order_by(Usuario.nome.asc())
        filtros = filtros or {}

        perfil = filtros.get("perfil")
        if perfil:
            query = query.filter_by(perfil=perfil)

        ativo = filtros.get("ativo")
        if ativo is not None:
            query = query.filter_by(ativo=ativo)

        return list(query.all())

    def salvar(self, usuario: Usuario) -> Usuario:
        db.session.add(usuario)
        return self.commit(usuario)

    def commit(self, usuario: Usuario | None = None):
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        return usuario
