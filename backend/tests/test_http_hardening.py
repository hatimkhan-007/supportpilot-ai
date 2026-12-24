import logging

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app
from tests.chat_helpers import new_chat, say
from tests.conftest import auth_headers


def access_lines(caplog):
    return [r.getMessage() for r in caplog.records if r.name == "app.access"]


def app_log_text(caplog):
    """Everything the *application* logged. (The test client's own httpx logger
    echoes full URLs; it is not part of the server and must not be inspected.)"""
    return "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))


# --------------------------------------------------------------- request ids


def test_every_response_has_a_unique_request_id(client):
    first = client.get("/api/v1/health").headers["x-request-id"]
    assert len(first) >= 8 and first != client.get("/api/v1/health").headers["x-request-id"]


def test_a_sane_incoming_request_id_is_kept_and_a_hostile_one_replaced(client):
    assert client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc-12345"}).headers["x-request-id"] == "trace-abc-12345"
    for bad in ("short", "has spaces in it!!", "x" * 200, "<script>alert(1)</script>"):
        assert client.get("/api/v1/health", headers={"X-Request-ID": bad}).headers["x-request-id"] != bad


# ------------------------------------------------------------ security headers


@pytest.mark.parametrize("path,headers", [
    ("/api/v1/health", {}),
    ("/api/v1/businesses/", {}),  # 401/403: error responses get them too
    ("/api/v1/no-such-route", {}),  # 404
    ("/api/v1/auth/me", {"Authorization": "Bearer token-alice"}),
])
def test_security_headers_on_every_response(client, path, headers):
    response = client.get(path, headers=headers)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "strict-transport-security" not in response.headers  # development


def test_streaming_responses_keep_the_headers(client):
    _, _, created = new_chat(client)
    response = say(client, created, "refund policy", stream=True)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-type"].startswith("text/event-stream")


def test_hsts_is_only_sent_in_production(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert "max-age=31536000" in client.get("/api/v1/health").headers["strict-transport-security"]


def test_api_docs_work_in_development_without_a_blocking_csp(client):
    docs = client.get("/docs")
    assert docs.status_code == 200 and "content-security-policy" not in docs.headers
    assert client.get("/openapi.json").status_code == 200


def test_docs_default_to_off_in_production():
    assert Settings(environment="production").docs_enabled is False
    assert Settings(environment="Production ").docs_enabled is False
    assert Settings(environment="development").docs_enabled is True
    assert Settings(environment="production", enable_docs=True).docs_enabled is True
    assert Settings(environment="development", enable_docs=False).docs_enabled is False


def test_cors_exposes_the_headers_the_frontend_reads(client):
    exposed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"}).headers["access-control-expose-headers"].lower()
    assert "x-request-id" in exposed and "retry-after" in exposed


# ----------------------------------------------------------------- access logs


def test_access_log_has_method_route_status_and_timing(client, caplog):
    with caplog.at_level(logging.INFO):
        response = client.get("/api/v1/health")
    (line,) = access_lines(caplog)
    assert line.startswith("GET /api/v1/health -> 200 in ") and response.headers["x-request-id"] in line


def test_access_log_never_contains_credentials_queries_or_concrete_ids(client, caplog):
    business = client.post("/api/v1/businesses/", json={"name": "Acme"}, headers=auth_headers()).json()
    with caplog.at_level(logging.DEBUG):
        client.get(
            f"/api/v1/businesses/{business['id']}/analytics/overview",
            params={"tz": "UTC", "start": "2026-01-01", "secret_query": "hunter2"},
            headers={**auth_headers(), "Cookie": "session=cookie-secret"},
        )
    log = app_log_text(caplog)
    assert "/api/v1/businesses/{business_id}/analytics/overview -> 200" in log  # the template, not the URL
    for forbidden in ("hunter2", "secret_query", "token-alice", "cookie-secret", "Bearer", "2026-01-01"):
        assert forbidden not in log
    assert f"/businesses/{business['id']}/" not in log


def test_customer_messages_slugs_and_conversation_tokens_never_reach_the_logs(client, caplog):
    business, slug, created = new_chat(client)
    unique = "my-card-number-is-4111-1111-1111-1111"
    with caplog.at_level(logging.DEBUG):
        say(client, created, unique)
        say(client, created, unique, stream=True)
    for forbidden in (unique, "4111", slug, created["access_token"], created["conversation_id"]):
        assert forbidden not in app_log_text(caplog), forbidden
    assert any("/api/v1/public/chat/conversations/{conversation_id}/messages" in line for line in access_lines(caplog))


def test_unmatched_urls_are_logged_without_the_raw_path(client, caplog):
    with caplog.at_level(logging.INFO):
        client.get("/api/v1/leak-me-4111111111111111")
    assert "unmatched -> 404" in "\n".join(access_lines(caplog))
    assert "4111" not in app_log_text(caplog)


# ------------------------------------------------------------- server errors

# Built at runtime so they never appear as literals in a stack frame's *source line* (which tracebacks print).
SECRET = "hunt" + "er2"
MARKER = "bound" + " parameter"


@pytest.fixture()
def exploding_route():
    def boom():
        raise RuntimeError(f"customer said: my password is {SECRET} ({MARKER}!)")

    app.add_api_route("/__boom", boom, methods=["GET"])
    yield
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/__boom"]


def test_unexpected_errors_return_a_generic_500_with_request_id_and_headers(client, exploding_route, caplog):
    safe_client = TestClient(app, raise_server_exceptions=False)
    with caplog.at_level(logging.DEBUG):
        response = safe_client.get("/__boom")

    assert response.status_code == 500
    body = response.json()
    assert body["detail"] == "Internal server error"
    assert body["request_id"] == response.headers["x-request-id"]  # the id in the body matches the header and the log
    assert response.headers["x-content-type-options"] == "nosniff"  # error responses are hardened too
    assert SECRET not in response.text

    logged = app_log_text(caplog)
    assert "RuntimeError" in logged and "/__boom" in logged and body["request_id"] in logged
    assert SECRET not in logged and MARKER not in logged  # the exception TYPE is logged, not its message
    assert any("/__boom -> 500" in line for line in access_lines(caplog))
