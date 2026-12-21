"""Customer conversations: persistence, AI replies and streaming."""

import hashlib
import hmac
import secrets
import time
from collections.abc import Iterator
from dataclasses import asdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConversationLimitError
from app.models.business import Business
from app.models.conversation import Conversation, ConversationHandler, ConversationStatus
from app.models.message import Message, MessageRole
from app.rag import factory
from app.rag.llm import ChatMessage
from app.rag.pipeline import (
    PreparedAnswer,
    RagAnswer,
    fallback_answer,
    finalize_answer,
    prepare_answer,
)
from app.schemas.chat import ConversationCreate
from app.services.agent_config import get_or_create_agent_config, to_profile

_LLM_ROLES = {MessageRole.CUSTOMER: "user", MessageRole.AI: "assistant", MessageRole.AGENT: "assistant"}


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------------------------------ conversations


def create_conversation(
    db: Session, business: Business, data: ConversationCreate
) -> tuple[Conversation, str]:
    """Start a conversation. Returns it with the one-time plaintext access token."""
    token = secrets.token_urlsafe(32)
    conversation = Conversation(
        public_id=secrets.token_hex(16),
        access_token_hash=_hash_token(token),
        business_id=business.id,
        customer_name=data.customer_name,
        customer_email=str(data.customer_email) if data.customer_email else None,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation, token


def get_conversation_for_token(
    db: Session, public_id: str, token: str | None
) -> Conversation | None:
    """Return the conversation only when ``token`` proves ownership.

    Unknown ids and wrong tokens are indistinguishable to the caller.
    """
    conversation = db.scalar(select(Conversation).where(Conversation.public_id == public_id))
    if conversation is None:
        # Spend comparable time so response timing doesn't reveal valid ids.
        hmac.compare_digest(_hash_token(token or ""), _hash_token("x"))
        return None
    if not token or not hmac.compare_digest(conversation.access_token_hash, _hash_token(token)):
        return None
    return conversation


def get_conversation_business(db: Session, conversation: Conversation) -> Business | None:
    business = db.get(Business, conversation.business_id)
    return business if business is not None and business.is_active else None


# --------------------------------------------------------------------- messages


def list_messages(
    db: Session, conversation: Conversation, after_id: int | None = None
) -> list[Message]:
    """Messages in order. ``after_id`` returns only newer ones (cheap polling)."""
    stmt = select(Message).where(
        Message.conversation_id == conversation.id,
        Message.business_id == conversation.business_id,
    )
    if after_id is not None:
        stmt = stmt.where(Message.id > after_id)
    return list(db.scalars(stmt.order_by(Message.id)))


def add_message(db: Session, conversation: Conversation, role: str, content: str, **extra) -> Message:
    """Store a message and bump the conversation's activity timestamp."""
    message = Message(
        conversation_id=conversation.id,
        business_id=conversation.business_id,
        role=role,
        content=content,
        **extra,
    )
    db.add(message)
    db.flush()
    conversation.last_message_at = func.now()
    db.commit()
    db.refresh(message)
    return message


def add_customer_message(db: Session, conversation: Conversation, content: str) -> Message:
    count = db.scalar(
        select(func.count(Message.id)).where(Message.conversation_id == conversation.id)
    )
    if count >= get_settings().max_messages_per_conversation:
        raise ConversationLimitError()
    if conversation.status == ConversationStatus.RESOLVED:
        conversation.status = ConversationStatus.OPEN  # new activity reopens it
    return add_message(db, conversation, MessageRole.CUSTOMER, content)


def _history(db: Session, conversation: Conversation, before_message_id: int) -> list[ChatMessage]:
    limit = get_settings().chat_history_messages
    if limit == 0:
        return []
    rows = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id, Message.id < before_message_id)
        .order_by(Message.id.desc())
        .limit(limit)
    )
    return [{"role": _LLM_ROLES[m.role], "content": m.content} for m in reversed(list(rows))]


def _sources_json(answer: RagAnswer) -> list[dict] | None:
    return [asdict(s) for s in answer.sources] if answer.grounded else None


def _save_ai_message(db: Session, conversation: Conversation, answer: RagAnswer, started: float) -> Message:
    if not answer.grounded and conversation.status == ConversationStatus.OPEN:
        # The knowledge base couldn't answer: flag it for a human to review.
        conversation.status = ConversationStatus.PENDING
    return add_message(
        db,
        conversation,
        MessageRole.AI,
        answer.answer,
        grounded=answer.grounded,
        sources=_sources_json(answer),
        latency_ms=int((time.monotonic() - started) * 1000),
    )


def _prepare(
    db: Session, business: Business, conversation: Conversation, customer_message: Message
) -> PreparedAnswer:
    config = get_or_create_agent_config(db, business)
    return prepare_answer(
        db,
        business_id=business.id,
        business_name=business.name,
        question=customer_message.content,
        profile=to_profile(config),
        history=_history(db, conversation, customer_message.id),
    )


def handled_by_human(conversation: Conversation) -> bool:
    return conversation.handler == ConversationHandler.HUMAN


def reply_with_ai(
    db: Session,
    business: Business,
    conversation: Conversation,
    customer_message: Message,
    started: float | None = None,
) -> Message:
    """Generate and store the AI reply to ``customer_message`` (non-streaming)."""
    started = started if started is not None else time.monotonic()
    prepared = _prepare(db, business, conversation, customer_message)
    if prepared.messages is None:
        answer = fallback_answer(prepared.profile)
    else:
        answer = finalize_answer(prepared, factory.get_llm_provider().complete(prepared.messages))
    return _save_ai_message(db, conversation, answer, started)


def stream_ai_reply(
    db: Session,
    business: Business,
    conversation: Conversation,
    customer_message: Message,
    started: float | None = None,
) -> Iterator[tuple[str, str | Message]]:
    """Like ``reply_with_ai`` but yields ``("token", text)`` fragments, then
    ``("done", Message)`` once the full reply has been stored.

    Nothing is stored if the stream fails part-way, so a conversation never
    contains a truncated AI message.
    """
    started = started if started is not None else time.monotonic()
    prepared = _prepare(db, business, conversation, customer_message)
    if prepared.messages is None:
        answer = fallback_answer(prepared.profile)
        yield "token", answer.answer
    else:
        parts: list[str] = []
        for fragment in factory.get_llm_provider().stream(prepared.messages):
            parts.append(fragment)
            yield "token", fragment
        answer = finalize_answer(prepared, "".join(parts))
    yield "done", _save_ai_message(db, conversation, answer, started)


HANDOFF_MESSAGE = (
    "I've passed your conversation to our support team. "
    "A team member will reply here as soon as they can."
)


def request_human(db: Session, conversation: Conversation) -> Message | None:
    """The customer asks to speak to a person.

    Switches the conversation to human handling and queues it for attention.
    Idempotent: asking again while a human already has it adds nothing.
    """
    if handled_by_human(conversation):
        return None
    conversation.handler = ConversationHandler.HUMAN
    conversation.status = ConversationStatus.PENDING
    conversation.handoff_requested_at = func.now()
    return add_message(db, conversation, MessageRole.AI, HANDOFF_MESSAGE)
