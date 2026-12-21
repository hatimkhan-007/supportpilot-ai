import pytest

from app.core.exceptions import ProviderError
from app.rag.llm import ChatMessage
from app.rag.pipeline import answer_question, build_retrieval_query, finalize_answer, prepare_answer
from app.rag.prompt import AgentProfile
from tests.rag_helpers import PRICING, REFUND, business_with_docs


def ask(db, business, question, *, profile=None, history=None):
    return answer_question(
        db, business_id=business, business_name="Acme", question=question,
        profile=profile or AgentProfile(), history=history,
    )


def test_grounded_answer_uses_retrieved_context_and_returns_sources(client, db_session, ai_services):
    business, _, (refund, _) = business_with_docs(client)
    ai_services.llm._reply = "You can request a refund within 30 days [1]."
    result = ask(db_session, business, "What is your refund policy?")

    assert result.grounded is True
    assert result.answer == "You can request a refund within 30 days [1]."
    assert [(s.ref, s.document_id, s.filename) for s in result.sources] == [(1, refund["id"], "refunds.txt")]
    assert "30 days" in result.sources[0].snippet
    # The model was actually given the business's text as context.
    (messages,) = ai_services.llm.calls
    assert "within 30 days of purchase" in messages[0]["content"]
    assert messages[-1] == {"role": "user", "content": "What is your refund policy?"}


def test_no_relevant_knowledge_returns_fallback_without_calling_the_llm(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    result = ask(db_session, business, "Do you sell gift cards for the parking garage?")
    assert result.grounded is False and result.sources == []
    assert result.answer == AgentProfile().fallback_message
    assert ai_services.llm.calls == []  # nothing for the model to hallucinate from


def test_custom_fallback_message_is_returned(client, db_session):
    business, _, _ = business_with_docs(client)
    profile = AgentProfile(fallback_message="Call us on 555-0100.")
    assert ask(db_session, business, "unrelated zebra question", profile=profile).answer == "Call us on 555-0100."


def test_knowledge_base_without_documents_falls_back(client, db_session, ai_services):
    from tests.test_knowledge_bases import make_business

    result = ask(db_session, make_business(client), "What is your refund policy?")
    assert result.grounded is False and ai_services.llm.calls == []


def test_model_reporting_no_answer_is_treated_as_ungrounded(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    fallback = AgentProfile().fallback_message
    ai_services.llm._reply = fallback
    result = ask(db_session, business, "refund policy details")
    assert result.grounded is False and result.sources == [] and result.answer == fallback


def test_only_cited_sources_are_returned(client, db_session, ai_services):
    import re

    business, _, _ = business_with_docs(client)

    def cite_the_shipping_passage(messages):
        number = re.search(r"\[(\d+)\] Source: shipping\.txt", messages[0]["content"]).group(1)
        return f"Shipping takes 3 to 5 days [{number}]."

    ai_services.llm._reply = cite_the_shipping_passage
    result = ask(db_session, business, "refund policy shipping delivery days")
    assert len(result.sources) == 1
    assert result.sources[0].filename == "shipping.txt"


def test_uncited_answer_lists_all_context_passages_as_sources(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    ai_services.llm._reply = "A plain answer without markers."
    result = ask(db_session, business, "refund policy shipping delivery")
    assert result.grounded is True and len(result.sources) >= 1


def test_out_of_range_citations_are_ignored(client, db_session, ai_services):
    business, _, _ = business_with_docs(client, docs={"refunds.txt": REFUND})
    ai_services.llm._reply = "Refunds take 30 days [7] [1]."
    result = ask(db_session, business, "refund policy")
    assert [s.ref for s in result.sources] == [1]


def test_answers_never_use_another_businesses_documents(client, db_session, ai_services):
    mine, _, _ = business_with_docs(client, "alice", "Mine", docs={"refunds.txt": REFUND})
    business_with_docs(client, "bob", "Theirs", docs={"pricing.txt": PRICING})
    result = ask(db_session, mine, "How much does the premium subscription cost per month?")
    assert result.grounded is False
    assert ai_services.llm.calls == []


def test_llm_failure_propagates_as_provider_error(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)

    def explode(messages):
        raise ProviderError("The AI provider timed out")

    ai_services.llm._reply = explode
    with pytest.raises(ProviderError):
        ask(db_session, business, "refund policy")


def test_follow_up_questions_are_retrieved_using_the_previous_question(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    history: list[ChatMessage] = [
        {"role": "user", "content": "What is your refund policy?"},
        {"role": "assistant", "content": "Refunds within 30 days."},
    ]
    # "How long?" alone has no usable keywords; with history it finds the refund passage.
    assert ask(db_session, business, "How long?").grounded is False
    ai_services.llm._reply = "30 days [1]"
    followed = ask(db_session, business, "How long?", history=history)
    assert followed.grounded is True and followed.sources[0].filename == "refunds.txt"
    assert history[0]["content"] in ai_services.llm.calls[-1][1]["content"]


def test_retrieval_query_building():
    assert build_retrieval_query("How long?", None) == "How long?"
    history = [{"role": "user", "content": "Refunds?"}, {"role": "assistant", "content": "Yes"}]
    assert build_retrieval_query("How long?", history) == "Refunds?\nHow long?"


def test_prepare_then_finalize_supports_streaming_callers(client, db_session):
    business, _, _ = business_with_docs(client)
    prepared = prepare_answer(
        db_session, business_id=business, business_name="Acme",
        question="refund policy", profile=AgentProfile(),
    )
    assert prepared.messages is not None and prepared.chunks
    final = finalize_answer(prepared, "Refunds within 30 days [1]")
    assert final.grounded and final.sources[0].ref == 1


def test_overlong_questions_are_truncated(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    ai_services.llm._reply = "ok [1]"
    ask(db_session, business, "refund policy " * 500)  # 7500 on-topic characters
    assert len(ai_services.llm.calls[-1][-1]["content"]) <= 2000
