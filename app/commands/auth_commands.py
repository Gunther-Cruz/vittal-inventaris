import click
from flask import current_app
from flask.cli import AppGroup

from app.domain.enums import PerfilUsuario
from app.repositories.usuario_repository import UsuarioRepository
from app.services.auth_service import AuthService
from app.services.google_auth_service import GoogleAuthService
from app.services.usuario_service import UsuarioService

auth_cli = AppGroup("auth")
COORDENADOR_INICIAL_NOME = "Coordenador Inicial"
COORDENADOR_INICIAL_EMAIL = "coordenador.inicial@ifrs.edu.br"
COORDENADOR_INICIAL_SENHA_ENV = "VITTAL_COORDENADOR_INICIAL_SENHA"


@auth_cli.command("purge-expired-google-attempts")
def purge_expired_google_attempts() -> None:
    """Remove tentativas Google expiradas, inclusive com a integracao desligada."""
    removed = GoogleAuthService().purge_expired()
    click.echo(f"Tentativas Google expiradas removidas: {removed}")


@auth_cli.command("criar-usuario")
@click.option("--nome", prompt=True, help="Nome do usuario.")
@click.option("--email", prompt=True, help="Email institucional do usuario.")
@click.option(
    "--perfil",
    prompt=True,
    type=click.Choice([perfil.value for perfil in PerfilUsuario], case_sensitive=False),
    help="Perfil persistido do usuario.",
)
@click.option(
    "--senha",
    prompt=True,
    hide_input=True,
    confirmation_prompt=True,
    help="Senha inicial do usuario.",
)
def criar_usuario(nome: str, email: str, perfil: str, senha: str) -> None:
    """Cria um usuario persistido para acesso autenticado ao VITTAL."""
    usuario_service = UsuarioService()

    try:
        usuario = usuario_service.provisionar_usuario_administrativo(
            {
                "nome": nome,
                "email": email,
                "senha": senha,
                "perfil": perfil,
            }
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Usuario criado com sucesso: {usuario.email} ({usuario.perfil.value})")


@auth_cli.command("criar-coordenador-inicial")
@click.option(
    "--senha",
    default=None,
    envvar=COORDENADOR_INICIAL_SENHA_ENV,
    help="Senha do coordenador inicial. Informe-a aqui, no prompt ou pela variavel "
         f"{COORDENADOR_INICIAL_SENHA_ENV}; nao ha senha padrao.",
)
def criar_coordenador_inicial(senha: str | None) -> None:
    """Cria o primeiro coordenador de desenvolvimento de forma idempotente.

    A credencial e sempre fornecida por quem executa o comando; nenhuma senha
    fica no codigo. Em producao o comando e recusado: use `criar-usuario`.
    """
    if current_app.config.get("ENV") == "production":
        raise click.ClickException(
            "Em producao nao se cria o coordenador inicial por este comando. "
            "Use `flask auth criar-usuario` com um perfil e uma senha definidos pelo responsavel."
        )
    if senha is None:
        # Asked only after the production refusal above, never before it.
        senha = click.prompt("Senha do coordenador inicial", hide_input=True, confirmation_prompt=True)
    usuario_repository = UsuarioRepository()
    existente = usuario_repository.buscar_por_email(COORDENADOR_INICIAL_EMAIL)

    if existente is not None:
        if existente.perfil != PerfilUsuario.COORDENADOR:
            raise click.ClickException("Email inicial ja existe com perfil diferente de COORDENADOR.")

        click.echo(f"Coordenador inicial ja existe: {existente.email}")
        return

    usuario = UsuarioService(
        usuario_repository=usuario_repository,
        auth_service=AuthService(usuario_repository),
    ).provisionar_usuario_administrativo(
        {
            "nome": COORDENADOR_INICIAL_NOME,
            "email": COORDENADOR_INICIAL_EMAIL,
            "senha": senha,
            "perfil": PerfilUsuario.COORDENADOR,
        }
    )
    click.echo(f"Coordenador inicial criado: {usuario.email}")
