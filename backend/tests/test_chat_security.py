from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from tests.chat_helpers import chat_url, new_chat, say, slug_of, start, token_headers
from tests.conftest import auth_headers
from tests.rag_helpers import PRICING, business_with_docs


def detail_url(created):
    return chat_url(f"conversations/{created['conversation_id']}")


# ---------------------------------------------------------------- access control


def test_requests_without_a_token_are_unauthorized(client):
    _, _, created = new_chat(client)
    assert client.get(detail_url(created)).status_code == 401
    assert client.post(detail_url(created) + "/messages", json={"content": "hi"}).status_code == 401


def test_wrong_token_and_unknown_conversation_are_indistinguishable(client):
    _, _, created = new_chat(client)
    wrong_token = client.get(detail_url(created), headers={"X-Conversation-Token": "nope"})
    unknown_id = client.get(chat_url("conversations/" + "0" * 32), headers={"X-Conversation-Token": "nope"})
    assert wrong_token.status_code == unknown_id.status_code == 404
    assert wrong_token.json() == unknown_id.json()


def test_a_token_only_opens_its_own_conversation(client):
    _, slug, first = new_chat(client)
    second = start(client, slug).json()
    other = client.get(detail_url(second), headers=token_headers(first))
    assert other.status_code == 404
    assert say(client, {**second, "access_token": first["access_token"]}, "hi").status_code == 404


def test_tokens_are_unique_and_unguessable(client):
    _, slug, _ = new_chat(client)
    tokens = {start(client, slug).json()["access_token"] for _ in range(10)}
    assert len(tokens) == 10


def test_conversation_is_unavailable_once_the_business_is_deactivated(client):
    business, _, created = new_chat(client)
    client.patch(f"/api/v1/businesses/{business}", json={"is_active": False}, headers=auth_headers())
    assert client.get(detail_url(created), headers=token_headers(created)).status_code == 200
    assert say(client, created, "refund policy").status_code == 404


def test_responses_do_not_expose_internal_fields(client):
    _, _, created = new_chat(client)
    say(client, created, "What is your refund policy?")
    body = client.get(detail_url(created), headers=token_headers(created)).json()
    assert set(body) == {"conversation_id", "status", "handler", "messages"}
    for message in body["messages"]:
        assert set(message) == {"id", "role", "content", "grounded", "sources", "created_at"}
    assert "access_token_hash" not in str(body) and "business_id" not in str(body)


# -------------------------------------------------------------- tenant isolation


def test_customers_only_get_answers_from_their_own_business(client, ai_services):
    _, _, mine = new_chat(client, "alice", "Mine")
    theirs, _, _ = business_with_docs(client, "bob", "Theirs", docs={"pricing.txt": PRICING})
    ai = say(client, mine, "How much does the premium subscription cost per month?").json()["ai_message"]
    assert ai["grounded"] is False and "49" not in ai["content"]
    assert ai_services.llm.calls == []


# ------------------------------------------------------------------ rate limiting


def test_new_conversations_are_limited_per_ip(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_new_conversations_per_minute", 2)
    _, slug, _ = new_chat(client)  # uses 1
    assert start(client, slug).status_code == 201
    blocked = start(client, slug)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    assert "slow down" in blocked.json()["detail"]


def test_messages_are_limited_per_conversation_not_globally(client, monkeypatch, ai_services):
    monkeypatch.setattr(get_settings(), "rate_limit_messages_per_minute", 2)
    _, slug, first = new_chat(client)
    second = start(client, slug).json()
    ai_services.llm._reply = "ok [1]"
    assert say(client, first, "refund policy").status_code == 200
    assert say(client, first, "refund policy").status_code == 200
    assert say(client, first, "refund policy").status_code == 429
    assert say(client, second, "refund policy").status_code == 200  # separate budget


def test_streaming_shares_the_message_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_messages_per_minute", 1)
    _, _, created = new_chat(client)
    assert say(client, created, "refund policy", stream=True).status_code == 200
    assert say(client, created, "refund policy", stream=True).status_code == 429


def test_overall_public_requests_are_limited_per_ip(client, monkeypatch):
    _, slug, _ = new_chat(client)
    rate_limiter.reset()  # setup traffic must not count against the budget under test
    monkeypatch.setattr(get_settings(), "rate_limit_requests_per_minute", 3)
    statuses = [client.get(chat_url(slug)).status_code for _ in range(5)]
    assert statuses == [200, 200, 200, 429, 429]


def test_limits_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", False)
    monkeypatch.setattr(get_settings(), "rate_limit_requests_per_minute", 1)
    _, slug, _ = new_chat(client)
    assert all(client.get(chat_url(slug)).status_code == 200 for _ in range(5))


def test_forwarded_headers_are_ignored_unless_trusted(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_requests_per_minute", 2)
    _, slug, _ = new_chat(client)
    rate_limiter.reset()
    spoofed = [client.get(chat_url(slug), headers={"X-Forwarded-For": f"1.2.3.{i}"}).status_code for i in range(4)]
    assert spoofed == [200, 200, 429, 429]  # spoofing the header does not buy more requests


def test_forwarded_headers_are_used_when_a_proxy_is_trusted(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "trust_proxy_headers", True)
    monkeypatch.setattr(get_settings(), "rate_limit_requests_per_minute", 1)
    _, slug, _ = new_chat(client)
    rate_limiter.reset()
    a = client.get(chat_url(slug), headers={"X-Forwarded-For": "9.9.9.1, 10.0.0.1"})
    b = client.get(chat_url(slug), headers={"X-Forwarded-For": "9.9.9.2"})
    again = client.get(chat_url(slug), headers={"X-Forwarded-For": "9.9.9.1"})
    assert (a.status_code, b.status_code, again.status_code) == (200, 200, 429)


def test_owner_preview_is_limited_per_user(client, monkeypatch):
    business, _, _ = new_chat(client)
    monkeypatch.setattr(get_settings(), "rate_limit_preview_per_minute", 1)
    url = f"/api/v1/businesses/{business}/agent/preview"
    assert client.post(url, json={"question": "refund policy"}, headers=auth_headers()).status_code == 200
    assert client.post(url, json={"question": "refund policy"}, headers=auth_headers()).status_code == 429
