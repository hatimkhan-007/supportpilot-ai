from app.rag import factory
from app.rag.retrieval import retrieve
from app.rag.vector_store import VectorRecord
from tests.rag_helpers import PRICING, REFUND, SHIPPING, business_with_docs


def test_returns_the_relevant_chunk(client, db_session):
    business, _, (refund, _) = business_with_docs(client)
    results = retrieve(db_session, business, "What is your refund policy?")
    assert results and results[0].document_id == refund["id"]
    assert results[0].filename == "refunds.txt"
    assert "30 days" in results[0].text
    assert 0.3 <= results[0].score <= 1.0


def test_ranks_by_relevance(client, db_session):
    business, _, (_, shipping) = business_with_docs(client)
    results = retrieve(db_session, business, "shipping delivery days", similarity_threshold=0.0)
    assert results[0].document_id == shipping["id"]
    assert [r.score for r in results] == sorted((r.score for r in results), reverse=True)


def test_unrelated_question_returns_nothing(client, db_session):
    business, _, _ = business_with_docs(client)
    assert retrieve(db_session, business, "opening hours weekend parking") == []


def test_threshold_and_top_k_are_respected(client, db_session):
    business, _, _ = business_with_docs(client)
    assert len(retrieve(db_session, business, "refund shipping", similarity_threshold=0.0, top_k=1)) == 1
    assert retrieve(db_session, business, "refund policy", similarity_threshold=0.999) == []


def test_blank_query_does_not_call_the_embedding_service(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    before = len(ai_services.embedder.calls)
    assert retrieve(db_session, business, "   ") == []
    assert len(ai_services.embedder.calls) == before


def test_empty_knowledge_base_returns_nothing(client, db_session):
    from tests.test_knowledge_bases import make_business

    business = make_business(client)
    assert retrieve(db_session, business, "refund policy") == []


def test_never_returns_another_businesses_content(client, db_session):
    mine, _, _ = business_with_docs(client, "alice", "Mine", docs={"refunds.txt": REFUND})
    theirs, _, _ = business_with_docs(client, "bob", "Theirs", docs={"pricing.txt": PRICING})

    # Bob's pricing is only reachable from Bob's business, even for a perfect query.
    assert retrieve(db_session, mine, "premium subscription pricing monthly") == []
    own = retrieve(db_session, theirs, "premium subscription pricing monthly")
    assert own and "49 dollars" in own[0].text
    for chunk in retrieve(db_session, mine, "refund policy shipping pricing", similarity_threshold=0.0):
        assert "49 dollars" not in chunk.text


def test_vectors_of_deleted_documents_are_never_served(client, db_session, ai_services):
    """Even if a vector outlives its document, retrieval must not return it."""
    business, _, _ = business_with_docs(client, docs={"refunds.txt": REFUND})
    ghost = ai_services.embedder.embed_query("secret legacy warranty terms")
    ai_services.store.upsert(
        business,
        [VectorRecord("9999:0", ghost, "Secret legacy warranty terms", {"document_id": 9999, "filename": "ghost.txt"})],
    )
    assert retrieve(db_session, business, "secret legacy warranty terms") == []


def test_non_ready_documents_are_excluded(client, db_session):
    from app.models.document import Document, DocumentStatus

    business, _, (doc,) = business_with_docs(client, docs={"refunds.txt": REFUND})
    db_session.get(Document, doc["id"]).status = DocumentStatus.FAILED
    db_session.commit()
    assert retrieve(db_session, business, "refund policy") == []


def test_query_embedding_uses_the_configured_provider(client, db_session, ai_services):
    business, _, _ = business_with_docs(client)
    retrieve(db_session, business, "refund policy")
    assert ai_services.embedder.calls[-1] == ["refund policy"]
    assert factory.get_embedding_provider() is ai_services.embedder
