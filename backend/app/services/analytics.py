"""Business analytics computed from stored conversations and messages.

Every figure is derived from the database at request time; nothing is cached
or sampled. Metric definitions are documented in docs/ANALYTICS.md.
"""

import math
from collections import defaultdict
from datetime import datetime

from sqlalchemy import and_, case, exists, func, not_, or_, select
from sqlalchemy.orm import Session, aliased

from app.models.business import Business
from app.models.conversation import Conversation, ConversationHandler, ConversationStatus
from app.models.message import Message, MessageRole
from app.schemas.analytics import (
    AiPerformance,
    ConversationStats,
    DailyPoint,
    MessageStats,
    OverviewResponse,
    QuestionsResponse,
    QuestionStat,
    RangeResponse,
    ResponseTimes,
    TrendsResponse,
)
from app.services.analytics_range import DateRange, as_utc
from app.services.question_grouping import Question, group_questions

MAX_QUESTIONS_SCANNED = 5000
_QUESTION_DISPLAY_CHARS = 300


def _range_response(r: DateRange) -> RangeResponse:
    return RangeResponse(start=r.start, end=r.end, timezone=r.tz_name)


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _int(value) -> int:
    return int(value or 0)


def percentile(sorted_values: list[int], p: float) -> float | None:
    """Nearest-rank percentile of an ascending list."""
    if not sorted_values:
        return None
    rank = max(1, math.ceil(p / 100 * len(sorted_values)))
    return float(sorted_values[rank - 1])


def _conversations_in_range(business: Business, r: DateRange):
    """Conversations started in the range that have at least one message."""
    return and_(
        Conversation.business_id == business.id,
        Conversation.last_message_at.is_not(None),
        Conversation.created_at >= r.start_utc,
        Conversation.created_at < r.end_utc,
    )


def _messages_in_range(business: Business, r: DateRange):
    return and_(
        Message.business_id == business.id,
        Message.created_at >= r.start_utc,
        Message.created_at < r.end_utc,
    )


# --------------------------------------------------------------------- overview


def _human_response_seconds(db: Session, business: Business, r: DateRange) -> list[float]:
    """Seconds from a customer needing a person to that person's first reply.

    The clock starts at the first customer message not yet answered by the AI
    (or at the AI's hand-off acknowledgement) and stops at the next agent message.
    """
    agent_conversations = (
        select(Message.conversation_id)
        .where(_messages_in_range(business, r), Message.role == MessageRole.AGENT)
        .distinct()
    )
    rows = db.execute(
        select(Message.conversation_id, Message.role, Message.grounded, Message.created_at)
        .where(Message.business_id == business.id, Message.conversation_id.in_(agent_conversations))
        .order_by(Message.conversation_id, Message.id)
    ).yield_per(2000)

    durations: list[float] = []
    current_conversation = None
    waiting_since: datetime | None = None
    for conversation_id, role, grounded, created_at in rows:
        created_at = as_utc(created_at)
        if conversation_id != current_conversation:
            current_conversation, waiting_since = conversation_id, None
        if role == MessageRole.CUSTOMER:
            waiting_since = waiting_since or created_at
        elif role == MessageRole.AI:
            if grounded is None:  # hand-off acknowledgement: a person is now needed
                waiting_since = waiting_since or created_at
            else:  # a real AI answer resolves whatever was pending
                waiting_since = None
        elif role == MessageRole.AGENT:
            if waiting_since is not None and r.start_utc <= created_at < r.end_utc:
                durations.append(max(0.0, (created_at - waiting_since).total_seconds()))
            waiting_since = None
    return durations


def overview(db: Session, business: Business, r: DateRange) -> OverviewResponse:
    in_range = _conversations_in_range(business, r)
    agent_replied = exists().where(
        Message.conversation_id == Conversation.id, Message.role == MessageRole.AGENT
    )
    had_unanswered = exists().where(
        Message.conversation_id == Conversation.id,
        Message.role == MessageRole.AI,
        Message.grounded.is_(False),
    )
    human_involved = or_(
        agent_replied,
        Conversation.handoff_requested_at.is_not(None),
        Conversation.handler == ConversationHandler.HUMAN,
    )

    def count_where(condition):
        return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)

    total, human, resolved_by_ai, open_, pending, resolved = db.execute(
        select(
            func.count(Conversation.id),
            count_where(human_involved),
            count_where(and_(not_(human_involved), not_(had_unanswered))),
            count_where(Conversation.status == ConversationStatus.OPEN),
            count_where(Conversation.status == ConversationStatus.PENDING),
            count_where(Conversation.status == ConversationStatus.RESOLVED),
        ).where(in_range)
    ).one()
    total, human, resolved_by_ai = _int(total), _int(human), _int(resolved_by_ai)

    by_role = dict(
        db.execute(
            select(Message.role, func.count(Message.id))
            .where(_messages_in_range(business, r))
            .group_by(Message.role)
        ).all()
    )
    answered, unanswered = db.execute(
        select(
            func.coalesce(func.sum(case((Message.grounded.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(case((Message.grounded.is_(False), 1), else_=0)), 0),
        ).where(_messages_in_range(business, r), Message.role == MessageRole.AI)
    ).one()
    answered, unanswered = _int(answered), _int(unanswered)

    latencies = sorted(
        db.scalars(
            select(Message.latency_ms).where(
                _messages_in_range(business, r),
                Message.role == MessageRole.AI,
                Message.latency_ms.is_not(None),
            )
        ).all()
    )
    human_seconds = _human_response_seconds(db, business, r)

    return OverviewResponse(
        range=_range_response(r),
        conversations=ConversationStats(
            total=total,
            ai_handled=total - human,
            human_handled=human,
            open=_int(open_),
            pending=_int(pending),
            resolved=_int(resolved),
        ),
        messages=MessageStats(
            total=sum(by_role.values()),
            customer=by_role.get(MessageRole.CUSTOMER, 0),
            ai=by_role.get(MessageRole.AI, 0),
            agent=by_role.get(MessageRole.AGENT, 0),
        ),
        ai=AiPerformance(
            resolution_rate=_rate(resolved_by_ai, total),
            resolved_by_ai=resolved_by_ai,
            conversations=total,
            answer_rate=_rate(answered, answered + unanswered),
            answered=answered,
            unanswered=unanswered,
        ),
        response_times=ResponseTimes(
            ai_avg_ms=round(sum(latencies) / len(latencies), 1) if latencies else None,
            ai_p95_ms=percentile(latencies, 95),
            ai_samples=len(latencies),
            human_avg_seconds=round(sum(human_seconds) / len(human_seconds), 1) if human_seconds else None,
            human_samples=len(human_seconds),
        ),
    )


# ------------------------------------------------------------------------ trends


def trends(db: Session, business: Business, r: DateRange) -> TrendsResponse:
    """Per-day activity, zero-filled, bucketed by the viewer's local calendar."""
    buckets = {day: defaultdict(int) for day in r.days}

    for (created_at,) in db.execute(
        select(Conversation.created_at).where(_conversations_in_range(business, r))
    ).yield_per(2000):
        buckets[r.local_date(created_at)]["conversations_started"] += 1

    for created_at, role in db.execute(
        select(Message.created_at, Message.role).where(_messages_in_range(business, r))
    ).yield_per(2000):
        buckets[r.local_date(created_at)][role] += 1

    return TrendsResponse(
        range=_range_response(r),
        days=[
            DailyPoint(
                date=day,
                conversations_started=counts["conversations_started"],
                customer_messages=counts[MessageRole.CUSTOMER],
                ai_messages=counts[MessageRole.AI],
                agent_messages=counts[MessageRole.AGENT],
            )
            for day, counts in buckets.items()
        ],
    )


# --------------------------------------------------------------------- questions


def _questions_response(
    r: DateRange, rows: list, limit: int
) -> QuestionsResponse:
    truncated = len(rows) > MAX_QUESTIONS_SCANNED
    questions = [
        Question(text=content, asked_at=as_utc(asked_at), conversation_id=conversation_id)
        for content, asked_at, conversation_id in rows[:MAX_QUESTIONS_SCANNED]
    ]
    groups = group_questions(questions)
    return QuestionsResponse(
        range=_range_response(r),
        total=sum(g.count for g in groups),
        truncated=truncated,
        items=[
            QuestionStat(
                question=g.question[:_QUESTION_DISPLAY_CHARS],
                count=g.count,
                variants=g.variants,
                last_asked_at=g.last_asked_at,
                conversation_id=g.conversation_id,
            )
            for g in groups[:limit]
        ],
    )


def frequent_questions(db: Session, business: Business, r: DateRange, limit: int) -> QuestionsResponse:
    rows = db.execute(
        select(Message.content, Message.created_at, Message.conversation_id)
        .where(_messages_in_range(business, r), Message.role == MessageRole.CUSTOMER)
        .order_by(Message.id.desc())
        .limit(MAX_QUESTIONS_SCANNED + 1)
    ).all()
    return _questions_response(r, rows, limit)


def unanswered_questions(db: Session, business: Business, r: DateRange, limit: int) -> QuestionsResponse:
    """Customer questions whose AI reply was not grounded in the knowledge base."""
    ai = aliased(Message)
    customer = aliased(Message)
    asked = (
        select(func.max(Message.id))
        .where(
            Message.conversation_id == ai.conversation_id,
            Message.role == MessageRole.CUSTOMER,
            Message.id < ai.id,
        )
        .correlate(ai)
        .scalar_subquery()
    )
    rows = db.execute(
        select(customer.content, customer.created_at, customer.conversation_id)
        .select_from(ai)
        .join(customer, customer.id == asked)
        .where(
            ai.business_id == business.id,
            ai.role == MessageRole.AI,
            ai.grounded.is_(False),
            ai.created_at >= r.start_utc,
            ai.created_at < r.end_utc,
        )
        .order_by(ai.id.desc())
        .limit(MAX_QUESTIONS_SCANNED + 1)
    ).all()
    return _questions_response(r, rows, limit)
