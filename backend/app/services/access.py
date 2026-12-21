"""Who may do what inside a business (owner vs. support agent)."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.team_member import TeamMember, TeamMemberStatus
from app.models.user import User


class BusinessRole:
    OWNER = "owner"
    AGENT = "agent"


@dataclass(frozen=True)
class BusinessAccess:
    business: Business
    role: str
    user: User

    @property
    def is_owner(self) -> bool:
        return self.role == BusinessRole.OWNER


def get_business_access(db: Session, business_id: int, user: User) -> BusinessAccess | None:
    """Return the user's access to ``business_id``, or ``None`` if they have none.

    Only *active* team members count: a pending invite grants nothing.
    """
    business = db.get(Business, business_id)
    if business is None:
        return None
    if business.owner_id == user.id:
        return BusinessAccess(business, BusinessRole.OWNER, user)

    is_member = db.scalar(
        select(TeamMember.id).where(
            TeamMember.business_id == business_id,
            TeamMember.user_id == user.id,
            TeamMember.status == TeamMemberStatus.ACTIVE,
        )
    )
    return BusinessAccess(business, BusinessRole.AGENT, user) if is_member else None


def list_workspaces(db: Session, user: User) -> list[BusinessAccess]:
    """Every business the user owns or works in as an agent."""
    owned = db.scalars(select(Business).where(Business.owner_id == user.id).order_by(Business.id))
    member_of = db.scalars(
        select(Business)
        .join(TeamMember, TeamMember.business_id == Business.id)
        .where(TeamMember.user_id == user.id, TeamMember.status == TeamMemberStatus.ACTIVE)
        .order_by(Business.id)
    )
    return [BusinessAccess(b, BusinessRole.OWNER, user) for b in owned] + [
        BusinessAccess(b, BusinessRole.AGENT, user) for b in member_of
    ]


def can_be_assigned(db: Session, business: Business, user_id: str) -> bool:
    """A conversation may only be assigned to the owner or an active agent."""
    if business.owner_id == user_id:
        return True
    return (
        db.scalar(
            select(TeamMember.id).where(
                TeamMember.business_id == business.id,
                TeamMember.user_id == user_id,
                TeamMember.status == TeamMemberStatus.ACTIVE,
            )
        )
        is not None
    )
