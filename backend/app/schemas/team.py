from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InviteCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # Only a display label: it is never used to decide who gets access.
    label: str = Field(min_length=1, max_length=150)


class InviteCreated(BaseModel):
    id: int
    label: str
    # Shown exactly once. Share it with the invitee over a private channel.
    invite_token: str
    expires_at: datetime


class AcceptInvite(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    token: str = Field(min_length=20, max_length=200)


class TeamMemberResponse(BaseModel):
    id: int
    label: str
    role: str
    status: str
    user_id: str | None
    email: str | None
    full_name: str | None
    invite_expires_at: datetime | None
    joined_at: datetime | None
    created_at: datetime


class WorkspaceResponse(BaseModel):
    business_id: int
    name: str
    slug: str
    role: str
    is_active: bool
