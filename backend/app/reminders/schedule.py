import calendar
from datetime import date, datetime, timedelta

from app.timeutil import IST, ist_at, ist_days, parse_hhmm, require_aware

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
RULE_TYPES = {"daily", "weekly", "monthly", "yearly", "once", "lead"}


class ScheduleError(ValueError):
    pass


def validate(rule: dict) -> dict:
    kind = rule.get("type")
    if kind not in RULE_TYPES:
        raise ScheduleError(f"unknown schedule type: {kind!r}")
    try:
        if kind == "once":
            _parse_local(rule["at"])
            return rule
        times = rule["times"] if kind != "lead" else [rule["time"]]
        if not times:
            raise ScheduleError("schedule needs at least one time")
        for t in times:
            parse_hhmm(t)
        if kind == "daily" and "every_days" in rule:
            if not 1 <= int(rule["every_days"]) <= 60 or not rule.get("starts_on"):
                raise ScheduleError("every_days must be 1..60 and needs starts_on")
        if kind == "weekly":
            if not rule["days"] or any(d not in WEEKDAYS for d in rule["days"]):
                raise ScheduleError("weekly days must be mon..sun")
        if kind == "monthly" and not 1 <= int(rule["day"]) <= 31:
            raise ScheduleError("monthly day must be 1..31")
        if kind == "yearly":
            date(2024, int(rule["month"]), int(rule["day"]))
        if kind == "lead":
            date.fromisoformat(rule["due"])
            if any(int(o) < 0 for o in rule["offsets_days"]):
                raise ScheduleError("lead offsets must be zero or more days")
        for key in ("starts_on", "ends_on"):
            if rule.get(key):
                date.fromisoformat(rule[key])
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, ScheduleError):
            raise
        raise ScheduleError(f"invalid schedule: {exc}") from exc
    return rule


def _parse_local(text: str) -> datetime:
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt


def _in_bounds(rule: dict, day: date) -> bool:
    if rule.get("starts_on") and day < date.fromisoformat(rule["starts_on"]):
        return False
    if rule.get("ends_on") and day > date.fromisoformat(rule["ends_on"]):
        return False
    return True


def _day_matches(rule: dict, day: date) -> bool:
    kind = rule["type"]
    if kind == "daily":
        return (day - date.fromisoformat(rule["starts_on"])).days % int(rule["every_days"]) == 0 if "every_days" in rule else True
    if kind == "weekly":
        return WEEKDAYS[day.weekday()] in rule["days"]
    if kind == "monthly":
        last = calendar.monthrange(day.year, day.month)[1]
        return day.day == min(int(rule["day"]), last)
    if kind == "yearly":
        month, dom = int(rule["month"]), int(rule["day"])
        if month == 2 and dom == 29 and not calendar.isleap(day.year):
            return day.month == 2 and day.day == 28
        return day.month == month and day.day == dom
    return False


def occurrences(rule: dict, start: datetime, end: datetime) -> list[datetime]:
    require_aware(start)
    require_aware(end)
    validate(rule)
    kind = rule["type"]
    found: list[datetime] = []
    if kind == "once":
        found = [_parse_local(rule["at"])]
    elif kind == "lead":
        due = date.fromisoformat(rule["due"])
        t = parse_hhmm(rule["time"])
        found = [ist_at(due - timedelta(days=int(o)), t) for o in rule["offsets_days"]]
    else:
        times = [parse_hhmm(t) for t in rule["times"]]
        for day in ist_days(start, end):
            if _in_bounds(rule, day) and _day_matches(rule, day):
                found.extend(ist_at(day, t) for t in times)
    return sorted({dt for dt in found if start <= dt < end})
