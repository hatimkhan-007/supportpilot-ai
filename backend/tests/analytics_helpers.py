"""Seed deterministic conversations for analytics tests."""

from datetime import datetime, timedelta, timezone

from app.models.conversation import Conversation
from app.models.message import Message


def at(day: int, hour: int = 0, minute: int = 0, second: int = 0, month: int = 11) -> datetime:
    return datetime(2026, month, day, hour, minute, second, tzinfo=timezone.utc)


def customer(text, offset=0):
    return {"role": "customer", "content": text, "offset": offset}


def ai(text, offset, *, grounded=True, latency=None):
    return {"role": "ai", "content": text, "offset": offset, "grounded": grounded, "latency_ms": latency}


def agent(text, offset):
    return {"role": "agent", "content": text, "offset": offset}


def seed(db, business_id, started, messages, *, status="open", handler="ai", handoff=False, name=None):
    """Insert a conversation that started at ``started`` with messages at ``started + offset`` seconds."""
    conversation = Conversation(
        public_id=f"seed{db.query(Conversation).count():028d}",
        access_token_hash="0" * 64,
        business_id=business_id,
        customer_name=name,
        status=status,
        handler=handler,
        handoff_requested_at=started if handoff else None,
        created_at=started,
        last_message_at=started + timedelta(seconds=messages[-1]["offset"]) if messages else None,
    )
    db.add(conversation)
    db.flush()
    for m in messages:  # chronological, so ids follow time
        db.add(
            Message(
                conversation_id=conversation.id,
                business_id=business_id,
                role=m["role"],
                content=m["content"],
                grounded=m.get("grounded"),
                latency_ms=m.get("latency_ms"),
                created_at=started + timedelta(seconds=m["offset"]),
            )
        )
    db.commit()
    return conversation
