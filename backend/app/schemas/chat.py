from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.agent import SourceResponse

MAX_MESSAGE_CHARS = 2000


class ChatInfoResponse(BaseModel):
    """What a chat widget needs before a conversation starts."""

    business_name: str
    agent_name: str
    greeting: str


class ConversationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    customer_name: str | None = Field(default=None, min_length=1, max_length=100)
    customer_email: EmailStr | None = None


class ConversationCreated(BaseModel):
    conversation_id: str
    # Shown exactly once. The client must keep it and send it as the
    # ``X-Conversation-Token`` header on every later request.
    access_token: str
    business_name: str
    agent_name: str
    greeting: str


class ChatMessageCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    grounded: bool | None
    sources: list[SourceResponse] | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatExchangeResponse(BaseModel):
    """Result of sending a customer message."""

    customer_message: ChatMessageResponse
    # ``None`` while a human agent is handling the conversation.
    ai_message: ChatMessageResponse | None


class ConversationDetail(BaseModel):
    conversation_id: str
    status: str
    handler: str
    messages: list[ChatMessageResponse]


class HandoffResponse(BaseModel):
    handler: str
    status: str
    # The acknowledgement added to the conversation; ``None`` if a person
    # was already handling it.
    message: ChatMessageResponse | None
