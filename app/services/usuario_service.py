import re
from collections.abc import Mapping

from app.domain.enums import PerfilUsuario
from app.domain.models import Usuario
from app.repositories.usuario_repository import UsuarioRepository
from app.security.permissions import garantir_pode_criar_usuario, perfis_criaveis_por
from app.services.auth_service import AuthService
from app.services.service_authorization import require_actor


EMAIL_INSTITUCIONAL_RE = re.compile(r"^[A-Z0-9._%+-]+@ifrs\.edu\.br$", re.IGNORECASE)


class UsuarioService:
    """Casos de uso de gestao administrativa de usuarios persistidos."""

    ATIVIDADE_INVALIDA = "Informe um valor de atividade válido (verdadeiro ou falso). A situação não foi alterada."
    PERMISSAO_INVALIDA = "Informe um valor de permissão válido (verdadeiro ou falso). A permissão não foi alterada."

    def __init__(
        self,
        usuario_repository: UsuarioRepository | None = None,
        auth_service: AuthService | None = None,
    ) -> None:
        self.usuario_repository = usuario_repository or UsuarioRepository()
        self.auth_service = auth_service or AuthService(self.usuario_repository)

    def cadastrar_usuario(self, dados: Mapping[str, object], ator: Usuario | None = None) -> Usuario:
        # Caminho comum: coordenador ativo e persistido. A omissao do ator nao
        # concede acesso; o provisionamento por CLI usa o metodo explicito abaixo.
        ator = require_actor(ator, (PerfilUsuario.COORDENADOR,))
        perfil = self._normalizar_perfil(dados.get("perfil", ""))
        garantir_pode_criar_usuario(ator, perfil)
        return self._criar_usuario(dados, perfil)

    def provisionar_usuario_administrativo(self, dados: Mapping[str, object]) -> Usuario:
        """Caminho confiavel dos comandos CLI `auth criar-usuario` e
        `auth criar-coordenador-inicial` (inclui o primeiro coordenador).

        Nao deve ser chamado por rotas nem por codigo comum: o ator vem do
        acesso ao terminal do servidor, nao de um usuario autenticado.
        """
        return self._criar_usuario(dados, self._normalizar_perfil(dados.get("perfil", "")))

    def _criar_usuario(self, dados: Mapping[str, object], perfil: PerfilUsuario) -> Usuario:
        usuario = self._construir_usuario(dados, perfil)
        if self.usuario_repository.buscar_por_email(usuario.email) is not None:
            raise ValueError("Ja existe usuario cadastrado com este email.")

        return self.usuario_repository.salvar(usuario)

    def atualizar_usuario(self, usuario: Usuario, dados: Mapping[str, object], ator: Usuario | None = None) -> Usuario:
        """Atualiza dados administrativos sem alterar senha ou autenticacao."""
        self._exigir_coordenador(ator)
        nome = str(dados.get("nome", "")).strip()
        email = self._normalizar_email(str(dados.get("email", "")))

        if not nome:
            raise ValueError("Nome nao pode ser vazio.")

        existente = self.usuario_repository.buscar_por_email(email)
        if existente is not None and existente.id != usuario.id:
            raise ValueError("Ja existe usuario cadastrado com este email.")

        usuario.nome = nome
        usuario.email = email
        return self.usuario_repository.commit(usuario)

    def alterar_perfil(
        self, usuario: Usuario, perfil: PerfilUsuario | str, ator: Usuario | None = None,
    ) -> Usuario:
        self._exigir_coordenador(ator)
        usuario.perfil = self._normalizar_perfil(perfil)
        return self.usuario_repository.commit(usuario)

    def alterar_status_usuario(self, usuario: Usuario, ativo: bool, ator: Usuario | None = None) -> Usuario:
        ator = self._exigir_coordenador(ator)
        if not isinstance(ativo, bool):
            raise ValueError(self.ATIVIDADE_INVALIDA)
        if ator.id == usuario.id and not ativo:
            raise ValueError("You cannot deactivate your own user.")

        usuario.ativo = ativo
        return self.usuario_repository.commit(usuario)

    def definir_permissao_dashboard(
        self, usuario: Usuario, permitido: bool, ator: Usuario | None = None,
    ) -> Usuario:
        self._exigir_coordenador(ator)
        if not isinstance(permitido, bool):
            raise ValueError(self.PERMISSAO_INVALIDA)
        usuario.pode_visualizar_dashboard = permitido
        return self.usuario_repository.commit(usuario)

    def listar_usuarios(self, filtros: dict | None = None) -> list[Usuario]:
        return self.usuario_repository.listar(filtros)

    def buscar_usuario(self, usuario_id: int) -> Usuario:
        usuario = self.usuario_repository.buscar_por_id(usuario_id)
        if usuario is None:
            raise LookupError("Usuario nao encontrado.")

        return usuario

    @staticmethod
    def _exigir_coordenador(ator) -> Usuario:
        """Gestao de usuarios e do painel: coordenador ativo e persistido."""
        return require_actor(ator, (PerfilUsuario.COORDENADOR,))

    @staticmethod
    def perfis_criaveis_por(usuario) -> tuple[PerfilUsuario, ...]:
        return perfis_criaveis_por(usuario)

    def _construir_usuario(self, dados: Mapping[str, object], perfil: PerfilUsuario) -> Usuario:
        nome = str(dados.get("nome", "")).strip()
        email = self._normalizar_email(str(dados.get("email", "")))
        senha = str(dados.get("senha", ""))

        if not nome:
            raise ValueError("Nome nao pode ser vazio.")

        self._validar_senha(senha)

        return Usuario(
            nome=nome,
            email=email,
            senha_hash=self.auth_service.gerar_hash_senha(senha),
            perfil=perfil,
        )

    @staticmethod
    def _normalizar_email(email: str) -> str:
        email_normalizado = email.strip().lower()
        if not EMAIL_INSTITUCIONAL_RE.match(email_normalizado):
            raise ValueError("Email institucional invalido.")

        return email_normalizado

    @staticmethod
    def _normalizar_perfil(perfil: PerfilUsuario | str) -> PerfilUsuario:
        if isinstance(perfil, PerfilUsuario):
            return perfil

        try:
            return PerfilUsuario[str(perfil).upper()]
        except KeyError as exc:
            raise ValueError("Perfil de usuario invalido.") from exc

    @staticmethod
    def _validar_senha(senha: str) -> None:
        if not senha or len(senha) < 8:
            raise ValueError("Senha deve ter pelo menos 8 caracteres.")
