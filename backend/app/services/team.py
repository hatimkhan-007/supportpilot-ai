import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, InvalidInviteError
from app.models.business import Business
from app.models.conversation import Conversation
from app.models.team_member import TeamMember, TeamMemberStatus, TeamRole
from app.models.user import User


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _as_utc(value: datetime) -> datetime:
    # SQLite drops tzinfo on read; everything we store is UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def create_invite(db: Session, business: Business, label: str) -> tuple[TeamMember, str]:
    """Create a pending agent seat. Returns it with the one-time plaintext token."""
    settings = get_settings()
    seats = db.scalar(select(func.count(TeamMember.id)).where(TeamMember.business_id == business.id))
    if seats >= settings.max_team_members_per_business:
        raise ConflictError("The team member limit for this business has been reached")

    token = secrets.token_urlsafe(32)
    member = TeamMember(
        business_id=business.id,
        label=label,
        role=TeamRole.AGENT,
        status=TeamMemberStatus.PENDING,
        invite_token_hash=_hash(token),
        invite_expires_at=datetime.now(timezone.utc) + timedelta(days=settings.team_invite_expiry_days),
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member, token


def list_team(db: Session, business: Business) -> list[tuple[TeamMember, User | None]]:
    rows = db.execute(
        select(TeamMember, User)
        .outerjoin(User, User.id == TeamMember.user_id)
        .where(TeamMember.business_id == business.id)
        .order_by(TeamMember.id)
    )
    return [(member, user) for member, user in rows]


def get_member(db: Session, business: Business, member_id: int) -> TeamMember | None:
    return db.scalar(
        select(TeamMember).where(TeamMember.id == member_id, TeamMember.business_id == business.id)
    )


def remove_member(db: Session, business: Business, member: TeamMember) -> None:
    """Remove an agent (or revoke a pending invite); their conversations become unassigned."""
    if member.user_id:
        db.execute(
            update(Conversation)
            .where(Conversation.business_id == business.id, Conversation.assigned_to_id == member.user_id)
            .values(assigned_to_id=None)
        )
    db.delete(member)
    db.commit()


def accept_invite(db: Session, user: User, token: str) -> TeamMember:
    member = db.scalar(select(TeamMember).where(TeamMember.invite_token_hash == _hash(token)))
    if (
        member is None
        or member.status != TeamMemberStatus.PENDING
        or member.invite_expires_at is None
        or _as_utc(member.invite_expires_at) < datetime.now(timezone.utc)
    ):
        raise InvalidInviteError()

    business = db.get(Business, member.business_id)
    if business is not None and business.owner_id == user.id:
        raise ConflictError("You already own this business")

    member.user_id = user.id
    member.status = TeamMemberStatus.ACTIVE
    member.joined_at = datetime.now(timezone.utc)
    member.invite_token_hash = None  # single use
    member.invite_expires_at = None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("You are already a member of this business") from None
    db.refresh(member)
    return member
