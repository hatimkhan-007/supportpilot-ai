"""Helpers for support inbox tests."""

from app.models.conversation import Conversation
from tests.chat_helpers import new_chat, say, start
from tests.conftest import auth_headers


def inbox(business, suffix=""):
    return f"/api/v1/businesses/{business}/conversations/{suffix}"


def conv_id(db_session, created) -> int:
    """Inbox (integer) id of a conversation started through the public API."""
    return db_session.query(Conversation).filter_by(public_id=created["conversation_id"]).one().id


def listing(client, business, user="alice", **params):
    response = client.get(inbox(business), params=params, headers=auth_headers(user))
    assert response.status_code == 200, response.text
    return response.json()


def names(listing_body):
    return [i["customer_name"] for i in listing_body["items"]]


def chat_with(client, slug, text, customer_name=None, stream=False):
    """Start a conversation as a customer and send one message."""
    body = {"customer_name": customer_name} if customer_name else {}
    created = start(client, slug, **body).json()
    say(client, created, text, stream=stream)
    return created


def patch(client, business, cid, user="alice", **body):
    return client.patch(inbox(business, cid), json=body, headers=auth_headers(user))


def reply(client, business, cid, text, user="alice"):
    return client.post(inbox(business, f"{cid}/messages"), json={"content": text}, headers=auth_headers(user))
