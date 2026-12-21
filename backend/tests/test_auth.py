from tests.conftest import auth_headers


def test_me_with_valid_token_returns_profile(client):
    response = client.get("/api/v1/auth/me", headers=auth_headers("alice"))
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "alice@example.com"
    assert body["firebase_uid"] == "uid-alice"


def test_me_creates_user_once_and_reuses_it(client):
    first = client.get("/api/v1/auth/me", headers=auth_headers("alice")).json()
    second = client.get("/api/v1/auth/me", headers=auth_headers("alice")).json()
    assert first["id"] == second["id"]


def test_me_with_invalid_token_is_401(client):
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer garbage"}
    )
    assert response.status_code == 401


def test_me_without_token_is_rejected(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code in (401, 403)


def test_business_routes_require_authentication(client):
    assert client.get("/api/v1/businesses/").status_code in (401, 403)
    assert client.post("/api/v1/businesses/", json={"name": "Acme"}).status_code in (401, 403)


# ------------------------------------------------------------- hardening


def test_disabled_accounts_are_rejected_everywhere(client, db_session):
    from app.models.user import User

    client.get("/api/v1/auth/me", headers=auth_headers("dora"))
    db_session.query(User).filter_by(email="dora@example.com").one().is_active = False
    db_session.commit()

    for url in ("/api/v1/auth/me", "/api/v1/businesses/", "/api/v1/workspaces"):
        response = client.get(url, headers=auth_headers("dora"))
        assert response.status_code == 403, url
        assert response.json()["detail"] == "This account has been disabled"
    assert client.get("/api/v1/auth/me", headers=auth_headers("erin")).status_code == 200  # others unaffected


def test_reenabled_accounts_work_again(client, db_session):
    from app.models.user import User

    client.get("/api/v1/auth/me", headers=auth_headers("dora"))
    user = db_session.query(User).filter_by(email="dora@example.com").one()
    user.is_active = False
    db_session.commit()
    assert client.get("/api/v1/auth/me", headers=auth_headers("dora")).status_code == 403
    user.is_active = True
    db_session.commit()
    assert client.get("/api/v1/auth/me", headers=auth_headers("dora")).status_code == 200


def test_tokens_never_appear_in_logs_or_responses(client, monkeypatch, caplog):
    import logging

    from app.api import deps

    secret = "SECRET-TOKEN-VALUE-abc123"

    def leaky(token):
        raise ValueError(f"Wrong number of segments in token: {token!r}")

    monkeypatch.setattr(deps.auth, "verify_id_token", leaky)
    with caplog.at_level(logging.DEBUG):
        response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {secret}"})

    assert response.status_code == 401
    assert secret not in response.text
    # (The test client's own httpx logger echoes the request headers; only the app's logs matter.)
    app_logs = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))
    assert secret not in app_logs
    assert "ValueError" in app_logs  # the type is still logged for debugging


def test_database_failures_are_not_reported_as_bad_credentials(client, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.api import deps

    def broken(*args, **kwargs):
        raise OperationalError("select", {}, Exception("connection lost"))

    monkeypatch.setattr(deps, "_find_user", broken)
    from fastapi.testclient import TestClient

    from app.main import app

    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/auth/me", headers=auth_headers())
    assert response.status_code == 500  # a server error, not a misleading 401
    assert "connection lost" not in response.text


def test_simultaneous_first_requests_create_one_user(client, db_session, monkeypatch):
    """A first sign-in fires parallel requests; the loser must reuse the winner's user."""
    from app.api import deps
    from app.models.user import User

    first = client.get("/api/v1/auth/me", headers=auth_headers("fay")).json()
    real_find = deps._find_user
    calls = {"n": 0}

    def find_user_once_blind(db, firebase_uid):
        calls["n"] += 1
        return None if calls["n"] == 1 else real_find(db, firebase_uid)  # lost the race: saw nothing at first

    monkeypatch.setattr(deps, "_find_user", find_user_once_blind)
    second = client.get("/api/v1/auth/me", headers=auth_headers("fay"))
    assert second.status_code == 200 and second.json()["id"] == first["id"]
    assert db_session.query(User).filter_by(email="fay@example.com").count() == 1


def test_email_already_linked_to_another_account_is_a_conflict(client, monkeypatch):
    from app.api import deps

    client.get("/api/v1/auth/me", headers=auth_headers("gus"))
    monkeypatch.setattr(deps.auth, "verify_id_token", lambda t: {"uid": "different-uid", "email": "gus@example.com"})
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer anything"})
    assert response.status_code == 409
    assert "already linked" in response.json()["detail"]
