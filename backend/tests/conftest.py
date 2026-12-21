"""Shared test fixtures.

* Uses an isolated in-memory SQLite database; the real dev database is never touched.
* Stubs ``app.core.firebase`` (which needs real service-account credentials at
  import time) but keeps the real ``get_current_user`` logic, with
  ``firebase_admin.auth.verify_id_token`` patched to a deterministic fake.
"""

import os
import sys
import tempfile
import types

# Set TEST_DATABASE_URL (e.g. postgresql+psycopg://user:pw@localhost/db) to run the
# whole suite against a real PostgreSQL database; the default is in-memory SQLite.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "sqlite://"
os.environ["AUTO_MIGRATE"] = "false"
# Uploaded files go to a throwaway directory, never the real data folder.
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="supportpilot-test-uploads-")
os.environ["MAX_UPLOAD_SIZE_MB"] = "1"
sys.modules.setdefault("app.core.firebase", types.ModuleType("app.core.firebase"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api import deps  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.rag import factory  # noqa: E402
from app.rag.chroma_store import ChromaVectorStore  # noqa: E402
from app.database.session import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from tests.fakes import HashingEmbedder, ScriptedLLM  # noqa: E402


def _fake_verify_id_token(token: str) -> dict:
    """``token-<name>`` -> user <name>; anything else is invalid."""
    if not token.startswith("token-"):
        raise ValueError("invalid token")
    name = token.removeprefix("token-")
    return {"uid": f"uid-{name}", "email": f"{name}@example.com", "name": name.title()}


@pytest.fixture(autouse=True)
def fresh_rate_limits(monkeypatch):
    """Clean limiter state per test, with limits high enough not to interfere.
    Rate-limit tests lower them explicitly."""
    from app.core.config import get_settings

    rate_limiter.reset()
    settings = get_settings()
    for name in (
        "rate_limit_new_conversations_per_minute",
        "rate_limit_messages_per_minute",
        "rate_limit_requests_per_minute",
        "rate_limit_preview_per_minute",
        "rate_limit_invite_accept_per_minute",
    ):
        monkeypatch.setattr(settings, name, 10_000)


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path, monkeypatch):
    """Every test gets its own empty upload directory."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))


@pytest.fixture(autouse=True)
def ai_services(tmp_path, monkeypatch):
    """Substitute the external AI services; the vector store is a real ChromaDB.

    Returns a namespace so tests can inspect calls or swap the LLM reply.
    """
    embedder = HashingEmbedder()
    llm = ScriptedLLM()
    store = ChromaVectorStore(path=str(tmp_path / "chroma"), embedding_model=embedder.model)
    monkeypatch.setattr(factory, "get_embedding_provider", lambda: embedder)
    monkeypatch.setattr(factory, "get_llm_provider", lambda: llm)
    monkeypatch.setattr(factory, "get_vector_store", lambda: store)
    return types.SimpleNamespace(embedder=embedder, llm=llm, store=store)


@pytest.fixture()
def db_session():
    if TEST_DATABASE_URL:
        engine = create_engine(TEST_DATABASE_URL)
        Base.metadata.drop_all(engine)  # every test starts from an empty schema
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )

        @event.listens_for(engine, "connect")
        def _fk(dbapi_connection, _):
            dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db_session, monkeypatch):
    monkeypatch.setattr(deps.auth, "verify_id_token", _fake_verify_id_token)

    def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def auth_headers(name: str = "alice") -> dict:
    return {"Authorization": f"Bearer token-{name}"}
