import chromadb
import pytest

from app.core.exceptions import VectorStoreError
from app.rag.chroma_store import ChromaVectorStore
from app.rag.vector_store import VectorRecord


@pytest.fixture()
def store(tmp_path):
    return ChromaVectorStore(path=str(tmp_path / "chroma"), embedding_model="model-a")


def rec(id_, vector, text="t", document_id=1, **meta):
    return VectorRecord(id=id_, embedding=vector, text=text, metadata={"document_id": document_id, **meta})


def test_query_returns_best_match_first_with_cosine_score(store):
    store.upsert(1, [rec("a", [1, 0, 0]), rec("b", [0, 1, 0]), rec("c", [0.7, 0.7, 0])])
    hits = store.query(1, [1, 0, 0], top_k=3)
    assert [h.id for h in hits] == ["a", "c", "b"]
    assert hits[0].score == pytest.approx(1.0, abs=1e-3)
    assert hits[1].score == pytest.approx(0.707, abs=1e-2)
    assert hits[2].score == pytest.approx(0.0, abs=1e-3)


def test_top_k_limits_results(store):
    store.upsert(1, [rec(str(i), [1, i, 0]) for i in range(6)])
    assert len(store.query(1, [1, 0, 0], top_k=2)) == 2


def test_query_on_empty_store_returns_nothing(store):
    assert store.query(1, [1, 0, 0], top_k=5) == []


def test_upsert_is_idempotent(store):
    store.upsert(1, [rec("a", [1, 0, 0], text="old")])
    store.upsert(1, [rec("a", [1, 0, 0], text="new")])
    hits = store.query(1, [1, 0, 0], top_k=5)
    assert [(h.id, h.text) for h in hits] == [("a", "new")]


def test_businesses_are_isolated(store):
    store.upsert(1, [rec("a", [1, 0, 0], text="secret of business one")])
    store.upsert(2, [rec("a", [1, 0, 0], text="business two data")])
    assert [h.text for h in store.query(1, [1, 0, 0], 5)] == ["secret of business one"]
    assert [h.text for h in store.query(2, [1, 0, 0], 5)] == ["business two data"]
    assert store.query(3, [1, 0, 0], 5) == []


def test_record_metadata_cannot_override_tenant(store):
    store.upsert(1, [rec("a", [1, 0, 0], business_id=999)])
    (hit,) = store.query(1, [1, 0, 0], 5)
    assert hit.metadata["business_id"] == 1


def test_business_one_does_not_match_business_twelve(store):
    store.upsert(12, [rec("a", [1, 0, 0])])
    store.upsert(1, [rec("b", [1, 0, 0])])
    store.delete_business(1)
    assert [h.id for h in store.query(12, [1, 0, 0], 5)] == ["a"]


def test_delete_document_removes_only_that_document(store):
    store.upsert(1, [rec("1:0", [1, 0, 0], document_id=1), rec("2:0", [0, 1, 0], document_id=2)])
    store.delete_document(1, 1)
    assert [h.id for h in store.query(1, [1, 1, 0], 5)] == ["2:0"]


def test_delete_document_cannot_touch_another_business(store):
    store.upsert(1, [rec("1:0", [1, 0, 0], document_id=1)])
    store.upsert(2, [rec("1:0", [1, 0, 0], document_id=1)])
    store.delete_document(2, 1)
    assert len(store.query(1, [1, 0, 0], 5)) == 1


def test_delete_business_removes_everything(store):
    store.upsert(1, [rec("a", [1, 0, 0])])
    store.delete_business(1)
    assert store.query(1, [1, 0, 0], 5) == []


def test_embedding_models_use_separate_namespaces(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path / "shared"))
    old = ChromaVectorStore("", "model-a", client=client)
    new = ChromaVectorStore("", "model-b", client=client)
    old.upsert(1, [rec("a", [1, 0, 0])])
    # A different model (possibly different dimensions) never sees old vectors...
    assert new.query(1, [1, 0, 0, 0], 5) == []
    new.upsert(1, [rec("b", [1, 0, 0, 0])])
    # ...and deleting a document / business clears every model's vectors.
    new.delete_business(1)
    assert old.query(1, [1, 0, 0], 5) == []


def test_dimension_mismatch_is_a_clean_error(store):
    store.upsert(1, [rec("a", [1, 0, 0])])
    with pytest.raises(VectorStoreError):
        store.query(1, [1, 0], 5)
    with pytest.raises(VectorStoreError):
        store.upsert(1, [rec("z", [1, 0])])


def test_data_persists_across_client_instances(tmp_path):
    path = str(tmp_path / "persist")
    ChromaVectorStore(path, "m").upsert(1, [rec("a", [1, 0, 0], text="durable")])
    assert [h.text for h in ChromaVectorStore(path, "m").query(1, [1, 0, 0], 5)] == ["durable"]
