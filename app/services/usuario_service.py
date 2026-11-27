from collections.abc import Mapping
from flask import current_app
from sqlalchemy.exc import IntegrityError

from app.domain.enums import PerfilUsuario
from app.domain.field_limits import EMAIL_MAX, USER_NAME_MAX
from app.domain.institutional_email import LEGACY_ACCOUNT_DOMAIN, normalize_email
from app.domain.models import Usuario
from app.repositories.access_request_repository import is_email_uniqueness_conflict
from app.repositories.usuario_repository import UsuarioRepository
from app.security.permissions import garantir_pode_criar_usuario, perfis_criaveis_por
from app.services.auth_service import AuthService
from app.services.service_authorization import require_actor


class UsuarioService:
    """Casos de uso de gestao administrativa de usuarios persistidos."""

    ATIVIDADE_INVALIDA = "Informe um valor de atividade válido (verdadeiro ou falso). A situação não foi alterada."
    PERMISSAO_INVALIDA = "Informe um valor de permissão válido (verdadeiro ou falso). A permissão não foi alterada."
    ULTIMO_COORDENADOR_PERFIL = (
        "Este é o último coordenador ativo. Cadastre ou ative outro coordenador antes de mudar o perfil deste usuário."
    )
    ULTIMO_COORDENADOR_STATUS = (
        "Este é o último coordenador ativo. Cadastre ou ative outro coordenador antes de desativar este usuário."
    )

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
        duplicate_email_message = "Ja existe usuario cadastrado com este email."
        if self.usuario_repository.buscar_por_email(usuario.email) is not None:
            raise ValueError(duplicate_email_message)

        try:
            return self.usuario_repository.salvar(usuario)
        except IntegrityError as error:
            # The repository has rolled back the failed commit.
            if is_email_uniqueness_conflict(error, "usuario", "ix_usuario_email"):
                raise ValueError(duplicate_email_message) from None
            raise

    def atualizar_usuario(self, usuario: Usuario, dados: Mapping[str, object], ator: Usuario | None = None) -> Usuario:
        """Atualiza dados administrativos sem alterar senha ou autenticacao."""
        self._exigir_coordenador(ator)
        nome = self._validar_nome(dados.get("nome", ""))
        email = self._normalizar_email(str(dados.get("email", "")))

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
        novo_perfil = self._normalizar_perfil(perfil)
        if novo_perfil != PerfilUsuario.COORDENADOR:
            self._proteger_ultimo_coordenador(usuario, ator, self.ULTIMO_COORDENADOR_PERFIL)
        usuario.perfil = novo_perfil
        return self.usuario_repository.commit(usuario)

    def alterar_status_usuario(self, usuario: Usuario, ativo: bool, ator: Usuario | None = None) -> Usuario:
        ator = self._exigir_coordenador(ator)
        if not isinstance(ativo, bool):
            raise ValueError(self.ATIVIDADE_INVALIDA)
        if ator.id == usuario.id and not ativo:
            raise ValueError("Você não pode desativar o próprio usuário.")
        if not ativo:
            self._proteger_ultimo_coordenador(usuario, ator, self.ULTIMO_COORDENADOR_STATUS)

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

    def _proteger_ultimo_coordenador(self, usuario: Usuario, ator, mensagem: str) -> None:
        """Recusa a mudanca que deixaria o sistema sem coordenador ativo.

        So interessa quando o alvo e hoje um coordenador ativo. Todos os
        coordenadores sao travados em ordem de id antes da contagem: duas
        mudancas simultaneas (uma em cada coordenador) se serializam e a segunda
        enxerga o estado ja gravado pela primeira.
        """
        if usuario.perfil != PerfilUsuario.COORDENADOR or not usuario.ativo:
            return
        coordenadores = self.usuario_repository.lock_coordenadores()
        # O ator pode ter perdido o acesso enquanto esperava a trava.
        self._exigir_coordenador(ator)
        if usuario.perfil != PerfilUsuario.COORDENADOR or not usuario.ativo:
            return
        if not any(item.ativo and item.id != usuario.id for item in coordenadores):
            raise ValueError(mensagem)

    @staticmethod
    def _exigir_coordenador(ator) -> Usuario:
        """Gestao de usuarios e do painel: coordenador ativo e persistido."""
        return require_actor(ator, (PerfilUsuario.COORDENADOR,))

    @staticmethod
    def perfis_criaveis_por(usuario) -> tuple[PerfilUsuario, ...]:
        return perfis_criaveis_por(usuario)

    def _construir_usuario(self, dados: Mapping[str, object], perfil: PerfilUsuario) -> Usuario:
        nome = self._validar_nome(dados.get("nome", ""))
        email = self._normalizar_email(str(dados.get("email", "")))
        senha = str(dados.get("senha", ""))

        self._validar_senha(senha)

        return Usuario(
            nome=nome,
            email=email,
            senha_hash=self.auth_service.gerar_hash_senha(senha),
            perfil=perfil,
        )

    @staticmethod
    def _validar_nome(valor: object) -> str:
        nome = str(valor).strip()
        if not nome:
            raise ValueError("Nome: campo obrigatório.")
        if "\x00" in nome or any(0xD800 <= ord(char) <= 0xDFFF for char in nome):
            raise ValueError("Nome: contém caracteres inválidos.")
        if len(nome) > USER_NAME_MAX:
            raise ValueError(f"Nome: no máximo {USER_NAME_MAX} caracteres (informado: {len(nome)}).")
        return nome

    @staticmethod
    def _normalizar_email(email: str) -> str:
        email_normalizado = email.strip().lower()
        if len(email_normalizado) > EMAIL_MAX:
            raise ValueError(f"E-mail: no máximo {EMAIL_MAX} caracteres (informado: {len(email_normalizado)}).")
        domains = current_app.config["ACCESS_REQUEST_EMAIL_DOMAINS"] | {LEGACY_ACCOUNT_DOMAIN}
        try:
            return normalize_email(email, domains)
        except ValueError:
            raise ValueError("Email institucional invalido.") from None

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
