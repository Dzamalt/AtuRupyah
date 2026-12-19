"""Application settings, read from environment variables (or a local .env file)."""
import logging
import os
import secrets
from datetime import timedelta

log = logging.getLogger(__name__)


def _database_uri() -> str:
    uri = os.getenv("DB_URI") or os.getenv("DATABASE_URL")
    if not uri:
        # Local development fallback so the app runs without any setup.
        return "sqlite:///aturupyah.db"
    # Render/Heroku hand out "postgres://", which SQLAlchemy 2 no longer accepts.
    if uri.startswith("postgres://"):
        uri = "postgresql://" + uri[len("postgres://"):]
    return uri


def _engine_options() -> dict:
    options = {"pool_pre_ping": True}
    if _database_uri().startswith("postgresql"):
        # Give up after 10 seconds instead of hanging forever when the
        # database can't be reached, so the logs show what went wrong.
        options["connect_args"] = {"connect_timeout": 10}
    return options


def _secret(name: str) -> str:
    value = os.getenv(name)
    if value:
        return value
    log.warning(
        "%s is not set; using a random value. Logins will reset whenever the "
        "server restarts. Set %s in your environment for production.", name, name
    )
    return secrets.token_hex(32)


def load_config() -> dict:
    return {
        "SECRET_KEY": _secret("SECRET_KEY"),
        "JWT_SECRET_KEY": _secret("JWT_SECRET_KEY"),
        "SQLALCHEMY_DATABASE_URI": _database_uri(),
        "SQLALCHEMY_ENGINE_OPTIONS": _engine_options(),
        "JWT_ACCESS_TOKEN_EXPIRES": timedelta(
            hours=int(os.getenv("JWT_EXPIRES_HOURS", "12"))
        ),
        "CORS_ORIGINS": os.getenv("CORS_ORIGINS", "*"),
    }
