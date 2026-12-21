from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.business_access import get_owned_business_or_404
from app.api.deps import get_current_user
from app.core.rate_limit import enforce
from app.database.session import get_db
from app.models.business import Business
from app.models.user import User
from app.schemas.team import (
    AcceptInvite,
    InviteCreate,
    InviteCreated,
    TeamMemberResponse,
    WorkspaceResponse,
)
from app.services import access as access_service
from app.services import team as team_service

router = APIRouter(tags=["Team"])


@router.get("/api/v1/workspaces", response_model=list[WorkspaceResponse])
def list_workspaces_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Every business the signed-in user owns or works in, with their role."""
    return [
        WorkspaceResponse(
            business_id=a.business.id,
            name=a.business.name,
            slug=a.business.slug,
            role=a.role,
            is_active=a.business.is_active,
        )
        for a in access_service.list_workspaces(db, current_user)
    ]


@router.post("/api/v1/team/accept", response_model=WorkspaceResponse)
def accept_invite_endpoint(
    data: AcceptInvite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce(f"accept-invite:{current_user.id}", "rate_limit_invite_accept_per_minute")
    member = team_service.accept_invite(db, current_user, data.token)
    access = access_service.get_business_access(db, member.business_id, current_user)
    return WorkspaceResponse(
        business_id=access.business.id,
        name=access.business.name,
        slug=access.business.slug,
        role=access.role,
        is_active=access.business.is_active,
    )


@router.post(
    "/api/v1/businesses/{business_id}/team/invites",
    response_model=InviteCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_invite_endpoint(
    data: InviteCreate,
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    member, token = team_service.create_invite(db, business, data.label)
    return InviteCreated(
        id=member.id, label=member.label, invite_token=token, expires_at=member.invite_expires_at
    )


@router.get("/api/v1/businesses/{business_id}/team", response_model=list[TeamMemberResponse])
def list_team_endpoint(
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    return [
        TeamMemberResponse(
            id=m.id,
            label=m.label,
            role=m.role,
            status=m.status,
            user_id=m.user_id,
            email=u.email if u else None,
            full_name=u.full_name if u else None,
            invite_expires_at=m.invite_expires_at,
            joined_at=m.joined_at,
            created_at=m.created_at,
        )
        for m, u in team_service.list_team(db, business)
    ]


@router.delete(
    "/api/v1/businesses/{business_id}/team/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_team_member_endpoint(
    member_id: int,
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    member = team_service.get_member(db, business, member_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team member not found")
    team_service.remove_member(db, business, member)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
