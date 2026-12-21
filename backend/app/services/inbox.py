"""Support inbox: listing, searching and working conversations."""

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidAssigneeError
from app.models.business import Business
from app.models.conversation import Conversation, ConversationHandler, ConversationStatus
from app.models.message import Message, MessageRole
from app.models.team_member import TeamMember, TeamMemberStatus
from app.models.user import User
from app.schemas.inbox import (
    AssigneeResponse,
    ConversationSummary,
    ConversationUpdate,
    InboxConversationDetail,
    InboxMessageResponse,
    LastMessageResponse,
    StatusCountsResponse,
)
from app.services import chat as chat_service
from app.services.access import BusinessAccess, BusinessRole, can_be_assigned

_PREVIEW_CHARS = 120
MAX_SEARCH_CHARS = 100


def display_name(user: User) -> str:
    return user.full_name or user.email


def _like_pattern(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _filtered_query(
    access: BusinessAccess,
    *,
    status: str | None,
    handler: str | None,
    assigned: str | None,
    search: str | None,
):
    # Conversations nobody has written in yet are not worth an agent's attention.
    stmt = select(Conversation).where(
        Conversation.business_id == access.business.id,
        Conversation.last_message_at.is_not(None),
    )
    if status:
        stmt = stmt.where(Conversation.status == status)
    if handler:
        stmt = stmt.where(Conversation.handler == handler)
    if assigned == "me":
        stmt = stmt.where(Conversation.assigned_to_id == access.user.id)
    elif assigned == "unassigned":
        stmt = stmt.where(Conversation.assigned_to_id.is_(None))
    elif assigned:
        stmt = stmt.where(Conversation.assigned_to_id == assigned)
    if search and search.strip():
        pattern = _like_pattern(search.strip()[:MAX_SEARCH_CHARS])
        stmt = stmt.where(
            Conversation.customer_name.ilike(pattern, escape="\\")
            | Conversation.customer_email.ilike(pattern, escape="\\")
            | exists().where(
                Message.conversation_id == Conversation.id,
                Message.content.ilike(pattern, escape="\\"),
            )
        )
    return stmt


def _assignee_lookup(db: Session, business: Business, conversations) -> dict[str, AssigneeResponse]:
    ids = {c.assigned_to_id for c in conversations if c.assigned_to_id}
    if not ids:
        return {}
    users = db.scalars(select(User).where(User.id.in_(ids)))
    return {
        u.id: AssigneeResponse(
            id=u.id,
            name=display_name(u),
            role=BusinessRole.OWNER if u.id == business.owner_id else BusinessRole.AGENT,
        )
        for u in users
    }


def _summaries(db: Session, business: Business, conversations: list[Conversation]) -> list[ConversationSummary]:
    if not conversations:
        return []
    ids = [c.id for c in conversations]
    counts = dict(
        db.execute(
            select(Message.conversation_id, func.count(Message.id))
            .where(Message.conversation_id.in_(ids))
            .group_by(Message.conversation_id)
        ).all()
    )
    latest_ids = select(func.max(Message.id)).where(Message.conversation_id.in_(ids)).group_by(Message.conversation_id)
    last = {m.conversation_id: m for m in db.scalars(select(Message).where(Message.id.in_(latest_ids)))}
    assignees = _assignee_lookup(db, business, conversations)

    summaries = []
    for c in conversations:
        message = last.get(c.id)
        awaiting = (
            c.handler == ConversationHandler.HUMAN
            and message is not None
            and message.role == MessageRole.CUSTOMER
        )
        summaries.append(
            ConversationSummary(
                id=c.id,
                customer_name=c.customer_name,
                customer_email=c.customer_email,
                status=c.status,
                handler=c.handler,
                assigned_to=assignees.get(c.assigned_to_id) if c.assigned_to_id else None,
                last_message=LastMessageResponse(
                    role=message.role,
                    preview=message.content[:_PREVIEW_CHARS],
                    created_at=message.created_at,
                )
                if message
                else None,
                message_count=counts.get(c.id, 0),
                awaiting_human=awaiting,
                needs_attention=awaiting or c.status == ConversationStatus.PENDING,
                handoff_requested_at=c.handoff_requested_at,
                created_at=c.created_at,
                last_message_at=c.last_message_at,
            )
        )
    return summaries


def list_conversations(
    db: Session,
    access: BusinessAccess,
    *,
    status: str | None = None,
    handler: str | None = None,
    assigned: str | None = None,
    search: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> tuple[list[ConversationSummary], int]:
    stmt = _filtered_query(access, status=status, handler=handler, assigned=assigned, search=search)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page = db.scalars(
        stmt.order_by(
            func.coalesce(Conversation.last_message_at, Conversation.created_at).desc(),
            Conversation.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )
    return _summaries(db, access.business, list(page)), total


def status_counts(db: Session, business: Business) -> StatusCountsResponse:
    base = (Conversation.business_id == business.id, Conversation.last_message_at.is_not(None))
    by_status = dict(
        db.execute(
            select(Conversation.status, func.count(Conversation.id)).where(*base).group_by(Conversation.status)
        ).all()
    )
    human = db.scalar(
        select(func.count(Conversation.id)).where(*base, Conversation.handler == ConversationHandler.HUMAN)
    )
    return StatusCountsResponse(
        open=by_status.get(ConversationStatus.OPEN, 0),
        pending=by_status.get(ConversationStatus.PENDING, 0),
        resolved=by_status.get(ConversationStatus.RESOLVED, 0),
        total=sum(by_status.values()),
        human_handled=human or 0,
    )


def get_conversation(db: Session, business: Business, conversation_id: int) -> Conversation | None:
    return db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.business_id == business.id
        )
    )


def conversation_detail(db: Session, business: Business, conversation: Conversation) -> InboxConversationDetail:
    messages = chat_service.list_messages(db, conversation)
    author_ids = {m.author_id for m in messages if m.author_id}
    authors = (
        {u.id: display_name(u) for u in db.scalars(select(User).where(User.id.in_(author_ids)))}
        if author_ids
        else {}
    )
    (summary,) = _summaries(db, business, [conversation])
    return InboxConversationDetail(
        **summary.model_dump(),
        messages=[
            InboxMessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                grounded=m.grounded,
                sources=m.sources,
                author_name=authors.get(m.author_id) if m.author_id else None,
                created_at=m.created_at,
            )
            for m in messages
        ],
    )


def list_assignees(db: Session, business: Business) -> list[AssigneeResponse]:
    owner = db.get(User, business.owner_id)
    agents = db.scalars(
        select(User)
        .join(TeamMember, TeamMember.user_id == User.id)
        .where(TeamMember.business_id == business.id, TeamMember.status == TeamMemberStatus.ACTIVE)
        .order_by(TeamMember.id)
    )
    return [AssigneeResponse(id=owner.id, name=display_name(owner), role=BusinessRole.OWNER)] + [
        AssigneeResponse(id=u.id, name=display_name(u), role=BusinessRole.AGENT) for u in agents
    ]


# ---------------------------------------------------------------------- mutations


def update_conversation(
    db: Session, business: Business, conversation: Conversation, changes: ConversationUpdate
) -> Conversation:
    fields = changes.model_fields_set
    if "assigned_to_id" in fields:
        assignee = changes.assigned_to_id
        if assignee is not None and not can_be_assigned(db, business, assignee):
            raise InvalidAssigneeError()
        conversation.assigned_to_id = assignee
    if changes.status is not None:
        conversation.status = changes.status
        if changes.status == ConversationStatus.RESOLVED:
            # A person is done: later customer messages go back to the AI.
            conversation.handler = ConversationHandler.AI
    db.commit()
    db.refresh(conversation)
    return conversation


def _take_over(conversation: Conversation, user: User) -> None:
    conversation.handler = ConversationHandler.HUMAN
    if conversation.assigned_to_id is None:
        conversation.assigned_to_id = user.id
    if conversation.status in (ConversationStatus.PENDING, ConversationStatus.RESOLVED):
        conversation.status = ConversationStatus.OPEN


def take_over(db: Session, conversation: Conversation, user: User) -> Conversation:
    """A person takes the conversation from the AI."""
    _take_over(conversation, user)
    db.commit()
    db.refresh(conversation)
    return conversation


def release_to_ai(db: Session, conversation: Conversation) -> Conversation:
    """Hand the conversation back to the AI assistant."""
    conversation.handler = ConversationHandler.AI
    db.commit()
    db.refresh(conversation)
    return conversation


def post_agent_reply(db: Session, conversation: Conversation, user: User, content: str) -> Message:
    """A person replies. Replying also takes over the conversation."""
    _take_over(conversation, user)
    return chat_service.add_message(
        db, conversation, MessageRole.AGENT, content, author_id=user.id
    )
