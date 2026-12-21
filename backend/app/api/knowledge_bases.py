from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.business_access import get_owned_business_or_404
from app.database.session import get_db
from app.models.business import Business
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.schemas.document import ChunkResponse, DocumentResponse
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)
from app.services import document as document_service
from app.services import knowledge_base as kb_service

router = APIRouter(
    prefix="/api/v1/businesses/{business_id}/knowledge-bases",
    tags=["Knowledge Bases"],
)


def get_knowledge_base_or_404(
    knowledge_base_id: int,
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
) -> KnowledgeBase:
    knowledge_base = kb_service.get_business_knowledge_base(db, business, knowledge_base_id)
    if knowledge_base is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Knowledge base not found")
    return knowledge_base


def get_document_or_404(
    document_id: int,
    knowledge_base: KnowledgeBase = Depends(get_knowledge_base_or_404),
    db: Session = Depends(get_db),
) -> Document:
    document = document_service.get_knowledge_base_document(db, knowledge_base, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return document


# ----------------------------------------------------------------- knowledge bases


@router.post("/", response_model=KnowledgeBaseResponse, status_code=status.HTTP_201_CREATED)
def create_knowledge_base_endpoint(
    data: KnowledgeBaseCreate,
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    knowledge_base = kb_service.create_knowledge_base(db, business, data)
    return kb_service.to_response(knowledge_base, 0)


@router.get("/", response_model=list[KnowledgeBaseResponse])
def list_knowledge_bases_endpoint(
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    return kb_service.list_knowledge_bases(db, business)


@router.get("/{knowledge_base_id}", response_model=KnowledgeBaseResponse)
def get_knowledge_base_endpoint(
    knowledge_base: KnowledgeBase = Depends(get_knowledge_base_or_404),
    db: Session = Depends(get_db),
):
    return kb_service.to_response(
        knowledge_base, kb_service.count_documents(db, knowledge_base.id)
    )


@router.patch("/{knowledge_base_id}", response_model=KnowledgeBaseResponse)
def update_knowledge_base_endpoint(
    changes: KnowledgeBaseUpdate,
    knowledge_base: KnowledgeBase = Depends(get_knowledge_base_or_404),
    db: Session = Depends(get_db),
):
    updated = kb_service.update_knowledge_base(db, knowledge_base, changes)
    return kb_service.to_response(updated, kb_service.count_documents(db, updated.id))


@router.delete("/{knowledge_base_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge_base_endpoint(
    knowledge_base: KnowledgeBase = Depends(get_knowledge_base_or_404),
    db: Session = Depends(get_db),
):
    kb_service.delete_knowledge_base(db, knowledge_base)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------- documents


@router.post(
    "/{knowledge_base_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_document_endpoint(
    file: UploadFile = File(...),
    knowledge_base: KnowledgeBase = Depends(get_knowledge_base_or_404),
    db: Session = Depends(get_db),
):
    """Upload a PDF, DOCX or TXT file.

    Rejected files return 4xx. A valid file whose text cannot be extracted is
    still stored and returned with ``status: "failed"`` and an ``error_message``.
    """
    return document_service.create_document(db, knowledge_base, file)


@router.get("/{knowledge_base_id}/documents", response_model=list[DocumentResponse])
def list_documents_endpoint(
    knowledge_base: KnowledgeBase = Depends(get_knowledge_base_or_404),
    db: Session = Depends(get_db),
):
    return document_service.list_documents(db, knowledge_base)


@router.get("/{knowledge_base_id}/documents/{document_id}", response_model=DocumentResponse)
def get_document_endpoint(document: Document = Depends(get_document_or_404)):
    return document


@router.get(
    "/{knowledge_base_id}/documents/{document_id}/chunks",
    response_model=list[ChunkResponse],
)
def list_document_chunks_endpoint(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    document: Document = Depends(get_document_or_404),
    db: Session = Depends(get_db),
):
    return document_service.list_chunks(db, document, limit=limit, offset=offset)


@router.post(
    "/{knowledge_base_id}/documents/{document_id}/reprocess",
    response_model=DocumentResponse,
)
def reprocess_document_endpoint(
    document: Document = Depends(get_document_or_404),
    db: Session = Depends(get_db),
):
    return document_service.process_document(db, document)


@router.delete(
    "/{knowledge_base_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document_endpoint(
    document: Document = Depends(get_document_or_404),
    db: Session = Depends(get_db),
):
    document_service.delete_document(db, document)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
