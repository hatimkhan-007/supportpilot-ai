"""Programmatic Alembic helpers used at application start-up and in tests."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Connection

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _alembic_config(connection: Connection | None = None) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    if connection is not None:
        config.attributes["connection"] = connection
    return config


def run_migrations(connection: Connection | None = None, revision: str = "head") -> None:
    """Apply pending migrations up to ``revision`` (default: latest)."""
    command.upgrade(_alembic_config(connection), revision)
