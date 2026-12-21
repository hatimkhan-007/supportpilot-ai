"""ChromaDB-backed vector store (embedded, persisted to local disk).

Layout: one collection per (business, embedding model). Including the model
in the collection name means switching embedding models can never mix vectors
of different dimensions; documents just need to be reprocessed.
"""

import hashlib
import logging
import re

import chromadb
from chromadb.errors import ChromaError

from app.core.exceptions import VectorStoreError
from app.rag.vector_store import VectorHit, VectorRecord, VectorStore

logger = logging.getLogger(__name__)


def _model_slug(model: str) -> str:
    readable = re.sub(r"[^a-zA-Z0-9]+", "-", model).strip("-")[:30] or "model"
    digest = hashlib.sha1(model.encode()).hexdigest()[:6]
    return f"{readable}-{digest}"


class ChromaVectorStore(VectorStore):
    def __init__(self, path: str, embedding_model: str, client: "chromadb.ClientAPI | None" = None) -> None:
        self._client = client or chromadb.PersistentClient(path=path)
        self._model_slug = _model_slug(embedding_model)

    # -- naming -------------------------------------------------------------

    @staticmethod
    def _prefix(business_id: int) -> str:
        # The trailing underscore keeps business 1 from matching business 12.
        return f"biz{int(business_id)}_"

    def _collection_name(self, business_id: int) -> str:
        return f"{self._prefix(business_id)}{self._model_slug}"

    def _collection(self, business_id: int):
        return self._client.get_or_create_collection(
            name=self._collection_name(business_id),
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,  # embeddings are always supplied explicitly
        )

    def _business_collections(self, business_id: int):
        prefix = self._prefix(business_id)
        return [c for c in self._client.list_collections() if c.name.startswith(prefix)]

    # -- VectorStore --------------------------------------------------------

    def upsert(self, business_id: int, records: list[VectorRecord]) -> None:
        if not records:
            return
        try:
            self._collection(business_id).upsert(
                ids=[r.id for r in records],
                embeddings=[r.embedding for r in records],
                documents=[r.text for r in records],
                metadatas=[{**r.metadata, "business_id": business_id} for r in records],
            )
        except ChromaError as exc:
            logger.error("Vector upsert failed: %s", type(exc).__name__)
            raise VectorStoreError("Could not store document embeddings") from exc

    def query(self, business_id: int, embedding: list[float], top_k: int) -> list[VectorHit]:
        try:
            collection = self._collection(business_id)
            count = collection.count()
            if count == 0:
                return []
            result = collection.query(
                query_embeddings=[embedding],
                n_results=min(top_k, count),
                where={"business_id": business_id},
                include=["documents", "metadatas", "distances"],
            )
        except ChromaError as exc:
            logger.error("Vector query failed: %s", type(exc).__name__)
            raise VectorStoreError("Could not search the knowledge base") from exc

        hits = [
            VectorHit(id=i, text=doc, metadata=dict(meta or {}), score=1.0 - float(dist))
            for i, doc, meta, dist in zip(
                result["ids"][0],
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0],
            )
        ]
        return sorted(hits, key=lambda h: h.score, reverse=True)

    def delete_document(self, business_id: int, document_id: int) -> None:
        try:
            for collection in self._business_collections(business_id):
                collection.delete(
                    where={"$and": [{"business_id": business_id}, {"document_id": document_id}]}
                )
        except ChromaError as exc:
            logger.error("Vector delete failed: %s", type(exc).__name__)
            raise VectorStoreError("Could not remove document embeddings") from exc

    def delete_business(self, business_id: int) -> None:
        try:
            for collection in self._business_collections(business_id):
                self._client.delete_collection(collection.name)
        except ChromaError as exc:
            logger.error("Vector delete failed: %s", type(exc).__name__)
            raise VectorStoreError("Could not remove business embeddings") from exc
