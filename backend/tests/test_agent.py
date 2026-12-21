from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.rag import factory
from app.rag.prompt import DEFAULT_FALLBACK
from tests.conftest import auth_headers
from tests.rag_helpers import business_with_docs
from tests.test_knowledge_bases import make_business


def agent_url(business, suffix=""):
    return f"/api/v1/businesses/{business}/agent/{suffix}"


def preview(client, business, question, user="alice"):
    return client.post(agent_url(business, "preview"), json={"question": question}, headers=auth_headers(user))


# ----------------------------------------------------------------- configuration


def test_defaults_are_created_on_first_read(client):
    business = make_business(client)
    body = client.get(agent_url(business), headers=auth_headers()).json()
    assert body["business_id"] == business
    assert body["agent_name"] == "Support Assistant"
    assert body["fallback_message"] == DEFAULT_FALLBACK
    assert body["instructions"] is None


def test_defaults_are_created_only_once(client, db_session):
    from app.models.agent_config import AgentConfig

    business = make_business(client)
    for _ in range(3):
        client.get(agent_url(business), headers=auth_headers())
    assert db_session.query(AgentConfig).count() == 1


def test_update_is_partial_and_persisted(client):
    business = make_business(client)
    response = client.patch(
        agent_url(business),
        json={"agent_name": "  Aria ", "instructions": "Be warm and brief."},
        headers=auth_headers(),
    )
    assert response.status_code == 200
    body = client.get(agent_url(business), headers=auth_headers()).json()
    assert body["agent_name"] == "Aria"
    assert body["instructions"] == "Be warm and brief."
    assert body["greeting"] == "Hi! How can I help you today?"  # untouched


def test_instructions_can_be_cleared(client):
    business = make_business(client)
    client.patch(agent_url(business), json={"instructions": "x"}, headers=auth_headers())
    body = client.patch(agent_url(business), json={"instructions": None}, headers=auth_headers()).json()
    assert body["instructions"] is None


def test_update_validation(client):
    business = make_business(client)
    for bad in ({"agent_name": ""}, {"agent_name": None}, {"fallback_message": None}, {"instructions": "x" * 2001}):
        assert client.patch(agent_url(business), json=bad, headers=auth_headers()).status_code == 422


def test_configuration_is_private_to_the_owner(client):
    business = make_business(client, "alice")
    bob = auth_headers("bob")
    assert client.get(agent_url(business), headers=bob).status_code == 404
    assert client.patch(agent_url(business), json={"agent_name": "Evil"}, headers=bob).status_code == 404
    assert client.get(agent_url(business), headers=auth_headers("alice")).json()["agent_name"] == "Support Assistant"


def test_configuration_is_deleted_with_the_business(client, db_session):
    from app.models.agent_config import AgentConfig

    business = make_business(client)
    client.get(agent_url(business), headers=auth_headers())
    client.delete(f"/api/v1/businesses/{business}", headers=auth_headers())
    assert db_session.query(AgentConfig).count() == 0


def test_requires_authentication(client):
    assert client.get("/api/v1/businesses/1/agent/").status_code in (401, 403)
    assert client.post("/api/v1/businesses/1/agent/preview", json={"question": "hi"}).status_code in (401, 403)


# ------------------------------------------------------------------------ preview


def test_preview_returns_grounded_answer_with_sources(client, ai_services):
    business, _, _ = business_with_docs(client)
    ai_services.llm._reply = "Refunds are accepted within 30 days [1]."
    response = preview(client, business, "What is your refund policy?")
    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True
    assert body["answer"] == "Refunds are accepted within 30 days [1]."
    assert body["sources"][0]["filename"] == "refunds.txt"
    assert set(body["sources"][0]) == {"ref", "document_id", "filename", "chunk_index", "snippet", "score"}


def test_preview_uses_the_configured_agent_profile(client, ai_services):
    business, _, _ = business_with_docs(client)
    client.patch(
        agent_url(business),
        json={"agent_name": "Aria", "instructions": "Always sign off with Cheers.", "fallback_message": "Ask a human."},
        headers=auth_headers(),
    )
    preview(client, business, "What is your refund policy?")
    system_prompt = ai_services.llm.calls[-1][0]["content"]
    assert "You are Aria" in system_prompt
    assert "Always sign off with Cheers." in system_prompt
    assert '"Acme"' in system_prompt and 'exactly this message and nothing else: "Ask a human."' in system_prompt


def test_preview_falls_back_when_nothing_relevant(client, ai_services):
    business, _, _ = business_with_docs(client)
    client.patch(agent_url(business), json={"fallback_message": "Please call 555-0100."}, headers=auth_headers())
    body = preview(client, business, "Do you offer zebra grooming?").json()
    assert body == {"answer": "Please call 555-0100.", "grounded": False, "sources": []}
    assert ai_services.llm.calls == []


def test_preview_cannot_use_another_users_knowledge(client):
    business_with_docs(client, "alice")
    bobs = make_business(client, "bob", "Bobs")
    body = preview(client, bobs, "What is your refund policy?", user="bob").json()
    assert body["grounded"] is False
    assert preview(client, 1, "refund policy", user="bob").status_code == 404


def test_preview_validation(client):
    business = make_business(client)
    assert preview(client, business, "").status_code == 422
    assert preview(client, business, "   ").status_code == 422
    assert preview(client, business, "x" * 2001).status_code == 422


def test_preview_reports_unconfigured_llm_as_503(client, monkeypatch):
    business, _, _ = business_with_docs(client)

    def missing():
        raise ProviderNotConfiguredError("The AI language model is not configured. Please contact the administrator.")

    monkeypatch.setattr(factory, "get_llm_provider", missing)
    response = preview(client, business, "What is your refund policy?")
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


def test_preview_reports_provider_failure_as_502(client, ai_services):
    business, _, _ = business_with_docs(client)

    def explode(messages):
        raise ProviderError("The AI provider timed out")

    ai_services.llm._reply = explode
    response = preview(client, business, "What is your refund policy?")
    assert response.status_code == 502 and response.json()["detail"] == "The AI provider timed out"
