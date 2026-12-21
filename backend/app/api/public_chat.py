"""Unauthenticated customer chat endpoints.

Customers have no account. Starting a conversation returns a one-time secret
token; every later request must present it in ``X-Conversation-Token``.
"""

import json
import logging
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.rate_limit import enforce, limit_by_ip
from app.database.session import get_db
from app.models.business import Business
from app.models.conversation import Conversation
from app.schemas.chat import (
    ChatExchangeResponse,
    ChatInfoResponse,
    ChatMessageCreate,
    ChatMessageResponse,
    ConversationCreate,
    ConversationCreated,
    ConversationDetail,
    HandoffResponse,
)
from app.services import agent_config as agent_service
from app.services import chat as chat_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/public/chat",
    tags=["Customer Chat"],
    dependencies=[Depends(limit_by_ip("public-chat", "rate_limit_requests_per_minute"))],
)


def _active_business_by_slug(db: Session, slug: str) -> Business:
    business = db.scalar(
        select(Business).where(Business.slug == slug, Business.is_active.is_(True))
    )
    if business is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat is not available")
    return business


def get_authorized_conversation(
    conversation_id: str,
    x_conversation_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Conversation:
    if not x_conversation_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Conversation token required")
    conversation = chat_service.get_conversation_for_token(db, conversation_id, x_conversation_token)
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return conversation


def _business_of(db: Session, conversation: Conversation) -> Business:
    business = chat_service.get_conversation_business(db, conversation)
    if business is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat is not available")
    return business


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


# ------------------------------------------------------------------------ routes


@router.get("/{business_slug}", response_model=ChatInfoResponse)
def get_chat_info(business_slug: str, db: Session = Depends(get_db)):
    business = _active_business_by_slug(db, business_slug)
    config = agent_service.get_or_create_agent_config(db, business)
    return ChatInfoResponse(
        business_name=business.name, agent_name=config.agent_name, greeting=config.greeting
    )


@router.post(
    "/{business_slug}/conversations",
    response_model=ConversationCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_ip("new-conversation", "rate_limit_new_conversations_per_minute"))],
)
def start_conversation(
    business_slug: str,
    data: ConversationCreate | None = None,
    db: Session = Depends(get_db),
):
    business = _active_business_by_slug(db, business_slug)
    config = agent_service.get_or_create_agent_config(db, business)
    conversation, token = chat_service.create_conversation(db, business, data or ConversationCreate())
    return ConversationCreated(
        conversation_id=conversation.public_id,
        access_token=token,
        business_name=business.name,
        agent_name=config.agent_name,
        greeting=config.greeting,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    after_id: int | None = Query(default=None, ge=0, description="Only return messages newer than this id (for polling)"),
    conversation: Conversation = Depends(get_authorized_conversation),
    db: Session = Depends(get_db),
):
    return ConversationDetail(
        conversation_id=conversation.public_id,
        status=conversation.status,
        handler=conversation.handler,
        messages=[
            ChatMessageResponse.model_validate(m)
            for m in chat_service.list_messages(db, conversation, after_id)
        ],
    )


@router.post("/conversations/{conversation_id}/handoff", response_model=HandoffResponse)
def request_human_endpoint(
    conversation: Conversation = Depends(get_authorized_conversation),
    db: Session = Depends(get_db),
):
    """Ask to speak to a person. The AI stops replying and the conversation is
    queued in the support inbox."""
    _business_of(db, conversation)
    enforce(f"messages:{conversation.public_id}", "rate_limit_messages_per_minute")
    message = chat_service.request_human(db, conversation)
    return HandoffResponse(
        handler=conversation.handler,
        status=conversation.status,
        message=ChatMessageResponse.model_validate(message) if message else None,
    )


@router.post("/conversations/{conversation_id}/messages", response_model=ChatExchangeResponse)
def send_message(
    data: ChatMessageCreate,
    conversation: Conversation = Depends(get_authorized_conversation),
    db: Session = Depends(get_db),
):
    started = time.monotonic()
    business = _business_of(db, conversation)
    enforce(f"messages:{conversation.public_id}", "rate_limit_messages_per_minute")

    customer_message = chat_service.add_customer_message(db, conversation, data.content)
    ai_message = None
    if not chat_service.handled_by_human(conversation):
        ai_message = chat_service.reply_with_ai(db, business, conversation, customer_message, started)

    return ChatExchangeResponse(
        customer_message=ChatMessageResponse.model_validate(customer_message),
        ai_message=ChatMessageResponse.model_validate(ai_message) if ai_message else None,
    )


@router.post("/conversations/{conversation_id}/messages/stream")
def send_message_streaming(
    data: ChatMessageCreate,
    conversation: Conversation = Depends(get_authorized_conversation),
    db: Session = Depends(get_db),
):
    """Same as ``/messages`` but the AI reply arrives as Server-Sent Events:
    ``customer_message``, then ``token`` fragments, then ``done`` (or ``error``)."""
    started = time.monotonic()
    business = _business_of(db, conversation)
    enforce(f"messages:{conversation.public_id}", "rate_limit_messages_per_minute")
    # Anything that can be rejected is rejected here, before the stream starts.
    customer_message = chat_service.add_customer_message(db, conversation, data.content)
    human = chat_service.handled_by_human(conversation)

    def generate():
        yield _sse("customer_message", ChatMessageResponse.model_validate(customer_message).model_dump(mode="json"))
        if human:
            yield _sse("done", {"ai_message": None})
            return
        try:
            for kind, payload in chat_service.stream_ai_reply(db, business, conversation, customer_message, started):
                if kind == "token":
                    yield _sse("token", {"text": payload})
                else:
                    message = ChatMessageResponse.model_validate(payload).model_dump(mode="json")
                    yield _sse("done", {"ai_message": message})
        except AppError as exc:
            yield _sse("error", {"detail": exc.detail})
        except Exception as exc:
            logger.exception("Unexpected error while streaming a chat reply (%s)", type(exc).__name__)
            yield _sse("error", {"detail": "An unexpected error occurred"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
