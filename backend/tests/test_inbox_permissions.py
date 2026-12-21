import pytest

from tests.chat_helpers import new_chat
from tests.conftest import auth_headers
from tests.inbox_helpers import chat_with, conv_id, inbox
from tests.team_helpers import add_agent, invite


@pytest.fixture()
def world(client, db_session):
    """Alice owns Acme with agent Agnes and one conversation; Bob owns Other with agent Olga."""
    business, slug, _ = new_chat(client, "alice", "Acme")
    cid = conv_id(db_session, chat_with(client, slug, "What is your refund policy?", "Sam"))
    add_agent(client, business, "agnes", "alice")

    other, _, _ = new_chat(client, "bob", "Other")
    add_agent(client, other, "olga", "bob")
    return {"business": business, "cid": cid, "other": other}


def calls(client, business, cid, user):
    """Every inbox operation, performed as ``user``."""
    h = auth_headers(user) if user else {}
    return {
        "list": client.get(inbox(business), headers=h),
        "counts": client.get(inbox(business, "counts"), headers=h),
        "assignees": client.get(inbox(business, "assignees"), headers=h),
        "detail": client.get(inbox(business, cid), headers=h),
        "update": client.patch(inbox(business, cid), json={"status": "pending"}, headers=h),
        "reply": client.post(inbox(business, f"{cid}/messages"), json={"content": "hi"}, headers=h),
        "handoff": client.post(inbox(business, f"{cid}/handoff"), headers=h),
        "release": client.post(inbox(business, f"{cid}/release"), headers=h),
    }


def test_owner_can_use_every_inbox_operation(client, world):
    results = calls(client, world["business"], world["cid"], "alice")
    assert {k: r.status_code for k, r in results.items()} == {
        "list": 200, "counts": 200, "assignees": 200, "detail": 200,
        "update": 200, "reply": 201, "handoff": 200, "release": 200,
    }


def test_agent_can_use_every_inbox_operation(client, world):
    results = calls(client, world["business"], world["cid"], "agnes")
    assert {k: r.status_code for k, r in results.items()} == {
        "list": 200, "counts": 200, "assignees": 200, "detail": 200,
        "update": 200, "reply": 201, "handoff": 200, "release": 200,
    }


@pytest.mark.parametrize("user", ["bob", "olga", "stranger"])
def test_outsiders_and_agents_of_other_businesses_get_404_everywhere(client, world, user):
    results = calls(client, world["business"], world["cid"], user)
    assert {k: r.status_code for k, r in results.items()} == {k: 404 for k in results}


def test_unauthenticated_requests_are_rejected_everywhere(client, world):
    results = calls(client, world["business"], world["cid"], None)
    assert all(r.status_code in (401, 403) for r in results.values())


def test_an_outsiders_attempts_change_nothing(client, world):
    calls(client, world["business"], world["cid"], "bob")
    detail = client.get(inbox(world["business"], world["cid"]), headers=auth_headers("alice")).json()
    assert detail["status"] == "open" and detail["handler"] == "ai"
    assert [m["role"] for m in detail["messages"]] == ["customer", "ai"]


def test_a_pending_invite_grants_no_inbox_access(client, world):
    created = invite(client, world["business"], "Not yet").json()
    results = calls(client, world["business"], world["cid"], "paula")
    assert all(r.status_code == 404 for r in results.values())
    assert created["invite_token"]  # the token alone, without accepting, is not access


def test_removed_agents_lose_inbox_access_immediately(client, world):
    members = client.get(f"/api/v1/businesses/{world['business']}/team", headers=auth_headers()).json()
    agnes = next(m["id"] for m in members if m["label"] == "Agnes")
    assert calls(client, world["business"], world["cid"], "agnes")["list"].status_code == 200
    client.delete(f"/api/v1/businesses/{world['business']}/team/{agnes}", headers=auth_headers())
    results = calls(client, world["business"], world["cid"], "agnes")
    assert all(r.status_code == 404 for r in results.values())


def test_agents_only_see_their_own_businesses_conversations(client, world, db_session):
    other_slug = client.get(f"/api/v1/businesses/{world['other']}", headers=auth_headers("bob")).json()["slug"]
    bobs_cid = conv_id(db_session, chat_with(client, other_slug, "refund policy", "Bobs Customer"))
    # Agnes works for Alice only: neither Bob's inbox nor his conversation id is reachable.
    assert client.get(inbox(world["other"]), headers=auth_headers("agnes")).status_code == 404
    assert client.get(inbox(world["business"], bobs_cid), headers=auth_headers("agnes")).status_code == 404
    assert client.get(inbox(world["business"]), headers=auth_headers("agnes")).json()["total"] == 1


def test_one_user_can_be_an_agent_in_one_business_and_owner_of_another(client, world):
    mine, slug, _ = new_chat(client, "agnes", "Agnes Own")
    # As owner of her own business she has full inbox access there...
    assert client.get(inbox(mine), headers=auth_headers("agnes")).status_code == 200
    # ...but being an agent elsewhere gives her no owner powers there.
    assert client.get(f"/api/v1/businesses/{world['business']}/team", headers=auth_headers("agnes")).status_code == 404
