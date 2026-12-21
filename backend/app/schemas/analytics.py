from datetime import date, datetime

from pydantic import BaseModel


class RangeResponse(BaseModel):
    start: date
    end: date
    timezone: str


class ConversationStats(BaseModel):
    total: int
    ai_handled: int  # no person involved
    human_handled: int  # an agent replied, a human was requested, or one holds it now
    open: int
    pending: int
    resolved: int


class MessageStats(BaseModel):
    total: int
    customer: int
    ai: int
    agent: int


class AiPerformance(BaseModel):
    # Conversations with no human involvement and no unanswered question,
    # divided by all conversations. ``None`` when there are no conversations.
    resolution_rate: float | None
    resolved_by_ai: int
    conversations: int
    # Grounded AI replies divided by AI replies (knowledge base coverage).
    answer_rate: float | None
    answered: int
    unanswered: int


class ResponseTimes(BaseModel):
    ai_avg_ms: float | None
    ai_p95_ms: float | None
    ai_samples: int
    # Customer message -> next agent message.
    human_avg_seconds: float | None
    human_samples: int


class OverviewResponse(BaseModel):
    range: RangeResponse
    conversations: ConversationStats
    messages: MessageStats
    ai: AiPerformance
    response_times: ResponseTimes


class DailyPoint(BaseModel):
    date: date
    conversations_started: int
    customer_messages: int
    ai_messages: int
    agent_messages: int


class TrendsResponse(BaseModel):
    range: RangeResponse
    days: list[DailyPoint]


class QuestionStat(BaseModel):
    question: str
    count: int
    # Distinct wordings merged into this entry (keyword grouping is approximate).
    variants: int
    last_asked_at: datetime
    conversation_id: int


class QuestionsResponse(BaseModel):
    range: RangeResponse
    # Total matching customer questions scanned (not just those listed).
    total: int
    # True when the range held more messages than the scan limit, so only the
    # most recent ones were analysed.
    truncated: bool
    items: list[QuestionStat]
