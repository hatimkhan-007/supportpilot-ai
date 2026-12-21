from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)
from app.rag import indexing
from app.services import file_storage


def to_response(knowledge_base: KnowledgeBase, document_count: int) -> KnowledgeBaseResponse:
    response = KnowledgeBaseResponse.model_validate(knowledge_base)
    response.document_count = document_count
    return response


def count_documents(db: Session, knowledge_base_id: int) -> int:
    return db.scalar(
        select(func.count(Document.id)).where(Document.knowledge_base_id == knowledge_base_id)
    ) or 0


def create_knowledge_base(
    db: Session, business: Business, data: KnowledgeBaseCreate
) -> KnowledgeBase:
    knowledge_base = KnowledgeBase(
        business_id=business.id,
        title=data.title,
        description=data.description,
    )
    db.add(knowledge_base)
    db.commit()
    db.refresh(knowledge_base)
    return knowledge_base


def list_knowledge_bases(db: Session, business: Business) -> list[KnowledgeBaseResponse]:
    counts = dict(
        db.execute(
            select(Document.knowledge_base_id, func.count(Document.id))
            .where(Document.business_id == business.id)
            .group_by(Document.knowledge_base_id)
        ).all()
    )
    knowledge_bases = db.scalars(
        select(KnowledgeBase)
        .where(KnowledgeBase.business_id == business.id)
        .order_by(KnowledgeBase.created_at.desc(), KnowledgeBase.id.desc())
    )
    return [to_response(kb, counts.get(kb.id, 0)) for kb in knowledge_bases]


def get_business_knowledge_base(
    db: Session, business: Business, knowledge_base_id: int
) -> KnowledgeBase | None:
    """Fetch a knowledge base only if it belongs to ``business``."""
    return db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.business_id == business.id,
        )
    )


def update_knowledge_base(
    db: Session, knowledge_base: KnowledgeBase, changes: KnowledgeBaseUpdate
) -> KnowledgeBase:
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(knowledge_base, field, value)
    db.commit()
    db.refresh(knowledge_base)
    return knowledge_base


def delete_knowledge_base(db: Session, knowledge_base: KnowledgeBase) -> None:
    """Delete the knowledge base, its documents/chunks and the stored files."""
    documents = db.execute(
        select(Document.id, Document.storage_path).where(
            Document.knowledge_base_id == knowledge_base.id
        )
    ).all()
    stored_paths = [path for _, path in documents]
    for document_id, _ in documents:
        indexing.remove_document_vectors(knowledge_base.business_id, document_id)
    db.delete(knowledge_base)
    db.commit()
    # Remove files only after the database change is durable.
    for path in stored_paths:
        file_storage.delete_file(path)
