"""Semantic retrieval of relevant chunks for a customer question."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document, DocumentStatus
from app.rag import factory


@dataclass(frozen=True)
class RetrievedChunk:
    document_id: int
    knowledge_base_id: int
    filename: str
    chunk_index: int
    text: str
    score: float


def retrieve(
    db: Session,
    business_id: int,
    query: str,
    *,
    top_k: int | None = None,
    similarity_threshold: float | None = None,
) -> list[RetrievedChunk]:
    """Return the chunks of ``business_id`` most relevant to ``query``.

    Only chunks at or above the similarity threshold are returned, so an
    unrelated question yields an empty list rather than the "least bad" match.
    Each hit is also checked against the database: vectors whose document no
    longer exists (or is not ready) are dropped, which keeps deleted content
    from ever being served.
    """
    settings = get_settings()
    top_k = top_k or settings.retrieval_top_k
    threshold = (
        settings.retrieval_similarity_threshold
        if similarity_threshold is None
        else similarity_threshold
    )

    query = query.strip()
    if not query:
        return []

    query_embedding = factory.get_embedding_provider().embed_query(query)
    hits = [
        h
        for h in factory.get_vector_store().query(business_id, query_embedding, top_k)
        if h.score >= threshold
    ]
    if not hits:
        return []

    document_ids = {int(h.metadata["document_id"]) for h in hits}
    valid_ids = set(
        db.scalars(
            select(Document.id).where(
                Document.id.in_(document_ids),
                Document.business_id == business_id,
                Document.status == DocumentStatus.READY,
            )
        )
    )

    return [
        RetrievedChunk(
            document_id=int(h.metadata["document_id"]),
            knowledge_base_id=int(h.metadata.get("knowledge_base_id", 0)),
            filename=str(h.metadata.get("filename", "")),
            chunk_index=int(h.metadata.get("chunk_index", 0)),
            text=h.text,
            score=h.score,
        )
        for h in hits
        if int(h.metadata["document_id"]) in valid_ids
    ]
