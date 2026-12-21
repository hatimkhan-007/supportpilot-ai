"""End-to-end check of the real provider wiring against a local OpenAI-compatible server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.core.exceptions import ProviderNotConfiguredError
from app.rag import factory
from app.rag.factory import get_embedding_provider as real_embedding_provider
from app.rag.factory import get_llm_provider as real_llm_provider
from tests.conftest import auth_headers
from tests.fakes import HashingEmbedder
from tests.rag_helpers import business_with_docs

_embedder = HashingEmbedder()


class _Handler(BaseHTTPRequestHandler):
    log = []

    def log_message(self, *args):  # keep test output quiet
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.log.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if self.path == "/v1/embeddings":
            data = [{"index": i, "embedding": _embedder._vector(t)} for i, t in enumerate(body["input"])]
            self._json({"data": data})
        elif self.path == "/v1/chat/completions" and body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for piece in ("Refunds ", "take 30 days [1]."):
                self.wfile.write(f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
        elif self.path == "/v1/chat/completions":
            self._json({"choices": [{"message": {"role": "assistant", "content": "Refunds take 30 days [1]."}}]})
        else:
            self.send_response(404)
            self.end_headers()

    def _json(self, payload):
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture()
def ai_server(monkeypatch):
    _Handler.log = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_base_url", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("sk-local"))
    monkeypatch.setattr(settings, "embedding_model", "local-embed")
    monkeypatch.setattr(settings, "llm_model", "local-chat")
    real_embedding_provider.cache_clear()
    real_llm_provider.cache_clear()
    yield _Handler.log
    real_embedding_provider.cache_clear()
    real_llm_provider.cache_clear()
    server.shutdown()


def test_unconfigured_factories_raise_clear_errors(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_api_key", None)
    monkeypatch.setattr(settings, "embedding_api_key", None)
    real_embedding_provider.cache_clear()
    real_llm_provider.cache_clear()
    with pytest.raises(ProviderNotConfiguredError, match="embedding"):
        real_embedding_provider()
    with pytest.raises(ProviderNotConfiguredError, match="language model"):
        real_llm_provider()
    monkeypatch.setattr(settings, "llm_api_key", SecretStr(""))
    with pytest.raises(ProviderNotConfiguredError):
        real_llm_provider()


def test_embedding_settings_fall_back_to_llm_settings_and_can_be_overridden(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_base_url", "http://llm.example/v1/")
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("llm-key"))
    monkeypatch.setattr(settings, "embedding_base_url", None)
    monkeypatch.setattr(settings, "embedding_api_key", None)
    assert settings.resolved_embedding_base_url == "http://llm.example/v1"
    assert settings.resolved_embedding_api_key.get_secret_value() == "llm-key"
    monkeypatch.setattr(settings, "embedding_base_url", "http://embed.example/v1")
    monkeypatch.setattr(settings, "embedding_api_key", SecretStr("embed-key"))
    assert settings.resolved_embedding_base_url == "http://embed.example/v1"
    assert settings.resolved_embedding_api_key.get_secret_value() == "embed-key"


def test_full_flow_over_real_http(client, ai_server, monkeypatch):
    monkeypatch.setattr(factory, "get_embedding_provider", real_embedding_provider)
    monkeypatch.setattr(factory, "get_llm_provider", real_llm_provider)

    business, _, (doc, _) = business_with_docs(client)
    assert doc["status"] == "ready"

    response = client.post(
        f"/api/v1/businesses/{business}/agent/preview",
        json={"question": "What is your refund policy?"},
        headers=auth_headers(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True and body["answer"] == "Refunds take 30 days [1]."
    assert body["sources"][0]["filename"] == "refunds.txt"

    paths = [call["path"] for call in ai_server]
    assert paths.count("/v1/embeddings") == 3  # two documents + the question
    assert paths[-1] == "/v1/chat/completions"
    assert {call["auth"] for call in ai_server} == {"Bearer sk-local"}
    assert ai_server[0]["body"]["model"] == "local-embed"
    assert ai_server[-1]["body"]["model"] == "local-chat"
    assert "within 30 days of purchase" in ai_server[-1]["body"]["messages"][0]["content"]


def test_streaming_over_real_http(ai_server):
    llm = real_llm_provider()
    fragments = list(llm.stream([{"role": "user", "content": "hi"}]))
    assert fragments == ["Refunds ", "take 30 days [1]."]
    assert ai_server[-1]["body"]["stream"] is True
