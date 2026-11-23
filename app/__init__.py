from flask import Flask

from app.config import PROJECT_ENV_FILE, get_config
from app.controllers import register_controllers
from app.commands import register_commands
from app.extensions import csrf, db, login_manager, migrate
from app.security.oidc_access_log import protect_oidc_access_log


def create_app(config_name: str | None = None, *, env_file=PROJECT_ENV_FILE) -> Flask:
    """Create and configure the Flask application."""
    configuration = get_config(config_name, env_file=env_file)
    app = Flask(__name__)
    app.config.from_object(configuration)
    protect_oidc_access_log()
    if configuration.ENV == "development":
        app.logger.warning(
            "ATENCAO: VITTAL iniciado em modo de DESENVOLVIMENTO (FLASK_ENV=development): chave secreta "
            "de desenvolvimento permitida e cookies sem Secure. Em instalacao real defina FLASK_ENV=production, "
            "uma SECRET_KEY propria e HTTPS (ver docs/configuracao.md).")

    from app.domain import models  # noqa: F401

    csrf.init_app(app)
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Faca login para acessar esta area."
    login_manager.login_message_category = "warning"

    register_controllers(app)
    register_commands(app)

    return app


@login_manager.user_loader
def load_user(user_id: str):
    from app.repositories.usuario_repository import UsuarioRepository

    if not user_id.isdigit():
        return None

    usuario = UsuarioRepository().buscar_por_id(int(user_id))
    if usuario is None or not usuario.ativo:
        return None

    return usuario
