from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def require_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("naive datetime")
    return dt


def parse_hhmm(text: str) -> time:
    hours, minutes = text.split(":")
    return time(int(hours), int(minutes))


def ist_at(day: date, t: time) -> datetime:
    return datetime.combine(day, t, tzinfo=IST).astimezone(timezone.utc)


def to_ist(dt: datetime) -> datetime:
    return require_aware(dt).astimezone(IST)


def ist_date(dt: datetime) -> date:
    return to_ist(dt).date()


def ist_days(start: datetime, end: datetime):
    day = ist_date(start)
    last = ist_date(end - timedelta(microseconds=1))
    while day <= last:
        yield day
        day += timedelta(days=1)


def ist_iso(dt: datetime | None) -> str | None:
    return to_ist(dt).isoformat() if dt else None
