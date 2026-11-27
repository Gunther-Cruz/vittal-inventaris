"""Read a fresh configuration snapshot and validate it before Flask extensions."""

import os
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.config.google_oidc import valid_callback_uri, valid_hosted_domain
from app.domain.institutional_email import (
    DEFAULT_ACCESS_REQUEST_DOMAINS, DEFAULT_PUBLIC_TICKET_DOMAINS, valid_email_domain,
)


PROJECT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
LOCAL_DATABASE_URL = "postgresql://vittal:vittal_dev_password@localhost:5432/vittal_inventaris"
MINIMUM_SECRET_LENGTH = 32
EXAMPLE_SECRET_KEYS = frozenset({
    "dev-secret-key", "change-me-in-local-env", "change-me", "changeme",
    "your-secret-key", "replace-with-a-secure-secret-key", "change-this-to-a-random-secret-key",
})


class ConfigurationError(ValueError):
    """An actionable configuration error whose message never contains values."""


def read_environment(env_file: Path | str | None = PROJECT_ENV_FILE) -> dict[str, str]:
    """Process values win over the fixed project file, including empty values.

    Do not populate os.environ here: doing so would make a previous factory's
    dotenv values masquerade as process overrides in subsequent instances.
    Values in this file are literal; no nested ${VARIABLE} interpolation.
    """
    try:
        file_values = dotenv_values(env_file, interpolate=False) if env_file is not None else {}
    except OSError:
        raise ConfigurationError("Cannot read the project .env file.") from None
    return {**{name: value or "" for name, value in file_values.items()}, **os.environ}


def env_bool(name: str, default: bool, values: Mapping[str, str] | None = None) -> bool:
    """Use canonical tokens also understood identically by Flask CLI.

    Flask treats 'off' and whitespace-padded 'false' as true. Reject ambiguous
    spellings rather than reinterpret them differently in this application.
    """
    value = (os.environ if values is None else values).get(name)
    if value is None:
        return default
    normalized = value.lower()
    if normalized in {"1", "true"}:
        return True
    if normalized in {"0", "false"}:
        return False
    raise ConfigurationError(f"{name} must be true, false, 1, or 0.")


class Config:
    SECRET_KEY = None
    DATABASE_URL = None
    SQLALCHEMY_DATABASE_URI = None
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False
    DEBUG = False
    TESTING = False
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    GOOGLE_OIDC_ENABLED = False


class DevelopmentConfig(Config):
    ENV = "development"
    DEBUG = True
    SECRET_KEY = "dev-secret-key"
    DATABASE_URL = LOCAL_DATABASE_URL


class TestingConfig(Config):
    ENV = "testing"
    TESTING = True
    SECRET_KEY = "test-only-secret-key"
    DATABASE_URL = "sqlite:///:memory:"


class ProductionConfig(Config):
    ENV = "production"
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


def get_config(
    config_name: str | None = None, *, env_file: Path | str | None = PROJECT_ENV_FILE,
) -> Config:
    """Build an instance, not import-time environment-dependent class attributes."""
    values = read_environment(env_file)
    selected = config_name if config_name is not None else values.get("FLASK_ENV", "development")
    configurations = {
        "development": DevelopmentConfig, "testing": TestingConfig, "production": ProductionConfig,
    }
    if not isinstance(selected, str) or selected not in configurations:
        raise ConfigurationError("FLASK_ENV must be development, testing, or production.")
    config = configurations[selected]()
    key = values.get("SECRET_KEY", "")
    if selected == "production":
        if not key or not key.strip():
            raise ConfigurationError("SECRET_KEY is required in production.")
        if key.strip().lower() in EXAMPLE_SECRET_KEYS:
            raise ConfigurationError("SECRET_KEY must not be a documented example key.")
        if len(key.strip()) < MINIMUM_SECRET_LENGTH:
            raise ConfigurationError("SECRET_KEY must contain at least 32 characters in production.")
        if key != key.strip():
            raise ConfigurationError("SECRET_KEY must not have surrounding whitespace in production.")
    config.SECRET_KEY = key or config.SECRET_KEY

    debug = env_bool("FLASK_DEBUG", config.DEBUG, values)
    config.DEBUG = debug if selected != "testing" else False
    for name in ("SESSION_COOKIE_SECURE", "REMEMBER_COOKIE_SECURE"):
        setattr(config, name, env_bool(name, getattr(config, name), values))
    if selected == "production":
        if debug:
            raise ConfigurationError("FLASK_DEBUG must be disabled in production.")
        if not config.SESSION_COOKIE_SECURE or not config.REMEMBER_COOKIE_SECURE:
            raise ConfigurationError("Session and remember cookies must use Secure in production.")
    for name in ("SESSION_COOKIE_SAMESITE", "REMEMBER_COOKIE_SAMESITE"):
        value = values.get(name, getattr(config, name))
        if value not in {"Lax", "Strict"}:
            raise ConfigurationError(f"{name} must be Lax or Strict.")
        setattr(config, name, value)

    name = "TEST_DATABASE_URL" if selected == "testing" else "DATABASE_URL"
    database_url = values.get(name, config.DATABASE_URL)
    if not database_url:
        raise ConfigurationError(f"{name} is required for this environment.")
    try:
        parsed_url = make_url(database_url)
    except (ArgumentError, ValueError):
        raise ConfigurationError(f"{name} must be a valid SQLAlchemy database URL.") from None
    if parsed_url.drivername not in {"postgresql", "postgresql+psycopg2", "sqlite", "sqlite+pysqlite"}:
        raise ConfigurationError(f"{name} must use the configured PostgreSQL or SQLite driver.")
    config.DATABASE_URL = database_url
    config.SQLALCHEMY_DATABASE_URI = database_url
    config.ACCESS_REQUEST_EMAIL_DOMAINS = read_email_domains(
        values, "ACCESS_REQUEST_EMAIL_DOMAINS", DEFAULT_ACCESS_REQUEST_DOMAINS,
    )
    config.PUBLIC_TICKET_EMAIL_DOMAINS = read_email_domains(
        values, "PUBLIC_TICKET_EMAIL_DOMAINS", DEFAULT_PUBLIC_TICKET_DOMAINS,
    )
    configure_google_oidc(config, values)
    return config


def read_email_domains(values: Mapping[str, str], name: str, default: frozenset[str]) -> frozenset[str]:
    if name not in values:
        return default
    domains = frozenset(domain.strip().lower() for domain in values[name].split(","))
    if not all(valid_email_domain(domain) for domain in domains):
        raise ConfigurationError(f"{name} must be a comma-separated list of exact domains.")
    return domains


def configure_google_oidc(config: Config, values: Mapping[str, str]) -> None:
    config.GOOGLE_OIDC_ENABLED = env_bool("GOOGLE_OIDC_ENABLED", False, values)
    if not config.GOOGLE_OIDC_ENABLED:
        return

    for name in ("GOOGLE_OIDC_CLIENT_ID", "GOOGLE_OIDC_CLIENT_SECRET", "GOOGLE_OIDC_REDIRECT_URI"):
        value = values.get(name, "")
        if not value or any(character.isspace() for character in value):
            raise ConfigurationError(f"{name} is required when Google OIDC is enabled.")
        setattr(config, name, value)
    domains = frozenset(
        domain.strip().lower() for domain in values.get("GOOGLE_OIDC_HOSTED_DOMAINS", "").split(",")
    )
    if not all(valid_hosted_domain(domain) for domain in domains):
        raise ConfigurationError("GOOGLE_OIDC_HOSTED_DOMAINS must list exact institutional domains.")
    config.GOOGLE_OIDC_HOSTED_DOMAINS = domains
    if not valid_callback_uri(config.GOOGLE_OIDC_REDIRECT_URI, production=config.ENV == "production"):
        raise ConfigurationError(
            "GOOGLE_OIDC_REDIRECT_URI must target /auth/google/callback over HTTPS "
            "(HTTP loopback only outside production)."
        )
    if config.SESSION_COOKIE_SAMESITE != "Lax":
        raise ConfigurationError("Google OIDC requires SESSION_COOKIE_SAMESITE=Lax for the browser callback.")
    if config.DEBUG:
        raise ConfigurationError("Set FLASK_DEBUG=0 before enabling Google OIDC.")
    key = config.SECRET_KEY.strip()
    if (
        len(key) < MINIMUM_SECRET_LENGTH or key != config.SECRET_KEY
        or key.lower() in EXAMPLE_SECRET_KEYS
    ):
        raise ConfigurationError("Google OIDC requires a private SECRET_KEY of at least 32 characters.")
    config.SQLALCHEMY_ENGINE_OPTIONS = {"hide_parameters": True}
