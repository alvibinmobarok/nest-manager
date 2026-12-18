"""Date and time helpers.

All timestamps are stored in UTC. Business rules ("today", visiting hours, billing months,
meal cut-offs) use the local timezone from APP_TIMEZONE (Asia/Dhaka by default).
Tests and demos can freeze the clock with set_fake_now().
"""

import calendar
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings

UTC = timezone.utc
_offset = None  # timedelta added to the real clock while a fake "now" is set


def set_fake_now(value: datetime | None) -> None:
    """Move the clock to `value` (tests/demos); it keeps ticking from there.
    A naive value is read as local time. Pass None to go back to the real clock."""
    global _offset
    if value is None:
        _offset = None
        return
    if value.tzinfo is None:
        value = value.replace(tzinfo=local_tz())
    _offset = value - datetime.now(UTC)


def local_tz() -> ZoneInfo:
    return ZoneInfo(settings.app_timezone)


def utcnow() -> datetime:
    now = datetime.now(UTC)
    return now + _offset if _offset is not None else now


def local_now() -> datetime:
    return utcnow().astimezone(local_tz())


def today() -> date:
    return local_now().date()


def local_datetime(d: date, t: time) -> datetime:
    """A local wall-clock date + time as an aware datetime."""
    return datetime.combine(d, t, tzinfo=local_tz())


def to_local(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(local_tz())


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    first = d.replace(day=1)
    return (first + timedelta(days=32)).replace(day=1)


def previous_month(d: date) -> date:
    first = d.replace(day=1)
    return (first - timedelta(days=1)).replace(day=1)


def days_in_month(d: date) -> int:
    return calendar.monthrange(d.year, d.month)[1]


def month_bounds(d: date) -> tuple[date, date]:
    """Half-open range [first day of month, first day of next month)."""
    start = month_start(d)
    return start, next_month(start)


def overlap_days(a_start: date, a_end: date, b_start: date, b_end: date) -> int:
    """Days shared by two half-open ranges [start, end)."""
    start = max(a_start, b_start)
    end = min(a_end, b_end)
    return max(0, (end - start).days)


def ranges_overlap(a_start: date, a_end: date, b_start: date, b_end: date) -> bool:
    return a_start < b_end and b_start < a_end


def month_label(d: date) -> str:
    return d.strftime("%B %Y")
