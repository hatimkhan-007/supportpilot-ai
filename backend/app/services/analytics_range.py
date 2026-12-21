"""Date ranges for analytics, interpreted in the viewer's time zone."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.exceptions import InvalidRangeError

DEFAULT_DAYS = 30
MAX_DAYS = 366


@dataclass(frozen=True)
class DateRange:
    """Inclusive ``start``..``end`` local dates, plus the matching UTC window.

    Timestamps are stored in UTC, so queries use ``[start_utc, end_utc)``
    while per-day buckets use the local calendar in ``tz``.
    """

    start: date
    end: date
    tz: ZoneInfo
    tz_name: str
    start_utc: datetime
    end_utc: datetime

    @property
    def days(self) -> list[date]:
        return [self.start + timedelta(days=i) for i in range((self.end - self.start).days + 1)]

    def local_date(self, moment: datetime) -> date:
        """Local calendar date of ``moment`` (naive values are taken as UTC)."""
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment.astimezone(self.tz).date()


def as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def build_range(
    start: date | None = None,
    end: date | None = None,
    tz_name: str | None = None,
    now: datetime | None = None,
) -> DateRange:
    tz_name = (tz_name or "UTC").strip() or "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise InvalidRangeError(f"Unknown time zone: {tz_name}") from None

    today = (now or datetime.now(timezone.utc)).astimezone(tz).date()
    end = end or today
    start = start or end - timedelta(days=DEFAULT_DAYS - 1)

    if start > end:
        raise InvalidRangeError("The start date must not be after the end date")
    if (end - start).days + 1 > MAX_DAYS:
        raise InvalidRangeError(f"The date range may span at most {MAX_DAYS} days")

    start_utc = datetime.combine(start, time.min, tzinfo=tz).astimezone(timezone.utc)
    end_utc = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
    return DateRange(start, end, tz, tz_name, start_utc, end_utc)
