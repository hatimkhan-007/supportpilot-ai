"""Embedding and indexing of document chunks (the ingestion half of RAG)."""

from dataclasses import dataclass

from app.rag import factory
from app.rag.vector_store import VectorRecord


@dataclass(frozen=True)
class ChunkToIndex:
    chunk_index: int
    content: str


def vector_id(document_id: int, chunk_index: int) -> str:
    return f"{document_id}:{chunk_index}"


def embed_chunks(chunks: list[ChunkToIndex]) -> list[list[float]]:
    """Embed chunk texts. Done before any DB write so no transaction is held
    open during network calls."""
    return factory.get_embedding_provider().embed([c.content for c in chunks])


def store_chunk_vectors(
    *,
    business_id: int,
    knowledge_base_id: int,
    document_id: int,
    filename: str,
    chunks: list[ChunkToIndex],
    embeddings: list[list[float]],
) -> None:
    """Replace the document's vectors with the supplied ones (idempotent)."""
    store = factory.get_vector_store()
    store.delete_document(business_id, document_id)
    store.upsert(
        business_id,
        [
            VectorRecord(
                id=vector_id(document_id, chunk.chunk_index),
                embedding=embedding,
                text=chunk.content,
                metadata={
                    "document_id": document_id,
                    "knowledge_base_id": knowledge_base_id,
                    "chunk_index": chunk.chunk_index,
                    "filename": filename,
                },
            )
            for chunk, embedding in zip(chunks, embeddings, strict=True)
        ],
    )


def remove_document_vectors(business_id: int, document_id: int) -> None:
    factory.get_vector_store().delete_document(business_id, document_id)


def remove_business_vectors(business_id: int) -> None:
    factory.get_vector_store().delete_business(business_id)
