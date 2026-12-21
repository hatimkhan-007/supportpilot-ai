from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.models.conversation import Conversation, ConversationHandler
from app.models.message import Message
from app.rag import factory
from app.rag.prompt import DEFAULT_FALLBACK
from tests.chat_helpers import chat_url, new_chat, say, slug_of, start, token_headers
from tests.conftest import auth_headers
from tests.rag_helpers import business_with_docs


def history(client, created):
    return client.get(chat_url(f"conversations/{created['conversation_id']}"), headers=token_headers(created)).json()


# ------------------------------------------------------------------- starting a chat


def test_chat_info_reflects_agent_configuration(client):
    business, slug, _ = new_chat(client)
    client.patch(
        f"/api/v1/businesses/{business}/agent/",
        json={"agent_name": "Aria", "greeting": "Welcome to Acme!"},
        headers=auth_headers(),
    )
    info = client.get(chat_url(slug)).json()
    assert info == {"business_name": "Acme", "agent_name": "Aria", "greeting": "Welcome to Acme!"}


def test_unknown_or_inactive_business_is_not_available(client):
    business, slug, _ = new_chat(client)
    assert client.get(chat_url("no-such-business")).status_code == 404
    assert start(client, "no-such-business").status_code == 404
    client.patch(f"/api/v1/businesses/{business}", json={"is_active": False}, headers=auth_headers())
    assert client.get(chat_url(slug)).status_code == 404
    assert start(client, slug).status_code == 404


def test_start_conversation_returns_a_one_time_token_and_stores_only_its_hash(client, db_session):
    _, slug, created = new_chat(client)
    assert set(created) == {"conversation_id", "access_token", "business_name", "agent_name", "greeting"}
    assert len(created["access_token"]) >= 40 and len(created["conversation_id"]) == 32
    stored = db_session.query(Conversation).one()
    assert created["access_token"] not in (stored.access_token_hash, stored.public_id)
    assert len(stored.access_token_hash) == 64
    # The token is never returned again.
    assert "access_token" not in history(client, created)


def test_optional_customer_details_are_saved_and_validated(client, db_session):
    _, slug, _ = new_chat(client)
    ok = start(client, slug, customer_name="  Sam ", customer_email="sam@example.com")
    assert ok.status_code == 201
    latest = db_session.query(Conversation).order_by(Conversation.id.desc()).first()
    assert (latest.customer_name, latest.customer_email) == ("Sam", "sam@example.com")
    assert start(client, slug, customer_email="not-an-email").status_code == 422


def test_conversations_start_open_and_ai_handled(client):
    _, _, created = new_chat(client)
    detail = history(client, created)
    assert (detail["status"], detail["handler"], detail["messages"]) == ("open", "ai", [])


# ------------------------------------------------------------------------- answering


def test_grounded_reply_is_stored_with_sources_and_latency(client, db_session, ai_services):
    _, _, created = new_chat(client)
    ai_services.llm._reply = "You can request a refund within 30 days [1]."
    response = say(client, created, "What is your refund policy?")
    assert response.status_code == 200
    body = response.json()
    assert body["customer_message"]["role"] == "customer"
    ai = body["ai_message"]
    assert ai["role"] == "ai" and ai["grounded"] is True
    assert ai["content"] == "You can request a refund within 30 days [1]."
    assert ai["sources"][0]["filename"] == "refunds.txt" and ai["sources"][0]["ref"] == 1

    stored = [history_msg["role"] for history_msg in history(client, created)["messages"]]
    assert stored == ["customer", "ai"]
    row = db_session.query(Message).filter_by(role="ai").one()
    assert row.latency_ms is not None and row.latency_ms >= 0
    assert row.business_id == db_session.query(Conversation).one().business_id


def test_unanswerable_question_gets_the_fallback_and_is_flagged(client, db_session, ai_services):
    _, _, created = new_chat(client)
    ai = say(client, created, "Do you offer zebra grooming?").json()["ai_message"]
    assert ai["content"] == DEFAULT_FALLBACK
    assert ai["grounded"] is False and ai["sources"] is None
    assert ai_services.llm.calls == []
    assert db_session.query(Message).filter_by(role="ai", grounded=False).count() == 1


def test_context_is_kept_across_messages(client, ai_services):
    _, _, created = new_chat(client)
    ai_services.llm._reply = "Refunds are accepted within 30 days [1]."
    say(client, created, "What is your refund policy?")
    # "How long?" is only answerable because the previous question is used.
    second = say(client, created, "How long?").json()["ai_message"]
    assert second["grounded"] is True and second["sources"][0]["filename"] == "refunds.txt"
    prompt = ai_services.llm.calls[-1]
    assert [m["role"] for m in prompt] == ["system", "user", "assistant", "user"]
    assert prompt[1]["content"] == "What is your refund policy?"
    assert prompt[2]["content"] == "Refunds are accepted within 30 days [1]."
    assert prompt[3]["content"] == "How long?"


def test_history_window_is_limited(client, ai_services, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "chat_history_messages", 2)
    _, _, created = new_chat(client)
    ai_services.llm._reply = "Refunds within 30 days [1]."
    for question in ("refund policy one", "refund policy two", "refund policy three"):
        say(client, created, question)
    prompt = ai_services.llm.calls[-1]
    assert [m["content"] for m in prompt[1:-1]] == ["refund policy two", "Refunds within 30 days [1]."]


def test_conversations_are_independent(client, ai_services):
    business, slug, first = new_chat(client)
    second = start(client, slug).json()
    ai_services.llm._reply = "ok [1]"
    say(client, first, "refund policy details")
    say(client, second, "shipping delivery days")
    assert [m["content"] for m in history(client, first)["messages"]][0] == "refund policy details"
    assert [m["content"] for m in history(client, second)["messages"]][0] == "shipping delivery days"
    prompt = ai_services.llm.calls[-1]
    assert all("refund policy details" not in m["content"] for m in prompt[1:])


def test_message_validation(client):
    _, _, created = new_chat(client)
    for bad in ("", "   ", "x" * 2001):
        assert say(client, created, bad).status_code == 422
    assert history(client, created)["messages"] == []


def test_conversation_message_cap(client, monkeypatch, ai_services):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_messages_per_conversation", 4)
    _, _, created = new_chat(client)
    ai_services.llm._reply = "ok [1]"
    assert say(client, created, "refund policy").status_code == 200
    assert say(client, created, "refund policy again").status_code == 200  # 4 messages stored
    assert say(client, created, "one more").status_code == 429
    assert len(history(client, created)["messages"]) == 4


# ------------------------------------------------------------------- human handling


def test_ai_stays_silent_while_a_human_handles_the_conversation(client, db_session, ai_services):
    _, _, created = new_chat(client)
    conversation = db_session.query(Conversation).one()
    conversation.handler = ConversationHandler.HUMAN
    db_session.commit()
    body = say(client, created, "refund policy please").json()
    assert body["ai_message"] is None and body["customer_message"]["content"] == "refund policy please"
    assert ai_services.llm.calls == []
    assert history(client, created)["handler"] == "human"


# ---------------------------------------------------------------------- failures


def test_unconfigured_llm_returns_503_but_keeps_the_customer_message(client, monkeypatch):
    _, _, created = new_chat(client)

    def missing():
        raise ProviderNotConfiguredError("The AI language model is not configured. Please contact the administrator.")

    monkeypatch.setattr(factory, "get_llm_provider", missing)
    response = say(client, created, "What is your refund policy?")
    assert response.status_code == 503 and "not configured" in response.json()["detail"]
    assert [m["role"] for m in history(client, created)["messages"]] == ["customer"]


def test_provider_failure_returns_502_and_no_ai_message(client, ai_services):
    _, _, created = new_chat(client)

    def explode(messages):
        raise ProviderError("The AI provider timed out")

    ai_services.llm._reply = explode
    assert say(client, created, "refund policy").status_code == 502
    assert [m["role"] for m in history(client, created)["messages"]] == ["customer"]


def test_deleting_the_business_deletes_its_conversations(client, db_session):
    business, _, created = new_chat(client)
    say(client, created, "refund policy")
    client.delete(f"/api/v1/businesses/{business}", headers=auth_headers())
    assert db_session.query(Conversation).count() == 0
    assert db_session.query(Message).count() == 0
