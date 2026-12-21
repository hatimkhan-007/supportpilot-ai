from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class ConversationStatus:
    OPEN = "open"
    PENDING = "pending"
    RESOLVED = "resolved"

    ALL = (OPEN, PENDING, RESOLVED)


class ConversationHandler:
    """Who is currently answering the customer."""

    AI = "ai"
    HUMAN = "human"

    ALL = (AI, HUMAN)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Unguessable identifier exposed to customers instead of the integer id.
    public_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    # SHA-256 of the customer's secret access token (the token itself is never stored).
    access_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The owner or agent responsible for this conversation (if any).
    assigned_to_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    customer_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), default=ConversationStatus.OPEN, nullable=False, index=True
    )
    handler: Mapped[str] = mapped_column(
        String(10), default=ConversationHandler.AI, nullable=False
    )

    # Set when the customer explicitly asked to speak to a person.
    handoff_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Message.id",
    )
