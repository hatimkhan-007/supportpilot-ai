"""Reusable authorization dependency for business-scoped routes."""

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.business import Business
from app.models.user import User
from app.services.business import get_owned_business


def get_owned_business_or_404(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Business:
    """Resolve ``business_id`` to a business owned by the authenticated user.

    Missing and foreign businesses both yield 404 so that the existence of
    other tenants' data is never revealed.
    """
    business = get_owned_business(db, business_id, current_user)
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )
    return business
