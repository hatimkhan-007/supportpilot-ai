from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.api.business_access import get_owned_business_or_404
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.business import Business
from app.models.user import User
from app.schemas.business import (
    BusinessCreate,
    BusinessResponse,
    BusinessUpdate,
)
from app.services.business import (
    create_business,
    delete_business,
    get_user_businesses,
    update_business,
)

router = APIRouter(
    prefix="/api/v1/businesses",
    tags=["Businesses"],
)


@router.post(
    "/",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_business_endpoint(
    business_data: BusinessCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_business(
        db=db,
        business_data=business_data,
        owner=current_user,
    )


@router.get(
    "/",
    response_model=list[BusinessResponse],
)
def list_businesses_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_user_businesses(
        db=db,
        owner=current_user,
    )


@router.get(
    "/{business_id}",
    response_model=BusinessResponse,
)
def get_business_endpoint(
    business: Business = Depends(get_owned_business_or_404),
):
    return business


@router.patch(
    "/{business_id}",
    response_model=BusinessResponse,
)
def update_business_endpoint(
    changes: BusinessUpdate,
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    return update_business(db=db, business=business, changes=changes)


@router.delete(
    "/{business_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_business_endpoint(
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    delete_business(db=db, business=business)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
