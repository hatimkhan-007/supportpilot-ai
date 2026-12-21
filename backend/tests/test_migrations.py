import sqlite3

from sqlalchemy import create_engine

from app.database.migrate import run_migrations

LEGACY_SCHEMA = """
CREATE TABLE users (id VARCHAR(36) NOT NULL, firebase_uid VARCHAR(128) NOT NULL,
  email VARCHAR(255) NOT NULL, full_name VARCHAR(150), is_active BOOLEAN NOT NULL,
  created_at DATETIME NOT NULL, PRIMARY KEY (id));
CREATE UNIQUE INDEX ix_users_firebase_uid ON users (firebase_uid);
CREATE UNIQUE INDEX ix_users_email ON users (email);
"""


def _tables(path):
    with sqlite3.connect(path) as conn:
        return {r[0] for r in conn.execute("select name from sqlite_master where type='table'")}


def test_migrations_preserve_existing_user_data(tmp_path, monkeypatch):
    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(db_path) as conn:
        conn.executescript(LEGACY_SCHEMA)
        conn.execute(
            "insert into users values ('u1','fb1','keep@example.com','Keep Me',1,'2026-01-01 00:00:00')"
        )
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        run_migrations()
    finally:
        get_settings.cache_clear()

    assert {"users", "businesses", "knowledge_bases", "alembic_version"} <= _tables(db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("select email, full_name from users").fetchall() == [
            ("keep@example.com", "Keep Me")
        ]


def test_migrations_are_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'new.db').as_posix()}")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        run_migrations()
        run_migrations()
    finally:
        get_settings.cache_clear()
    assert "businesses" in _tables(tmp_path / "new.db")


def test_migrated_schema_matches_models_exactly(tmp_path, monkeypatch):
    """Guards against changing a model without writing a migration."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app import models  # noqa: F401
    from app.core.config import get_settings
    from app.database.session import Base

    db_path = tmp_path / "drift.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    get_settings.cache_clear()
    try:
        run_migrations()
    finally:
        get_settings.cache_clear()

    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    with engine.connect() as connection:
        diff = compare_metadata(
            MigrationContext.configure(connection, opts={"compare_type": True}),
            Base.metadata,
        )
    assert diff == []
