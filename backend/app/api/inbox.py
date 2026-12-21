from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.member_access import get_business_access_or_404
from app.database.session import get_db
from app.models.conversation import Conversation
from app.schemas.inbox import (
    AgentReplyCreate,
    AssigneeResponse,
    ConversationListResponse,
    ConversationUpdate,
    InboxConversationDetail,
    InboxMessageResponse,
    StatusCountsResponse,
)
from app.services import inbox as inbox_service
from app.services.access import BusinessAccess

router = APIRouter(
    prefix="/api/v1/businesses/{business_id}/conversations",
    tags=["Support Inbox"],
)


def get_inbox_conversation(
    conversation_id: int,
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
) -> Conversation:
    conversation = inbox_service.get_conversation(db, access.business, conversation_id)
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return conversation


def _detail(db: Session, access: BusinessAccess, conversation: Conversation) -> InboxConversationDetail:
    return inbox_service.conversation_detail(db, access.business, conversation)


@router.get("/", response_model=ConversationListResponse)
def list_conversations_endpoint(
    status_filter: Literal["open", "pending", "resolved"] | None = Query(default=None, alias="status"),
    handler: Literal["ai", "human"] | None = None,
    assigned: str | None = Query(
        default=None, max_length=36, description='"me", "unassigned" or a user id'
    ),
    search: str | None = Query(default=None, max_length=inbox_service.MAX_SEARCH_CHARS),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    items, total = inbox_service.list_conversations(
        db,
        access,
        status=status_filter,
        handler=handler,
        assigned=assigned,
        search=search,
        limit=limit,
        offset=offset,
    )
    return ConversationListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/counts", response_model=StatusCountsResponse)
def conversation_counts_endpoint(
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    return inbox_service.status_counts(db, access.business)


@router.get("/assignees", response_model=list[AssigneeResponse])
def list_assignees_endpoint(
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    return inbox_service.list_assignees(db, access.business)


@router.get("/{conversation_id}", response_model=InboxConversationDetail)
def get_conversation_endpoint(
    conversation: Conversation = Depends(get_inbox_conversation),
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    return _detail(db, access, conversation)


@router.patch("/{conversation_id}", response_model=InboxConversationDetail)
def update_conversation_endpoint(
    changes: ConversationUpdate,
    conversation: Conversation = Depends(get_inbox_conversation),
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    inbox_service.update_conversation(db, access.business, conversation, changes)
    return _detail(db, access, conversation)


@router.post(
    "/{conversation_id}/messages",
    response_model=InboxMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def reply_endpoint(
    data: AgentReplyCreate,
    conversation: Conversation = Depends(get_inbox_conversation),
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    """Reply to the customer as a person. This also takes over the conversation."""
    message = inbox_service.post_agent_reply(db, conversation, access.user, data.content)
    return InboxMessageResponse(
        id=message.id,
        role=message.role,
        content=message.content,
        grounded=None,
        sources=None,
        author_name=inbox_service.display_name(access.user),
        created_at=message.created_at,
    )


@router.post("/{conversation_id}/handoff", response_model=InboxConversationDetail)
def take_over_endpoint(
    conversation: Conversation = Depends(get_inbox_conversation),
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    """Take the conversation from the AI (it stops replying to the customer)."""
    inbox_service.take_over(db, conversation, access.user)
    return _detail(db, access, conversation)


@router.post("/{conversation_id}/release", response_model=InboxConversationDetail)
def release_endpoint(
    conversation: Conversation = Depends(get_inbox_conversation),
    access: BusinessAccess = Depends(get_business_access_or_404),
    db: Session = Depends(get_db),
):
    """Hand the conversation back to the AI assistant."""
    inbox_service.release_to_ai(db, conversation)
    return _detail(db, access, conversation)
