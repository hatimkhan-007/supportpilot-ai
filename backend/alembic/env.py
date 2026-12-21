"""Alembic environment: wires migrations to the application's models and settings."""

from alembic import context
from sqlalchemy import create_engine, pool

from app import models  # noqa: F401  (registers every model on Base.metadata)
from app.core.config import get_settings
from app.database.session import Base

config = context.config
target_metadata = Base.metadata


def _database_url() -> str:
    return get_settings().database_url


def _configure(connection=None, url: str | None = None) -> None:
    is_sqlite = (url or str(connection.engine.url)).startswith("sqlite")
    context.configure(
        connection=connection,
        url=url,
        target_metadata=target_metadata,
        literal_binds=connection is None,
        compare_type=True,
        # SQLite cannot ALTER most things in place; batch mode recreates tables safely.
        render_as_batch=is_sqlite,
    )


def run_migrations_offline() -> None:
    _configure(url=_database_url())
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # Allow callers (app start-up, tests) to hand in an existing connection.
    connection = config.attributes.get("connection")
    if connection is not None:
        _configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(_database_url(), poolclass=pool.NullPool)
    with engine.connect() as conn:
        _configure(connection=conn)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
