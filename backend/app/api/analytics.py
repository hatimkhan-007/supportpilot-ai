from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.business_access import get_owned_business_or_404
from app.database.session import get_db
from app.models.business import Business
from app.schemas.analytics import OverviewResponse, QuestionsResponse, TrendsResponse
from app.services import analytics as analytics_service
from app.services.analytics_range import DateRange, build_range

router = APIRouter(
    prefix="/api/v1/businesses/{business_id}/analytics",
    tags=["Analytics"],
)


def get_date_range(
    start: date | None = Query(default=None, description="First day, inclusive (default: 29 days before end)"),
    end: date | None = Query(default=None, description="Last day, inclusive (default: today)"),
    tz: str | None = Query(default=None, max_length=64, description="IANA time zone, e.g. Asia/Karachi (default UTC)"),
) -> DateRange:
    return build_range(start, end, tz)


@router.get("/overview", response_model=OverviewResponse)
def overview_endpoint(
    business: Business = Depends(get_owned_business_or_404),
    date_range: DateRange = Depends(get_date_range),
    db: Session = Depends(get_db),
):
    return analytics_service.overview(db, business, date_range)


@router.get("/trends", response_model=TrendsResponse)
def trends_endpoint(
    business: Business = Depends(get_owned_business_or_404),
    date_range: DateRange = Depends(get_date_range),
    db: Session = Depends(get_db),
):
    return analytics_service.trends(db, business, date_range)


@router.get("/questions/frequent", response_model=QuestionsResponse)
def frequent_questions_endpoint(
    limit: int = Query(10, ge=1, le=50),
    business: Business = Depends(get_owned_business_or_404),
    date_range: DateRange = Depends(get_date_range),
    db: Session = Depends(get_db),
):
    """Most common customer questions. Similar wordings are grouped by shared
    keywords, which is approximate (no semantic matching)."""
    return analytics_service.frequent_questions(db, business, date_range, limit)


@router.get("/questions/unanswered", response_model=QuestionsResponse)
def unanswered_questions_endpoint(
    limit: int = Query(20, ge=1, le=50),
    business: Business = Depends(get_owned_business_or_404),
    date_range: DateRange = Depends(get_date_range),
    db: Session = Depends(get_db),
):
    """Questions the knowledge base could not answer: the best guide to which
    documents to add."""
    return analytics_service.unanswered_questions(db, business, date_range, limit)
