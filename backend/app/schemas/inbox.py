from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.agent import SourceResponse

StatusLiteral = Literal["open", "pending", "resolved"]


class AssigneeResponse(BaseModel):
    id: str
    name: str
    role: str  # "owner" | "agent"


class LastMessageResponse(BaseModel):
    role: str
    preview: str
    created_at: datetime


class ConversationSummary(BaseModel):
    id: int
    customer_name: str | None
    customer_email: str | None
    status: str
    handler: str
    assigned_to: AssigneeResponse | None
    last_message: LastMessageResponse | None
    message_count: int
    # A person is handling the conversation and the customer spoke last.
    awaiting_human: bool
    # Pending review, or awaiting a human reply.
    needs_attention: bool
    handoff_requested_at: datetime | None
    created_at: datetime
    last_message_at: datetime | None


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]
    total: int
    limit: int
    offset: int


class InboxMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    grounded: bool | None
    sources: list[SourceResponse] | None
    author_name: str | None
    created_at: datetime


class InboxConversationDetail(ConversationSummary):
    messages: list[InboxMessageResponse]


class ConversationUpdate(BaseModel):
    """Partial update. ``assigned_to_id: null`` unassigns; omitting it leaves it unchanged."""

    model_config = ConfigDict(extra="forbid")

    status: StatusLiteral | None = None
    assigned_to_id: str | None = Field(default=None, max_length=36)


class AgentReplyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(min_length=1, max_length=4000)


class StatusCountsResponse(BaseModel):
    open: int
    pending: int
    resolved: int
    total: int
    human_handled: int
