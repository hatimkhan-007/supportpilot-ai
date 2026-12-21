from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class MessageRole:
    CUSTOMER = "customer"
    AI = "ai"
    AGENT = "agent"  # a human support agent

    ALL = (CUSTOMER, AI, AGENT)


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Denormalised tenant key so analytics can aggregate without joins.
    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    role: Mapped[str] = mapped_column(String(10), nullable=False)
    # The human who wrote an ``agent`` message (kept as NULL if they are removed).
    author_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # AI messages only. ``grounded`` is False when the knowledge base could not
    # answer (an "unanswered question"); ``sources`` lists the passages used.
    grounded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    sources: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # Time taken to produce an AI reply, in milliseconds.
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")
