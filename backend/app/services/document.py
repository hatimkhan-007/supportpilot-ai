import logging

from fastapi import UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.document import Document, DocumentStatus
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_base import KnowledgeBase
from app.rag import indexing
from app.rag.chunking import split_text
from app.rag.extraction import extract_text
from app.rag.text_cleaning import clean_text
from app.services import file_storage

logger = logging.getLogger(__name__)


def create_document(db: Session, knowledge_base: KnowledgeBase, upload: UploadFile) -> Document:
    """Validate and store an upload, then process it.

    Invalid uploads (type, size, signature) are rejected before anything is
    persisted. If the file is valid but its text cannot be extracted, the
    document is kept with status ``failed`` and an explanatory message.
    """
    stored = file_storage.save_upload(upload, knowledge_base.business_id)
    document = Document(
        knowledge_base_id=knowledge_base.id,
        business_id=knowledge_base.business_id,
        original_filename=file_storage.sanitize_filename(upload.filename),
        storage_path=stored.relative_path,
        extension=stored.extension,
        content_type=stored.content_type,
        file_size=stored.size,
        status=DocumentStatus.PENDING,
    )
    try:
        db.add(document)
        db.commit()
    except Exception:
        db.rollback()
        file_storage.delete_file(stored.relative_path)
        raise
    db.refresh(document)
    return process_document(db, document)


def process_document(db: Session, document: Document) -> Document:
    """Extract, clean, chunk, embed and index a document.

    Ordering matters:
    1. embeddings are computed first, so no DB transaction is held open during
       network calls;
    2. vectors are stored before the DB commit, so a ``ready`` document always
       has vectors;
    3. chunks and status change in one commit, so a document is never left
       half-processed. Any failure marks the document ``failed``.
    """
    document.status = DocumentStatus.PROCESSING
    document.error_message = None
    db.commit()

    settings = get_settings()
    try:
        raw_text = extract_text(
            file_storage.resolve_storage_path(document.storage_path), document.extension
        )
        text = clean_text(raw_text)
        chunks = split_text(text, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            raise AppError("The document contains no usable text")

        to_index = [indexing.ChunkToIndex(c.index, c.content) for c in chunks]
        embeddings = indexing.embed_chunks(to_index)
        indexing.store_chunk_vectors(
            business_id=document.business_id,
            knowledge_base_id=document.knowledge_base_id,
            document_id=document.id,
            filename=document.original_filename,
            chunks=to_index,
            embeddings=embeddings,
        )

        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        db.add_all(
            DocumentChunk(
                document_id=document.id,
                business_id=document.business_id,
                chunk_index=chunk.index,
                content=chunk.content,
                char_count=chunk.char_count,
            )
            for chunk in chunks
        )
        document.char_count = len(text)
        document.chunk_count = len(chunks)
        document.status = DocumentStatus.READY
        db.commit()
    except AppError as exc:
        _mark_failed(db, document, exc.detail)
    except Exception as exc:
        # Never log document content; the type and id are enough to debug.
        logger.exception("Unexpected error processing document %s (%s)", document.id, type(exc).__name__)
        _mark_failed(db, document, "An unexpected error occurred while processing the document")

    db.refresh(document)
    return document


def _mark_failed(db: Session, document: Document, message: str) -> None:
    db.rollback()
    try:
        # Don't leave vectors behind for a document that is not ready.
        indexing.remove_document_vectors(document.business_id, document.id)
    except AppError:
        logger.warning("Could not clean up vectors for failed document %s", document.id)
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    document.status = DocumentStatus.FAILED
    document.error_message = message
    document.char_count = 0
    document.chunk_count = 0
    db.commit()


def list_documents(db: Session, knowledge_base: KnowledgeBase) -> list[Document]:
    return list(
        db.scalars(
            select(Document)
            .where(
                Document.knowledge_base_id == knowledge_base.id,
                Document.business_id == knowledge_base.business_id,
            )
            .order_by(Document.created_at.desc(), Document.id.desc())
        )
    )


def get_knowledge_base_document(
    db: Session, knowledge_base: KnowledgeBase, document_id: int
) -> Document | None:
    return db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.knowledge_base_id == knowledge_base.id,
            Document.business_id == knowledge_base.business_id,
        )
    )


def list_chunks(
    db: Session, document: Document, limit: int = 50, offset: int = 0
) -> list[DocumentChunk]:
    return list(
        db.scalars(
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document.id,
                DocumentChunk.business_id == document.business_id,
            )
            .order_by(DocumentChunk.chunk_index)
            .limit(limit)
            .offset(offset)
        )
    )


def delete_document(db: Session, document: Document) -> None:
    """Delete the document's vectors, the document and chunks (DB cascade), and its file.

    Vectors go first: if the vector store is unavailable the whole deletion
    fails visibly instead of leaving deleted content searchable.
    """
    storage_path = document.storage_path
    indexing.remove_document_vectors(document.business_id, document.id)
    db.delete(document)
    db.commit()
    file_storage.delete_file(storage_path)
