from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.models.conversation import Conversation, ConversationHandler
from app.models.message import Message
from app.rag import factory
from app.rag.llm import LLMProvider
from app.rag.prompt import DEFAULT_FALLBACK
from tests.chat_helpers import chat_url, new_chat, parse_sse, say, token_headers


class FailsMidStream(LLMProvider):
    model = "flaky"

    def complete(self, messages, **kw):
        raise ProviderError("The AI provider timed out")

    def stream(self, messages, **kw):
        yield "Refunds are "
        raise ProviderError("The AI provider could not be reached")


def test_stream_emits_events_in_order_and_persists_the_reply(client, db_session, ai_services):
    _, _, created = new_chat(client)
    ai_services.llm._reply = "You can request a refund within 30 days [1]."
    response = say(client, created, "What is your refund policy?", stream=True)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    events = parse_sse(response.text)
    names = [name for name, _ in events]
    assert names[0] == "customer_message" and names[-1] == "done"
    assert set(names[1:-1]) == {"token"} and len(names) > 3

    streamed = "".join(data["text"] for name, data in events if name == "token")
    done = events[-1][1]["ai_message"]
    assert streamed == done["content"] == "You can request a refund within 30 days [1]."
    assert done["grounded"] is True and done["sources"][0]["filename"] == "refunds.txt"

    stored = db_session.query(Message).filter_by(role="ai").one()
    assert stored.content == done["content"] and stored.latency_ms is not None


def test_stream_of_unanswerable_question_sends_the_fallback_without_calling_the_llm(client, ai_services):
    _, _, created = new_chat(client)
    events = parse_sse(say(client, created, "Do you offer zebra grooming?", stream=True).text)
    assert [n for n, _ in events] == ["customer_message", "token", "done"]
    assert events[1][1]["text"] == DEFAULT_FALLBACK
    assert events[2][1]["ai_message"]["grounded"] is False
    assert ai_services.llm.calls == []


def test_stream_keeps_conversation_context(client, ai_services):
    _, _, created = new_chat(client)
    ai_services.llm._reply = "Within 30 days [1]."
    say(client, created, "What is your refund policy?", stream=True)
    events = parse_sse(say(client, created, "How long?", stream=True).text)
    assert events[-1][1]["ai_message"]["grounded"] is True
    assert [m["role"] for m in ai_services.llm.calls[-1]] == ["system", "user", "assistant", "user"]


def test_stream_during_human_handling_sends_no_ai_reply(client, db_session, ai_services):
    _, _, created = new_chat(client)
    db_session.query(Conversation).one().handler = ConversationHandler.HUMAN
    db_session.commit()
    events = parse_sse(say(client, created, "refund policy", stream=True).text)
    assert [n for n, _ in events] == ["customer_message", "done"]
    assert events[-1][1] == {"ai_message": None}
    assert ai_services.llm.calls == []


def test_midstream_failure_sends_an_error_and_stores_no_partial_reply(client, db_session, monkeypatch):
    _, _, created = new_chat(client)
    monkeypatch.setattr(factory, "get_llm_provider", lambda: FailsMidStream())
    events = parse_sse(say(client, created, "What is your refund policy?", stream=True).text)
    names = [n for n, _ in events]
    assert names == ["customer_message", "token", "error"]
    assert events[-1][1] == {"detail": "The AI provider could not be reached"}
    assert db_session.query(Message).filter_by(role="ai").count() == 0
    assert db_session.query(Message).filter_by(role="customer").count() == 1


def test_unconfigured_llm_is_reported_as_an_error_event(client, monkeypatch):
    _, _, created = new_chat(client)

    def missing():
        raise ProviderNotConfiguredError("The AI language model is not configured. Please contact the administrator.")

    monkeypatch.setattr(factory, "get_llm_provider", missing)
    events = parse_sse(say(client, created, "What is your refund policy?", stream=True).text)
    assert events[-1][0] == "error" and "not configured" in events[-1][1]["detail"]


def test_unexpected_errors_do_not_leak_details(client, ai_services):
    _, _, created = new_chat(client)

    def boom(messages):
        raise RuntimeError("secret internal detail: db password=hunter2")

    ai_services.llm._reply = boom
    events = parse_sse(say(client, created, "What is your refund policy?", stream=True).text)
    assert events[-1] == ("error", {"detail": "An unexpected error occurred"})
    assert "hunter2" not in str(events)


def test_rejections_happen_before_the_stream_starts(client):
    _, _, created = new_chat(client)
    url = chat_url(f"conversations/{created['conversation_id']}/messages/stream")
    assert client.post(url, json={"content": "hi"}).status_code == 401
    assert client.post(url, json={"content": ""}, headers=token_headers(created)).status_code == 422
    assert client.post(url, json={"content": "hi"}, headers={"X-Conversation-Token": "wrong"}).status_code == 404


def test_stream_respects_the_message_cap(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_messages_per_conversation", 2)
    _, _, created = new_chat(client)
    assert say(client, created, "refund policy", stream=True).status_code == 200
    assert say(client, created, "refund policy", stream=True).status_code == 429
