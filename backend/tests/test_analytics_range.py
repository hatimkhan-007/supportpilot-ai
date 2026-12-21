from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.exceptions import InvalidRangeError
from app.services.analytics_range import MAX_DAYS, build_range

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


def test_defaults_to_the_last_30_days_ending_today():
    r = build_range(now=NOW)
    assert (r.start, r.end) == (date(2026, 10, 29), date(2026, 11, 27))
    assert len(r.days) == 30 and r.days[0] == r.start and r.days[-1] == r.end
    assert r.tz_name == "UTC"


def test_utc_window_is_the_inclusive_range_as_half_open_interval():
    r = build_range(date(2026, 11, 1), date(2026, 11, 3), now=NOW)
    assert r.start_utc == datetime(2026, 11, 1, tzinfo=timezone.utc)
    assert r.end_utc == datetime(2026, 11, 4, tzinfo=timezone.utc)


def test_local_time_zone_shifts_the_utc_window():
    r = build_range(date(2026, 11, 1), date(2026, 11, 1), "Asia/Karachi", now=NOW)  # UTC+5
    assert r.start_utc == datetime(2026, 10, 31, 19, 0, tzinfo=timezone.utc)
    assert r.end_utc == datetime(2026, 11, 1, 19, 0, tzinfo=timezone.utc)


def test_today_is_computed_in_the_viewers_time_zone():
    late = datetime(2026, 11, 27, 22, 0, tzinfo=timezone.utc)  # already Nov 28 in Karachi
    assert build_range(tz_name="Asia/Karachi", now=late).end == date(2026, 11, 28)
    assert build_range(tz_name="UTC", now=late).end == date(2026, 11, 27)


def test_local_date_buckets_use_the_time_zone():
    r = build_range(date(2026, 11, 1), date(2026, 11, 2), "Asia/Karachi", now=NOW)
    assert r.local_date(datetime(2026, 11, 1, 20, 0, tzinfo=timezone.utc)) == date(2026, 11, 2)
    assert r.local_date(datetime(2026, 11, 1, 20, 0)) == date(2026, 11, 2)  # naive = UTC


def test_validation():
    with pytest.raises(InvalidRangeError, match="Unknown time zone"):
        build_range(tz_name="Mars/Olympus", now=NOW)
    with pytest.raises(InvalidRangeError, match="after"):
        build_range(date(2026, 11, 5), date(2026, 11, 1), now=NOW)
    with pytest.raises(InvalidRangeError, match="at most"):
        build_range(date(2025, 1, 1), date(2025, 1, 1) + timedelta(days=MAX_DAYS), now=NOW)
    build_range(date(2025, 11, 27), date(2026, 11, 27), now=NOW)  # 366 days is allowed
