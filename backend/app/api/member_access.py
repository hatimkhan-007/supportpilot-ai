"""Authorization dependency for routes open to owners *and* support agents."""

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services.access import BusinessAccess, get_business_access


def get_business_access_or_404(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BusinessAccess:
    """Resolve ``business_id`` for an owner or an active agent.

    Everyone else, including agents of *other* businesses, gets 404 so the
    existence of a tenant is never revealed.
    """
    access = get_business_access(db, business_id, current_user)
    if access is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Business not found")
    return access
