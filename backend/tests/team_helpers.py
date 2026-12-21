"""Helpers for team / inbox tests."""

from tests.conftest import auth_headers
from tests.test_knowledge_bases import make_business


def invite(client, business, label="Agnes", owner="alice"):
    return client.post(
        f"/api/v1/businesses/{business}/team/invites", json={"label": label}, headers=auth_headers(owner)
    )


def accept(client, token, user="agnes"):
    return client.post("/api/v1/team/accept", json={"token": token}, headers=auth_headers(user))


def add_agent(client, business, agent="agnes", owner="alice"):
    """Invite ``agent`` and have them accept. Returns the team member id."""
    created = invite(client, business, agent.title(), owner).json()
    assert accept(client, created["invite_token"], agent).status_code == 200
    return created["id"]


def business_with_agent(client, owner="alice", agent="agnes"):
    business = make_business(client, owner)
    member = add_agent(client, business, agent, owner)
    return business, member
