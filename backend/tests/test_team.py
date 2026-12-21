from datetime import datetime, timedelta, timezone

from app.core.config import get_settings
from app.models.team_member import TeamMember
from app.services.access import get_business_access
from tests.conftest import auth_headers
from tests.team_helpers import accept, add_agent, business_with_agent, invite
from tests.test_knowledge_bases import make_business


def team(client, business, user="alice"):
    return client.get(f"/api/v1/businesses/{business}/team", headers=auth_headers(user))


# ------------------------------------------------------------------------- invites


def test_invite_returns_a_one_time_token_and_stores_only_its_hash(client, db_session):
    business = make_business(client)
    response = invite(client, business)
    assert response.status_code == 201
    body = response.json()
    assert len(body["invite_token"]) >= 40 and body["label"] == "Agnes"
    stored = db_session.query(TeamMember).one()
    assert body["invite_token"] not in (stored.invite_token_hash, stored.label)
    assert len(stored.invite_token_hash) == 64 and stored.status == "pending"
    listed = team(client, business).json()
    assert [m["status"] for m in listed] == ["pending"]
    assert "invite_token" not in str(listed)


def test_invite_validation(client):
    business = make_business(client)
    for bad in ({"label": ""}, {"label": "   "}, {}):
        response = client.post(
            f"/api/v1/businesses/{business}/team/invites", json=bad, headers=auth_headers()
        )
        assert response.status_code == 422


def test_seat_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_team_members_per_business", 2)
    business = make_business(client)
    assert invite(client, business, "One").status_code == 201
    assert invite(client, business, "Two").status_code == 201
    assert invite(client, business, "Three").status_code == 409


# -------------------------------------------------------------------------- accept


def test_accepting_an_invite_grants_agent_access(client, db_session):
    business = make_business(client)
    token = invite(client, business).json()["invite_token"]
    response = accept(client, token)
    assert response.status_code == 200
    assert response.json() | {"business_id": business} == response.json()
    assert response.json()["role"] == "agent"

    member = db_session.query(TeamMember).one()
    assert member.status == "active" and member.invite_token_hash is None and member.joined_at
    listed = team(client, business).json()
    assert listed[0]["email"] == "agnes@example.com" and listed[0]["status"] == "active"


def test_a_pending_invite_grants_no_access(client, db_session):
    business = make_business(client)
    invite(client, business)
    from app.models.user import User

    client.get("/api/v1/auth/me", headers=auth_headers("agnes"))
    agnes = db_session.query(User).filter_by(email="agnes@example.com").one()
    assert get_business_access(db_session, business, agnes) is None


def test_invites_are_single_use(client):
    business = make_business(client)
    token = invite(client, business).json()["invite_token"]
    assert accept(client, token, "agnes").status_code == 200
    assert accept(client, token, "mallory").status_code == 400


def test_expired_unknown_and_used_invites_are_indistinguishable(client, db_session):
    business = make_business(client)
    expired = invite(client, business, "Old").json()["invite_token"]
    used = invite(client, business, "Used").json()["invite_token"]
    accept(client, used, "bob")

    stored = db_session.query(TeamMember).filter_by(label="Old").one()
    stored.invite_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    responses = [
        accept(client, expired, "carol"),
        accept(client, used, "carol"),
        accept(client, "x" * 43, "carol"),
    ]
    assert {r.status_code for r in responses} == {400}
    assert len({r.json()["detail"] for r in responses}) == 1


def test_owner_cannot_accept_their_own_invite(client):
    business = make_business(client)
    token = invite(client, business).json()["invite_token"]
    assert accept(client, token, "alice").status_code == 409


def test_user_cannot_join_the_same_business_twice(client):
    business = make_business(client)
    add_agent(client, business, "agnes")
    second = invite(client, business, "Again").json()["invite_token"]
    assert accept(client, second, "agnes").status_code == 409


def test_accept_validation_and_authentication(client):
    assert client.post("/api/v1/team/accept", json={"token": "short"}, headers=auth_headers()).status_code == 422
    assert client.post("/api/v1/team/accept", json={"token": "x" * 30}).status_code in (401, 403)


def test_accepting_is_rate_limited_per_user(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_invite_accept_per_minute", 2)
    codes = [accept(client, "x" * 43, "mallory").status_code for _ in range(4)]
    assert codes == [400, 400, 429, 429]
    # Another user has their own budget.
    assert accept(client, "x" * 43, "someone-else").status_code == 400


# ---------------------------------------------------------------------- workspaces


def test_workspaces_list_owned_and_agent_businesses_with_roles(client):
    own = make_business(client, "agnes", "Agnes Own Shop")
    shared, _ = business_with_agent(client, "alice", "agnes")
    workspaces = client.get("/api/v1/workspaces", headers=auth_headers("agnes")).json()
    assert {(w["business_id"], w["role"]) for w in workspaces} == {(own, "owner"), (shared, "agent")}
    assert client.get("/api/v1/workspaces", headers=auth_headers("stranger")).json() == []
    assert client.get("/api/v1/workspaces").status_code in (401, 403)


# --------------------------------------------------------------- agent permissions


def test_agents_cannot_use_owner_only_endpoints(client):
    business, member = business_with_agent(client)
    agnes = auth_headers("agnes")
    base = f"/api/v1/businesses/{business}"
    attempts = [
        client.get(base, headers=agnes),
        client.patch(base, json={"name": "Hijacked"}, headers=agnes),
        client.delete(base, headers=agnes),
        client.get(f"{base}/knowledge-bases/", headers=agnes),
        client.post(f"{base}/knowledge-bases/", json={"title": "Sneaky"}, headers=agnes),
        client.get(f"{base}/agent/", headers=agnes),
        client.patch(f"{base}/agent/", json={"agent_name": "Evil"}, headers=agnes),
        client.post(f"{base}/agent/preview", json={"question": "hi"}, headers=agnes),
        client.get(f"{base}/team", headers=agnes),
        client.post(f"{base}/team/invites", json={"label": "Friend"}, headers=agnes),
        client.delete(f"{base}/team/{member}", headers=agnes),
    ]
    assert [r.status_code for r in attempts] == [404] * len(attempts)
    # Nothing was changed by those attempts.
    assert client.get(base, headers=auth_headers()).json()["name"] == "Acme"


def test_owner_of_another_business_cannot_manage_this_team(client):
    business, member = business_with_agent(client, "alice", "agnes")
    make_business(client, "bob", "Bobs")
    assert team(client, business, "bob").status_code == 404
    assert invite(client, business, "X", owner="bob").status_code == 404
    delete = client.delete(f"/api/v1/businesses/{business}/team/{member}", headers=auth_headers("bob"))
    assert delete.status_code == 404


# ------------------------------------------------------------------------- removal


def test_removing_a_member_revokes_access_immediately(client, db_session):
    business, member = business_with_agent(client)
    from app.models.user import User

    agnes = db_session.query(User).filter_by(email="agnes@example.com").one()
    assert get_business_access(db_session, business, agnes) is not None
    assert client.delete(f"/api/v1/businesses/{business}/team/{member}", headers=auth_headers()).status_code == 204
    assert get_business_access(db_session, business, agnes) is None
    assert client.get("/api/v1/workspaces", headers=auth_headers("agnes")).json() == []
    assert team(client, business).json() == []


def test_revoking_a_pending_invite_makes_the_token_useless(client):
    business = make_business(client)
    created = invite(client, business).json()
    client.delete(f"/api/v1/businesses/{business}/team/{created['id']}", headers=auth_headers())
    assert accept(client, created["invite_token"]).status_code == 400


def test_removing_an_unknown_member_is_404(client):
    business = make_business(client)
    assert client.delete(f"/api/v1/businesses/{business}/team/999", headers=auth_headers()).status_code == 404


def test_deleting_the_business_removes_its_team(client, db_session):
    business, _ = business_with_agent(client)
    client.delete(f"/api/v1/businesses/{business}", headers=auth_headers())
    assert db_session.query(TeamMember).count() == 0
