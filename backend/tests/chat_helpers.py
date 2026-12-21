"""Helpers for customer chat tests."""

import json

from tests.conftest import auth_headers
from tests.rag_helpers import business_with_docs


def slug_of(client, business_id, user="alice"):
    return client.get(f"/api/v1/businesses/{business_id}", headers=auth_headers(user)).json()["slug"]


def chat_url(suffix=""):
    return f"/api/v1/public/chat/{suffix}"


def start(client, slug, **body):
    return client.post(chat_url(f"{slug}/conversations"), json=body or None)


def token_headers(created):
    return {"X-Conversation-Token": created["access_token"]}


def new_chat(client, user="alice", name="Acme", docs=None):
    """Business with documents plus a started conversation: (business_id, slug, created)."""
    business, _, _ = business_with_docs(client, user, name, docs)
    slug = slug_of(client, business, user)
    created = start(client, slug).json()
    return business, slug, created


def say(client, created, text, stream=False):
    suffix = "messages/stream" if stream else "messages"
    return client.post(
        chat_url(f"conversations/{created['conversation_id']}/{suffix}"),
        json={"content": text},
        headers=token_headers(created),
    )


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events
