import pytest

from app.core.exceptions import ProviderNotConfiguredError, VectorStoreError
from app.rag import factory
from tests.conftest import auth_headers
from tests.fakes import FailingEmbedder
from tests.rag_helpers import REFUND, business_with_docs, ingest
from tests.test_documents import doc_url
from tests.test_knowledge_bases import kb_url


def vectors_for(store, business_id):
    return store.query(business_id, [1.0] + [0.0] * 255, top_k=50)


def test_upload_embeds_chunks_and_stores_vectors(client, ai_services):
    business, _, (doc, _) = business_with_docs(client)
    hits = ai_services.store.query(business, ai_services.embedder.embed_query("refund policy"), 5)
    assert hits and hits[0].metadata["document_id"] == doc["id"]
    assert hits[0].metadata["filename"] == "refunds.txt"
    assert hits[0].text.startswith("Our refund policy")
    # Chunk texts (not the query) were embedded for the two documents.
    assert sum(len(batch) for batch in ai_services.embedder.calls[:2]) == 2


def test_embedding_failure_marks_document_failed_without_leaving_data(client, db_session, monkeypatch, ai_services):
    from app.models.document_chunk import DocumentChunk

    monkeypatch.setattr(factory, "get_embedding_provider", lambda: FailingEmbedder())
    business, _, (doc,) = business_with_docs(client, docs={"a.txt": REFUND})
    assert doc["status"] == "failed"
    assert "timed out" in doc["error_message"]
    assert db_session.query(DocumentChunk).count() == 0
    assert ai_services.store.query(business, [1.0] * 256, 5) == []


def test_unconfigured_provider_fails_clearly(client, monkeypatch):
    def not_configured():
        raise ProviderNotConfiguredError("The AI embedding service is not configured. Please contact the administrator.")

    monkeypatch.setattr(factory, "get_embedding_provider", not_configured)
    _, _, (doc,) = business_with_docs(client, docs={"a.txt": REFUND})
    assert doc["status"] == "failed"
    assert "not configured" in doc["error_message"]


def test_reprocess_after_failure_indexes_the_document(client, monkeypatch, ai_services):
    good = factory.get_embedding_provider
    monkeypatch.setattr(factory, "get_embedding_provider", lambda: FailingEmbedder())
    business, kb, (doc,) = business_with_docs(client, docs={"a.txt": REFUND})
    assert doc["status"] == "failed"

    monkeypatch.setattr(factory, "get_embedding_provider", good)
    response = client.post(doc_url(business, kb, f"/{doc['id']}/reprocess"), headers=auth_headers())
    assert response.json()["status"] == "ready"
    assert len(ai_services.store.query(business, ai_services.embedder.embed_query("refund"), 5)) == 1


def test_reprocess_replaces_vectors_instead_of_duplicating(client, ai_services):
    business, kb, (doc,) = business_with_docs(client, docs={"a.txt": REFUND})
    client.post(doc_url(business, kb, f"/{doc['id']}/reprocess"), headers=auth_headers())
    assert len(vectors_for(ai_services.store, business)) == doc["chunk_count"]


def test_delete_document_removes_its_vectors_only(client, ai_services):
    business, kb, (refund, shipping) = business_with_docs(client)
    client.delete(doc_url(business, kb, f"/{refund['id']}"), headers=auth_headers())
    remaining = {h.metadata["document_id"] for h in vectors_for(ai_services.store, business)}
    assert remaining == {shipping["id"]}


def test_delete_knowledge_base_removes_vectors(client, ai_services):
    business, kb, _ = business_with_docs(client)
    client.delete(kb_url(business, kb), headers=auth_headers())
    assert vectors_for(ai_services.store, business) == []


def test_delete_business_removes_only_its_vectors(client, ai_services):
    first, _, _ = business_with_docs(client, name="One")
    second, _, _ = business_with_docs(client, name="Two")
    client.delete(f"/api/v1/businesses/{first}", headers=auth_headers())
    assert vectors_for(ai_services.store, first) == []
    assert len(vectors_for(ai_services.store, second)) == 2


def test_vector_store_outage_blocks_deletion_and_keeps_the_document(client, monkeypatch, ai_services):
    business, kb, (doc,) = business_with_docs(client, docs={"a.txt": REFUND})

    def boom(*args):
        raise VectorStoreError()

    monkeypatch.setattr(ai_services.store, "delete_document", boom)
    response = client.delete(doc_url(business, kb, f"/{doc['id']}"), headers=auth_headers())
    assert response.status_code == 503
    assert client.get(doc_url(business, kb, f"/{doc['id']}"), headers=auth_headers()).status_code == 200


def test_vectors_are_stored_per_business(client, ai_services):
    first, kb1, _ = business_with_docs(client, name="One", docs={"a.txt": REFUND})
    second, kb2, _ = business_with_docs(client, name="Two", docs={"b.txt": REFUND})
    ingest(client, first, kb1, "extra.txt", "Extra business one only content")
    assert len(vectors_for(ai_services.store, first)) == 2
    assert len(vectors_for(ai_services.store, second)) == 1
