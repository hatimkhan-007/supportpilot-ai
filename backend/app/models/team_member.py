from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class TeamRole:
    AGENT = "agent"  # works the inbox; cannot change business settings

    ALL = (AGENT,)


class TeamMemberStatus:
    PENDING = "pending"  # invited, token not yet accepted
    ACTIVE = "active"

    ALL = (PENDING, ACTIVE)


class TeamMember(Base):
    """A support agent invited to work a business's inbox.

    Access is granted by accepting a secret invite token, never by matching an
    email address (Firebase emails are not necessarily verified).
    """

    __tablename__ = "team_members"
    __table_args__ = (
        UniqueConstraint("business_id", "user_id", name="uq_team_member_business_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Set when the invite is accepted.
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Display label chosen by the owner (e.g. the invitee's name or email).
    label: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default=TeamRole.AGENT, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=TeamMemberStatus.PENDING, nullable=False
    )

    # SHA-256 of the invite token; cleared once the invite is accepted.
    invite_token_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )
    invite_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    joined_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
