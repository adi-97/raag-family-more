from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ADULT_ROLES, Call, FamilySettings, Member, MemberStatus, Reminder, ReminderEvent, Role
from app.services.dashboard import register_section
from app.timeutil import IST, ist_iso, local_iso, parse_hhmm, zone_of

SLOT = timedelta(minutes=30)
LOOK_AHEAD = timedelta(hours=48)
BUSY_GAP = timedelta(minutes=30)
AWAKE = (8, 22)
HER_WINDOW = ("08:00", "20:00")


def _busy(session: Session, elder_id: int, start: datetime, end: datetime) -> list[datetime]:
    events = session.scalars(
        select(ReminderEvent.scheduled_for)
        .join(Reminder, Reminder.id == ReminderEvent.reminder_id)
        .where(Reminder.for_member_id == elder_id, ReminderEvent.scheduled_for >= start - BUSY_GAP, ReminderEvent.scheduled_for <= end)
    )
    calls = session.scalars(select(Call.scheduled_for).where(Call.member_id == elder_id, Call.scheduled_for >= start - BUSY_GAP, Call.scheduled_for <= end))
    return [*events, *calls]


def _first_slot(now: datetime) -> datetime:
    local = now.astimezone(IST).replace(second=0, microsecond=0)
    return (local + timedelta(minutes=30 - local.minute % 30)).astimezone(now.tzinfo)


def good_time(session: Session, elder: Member, zone: str | None, window: tuple[str, str], now: datetime) -> datetime | None:
    opens, closes = (parse_hhmm(t) for t in window)
    theirs = zone_of(zone)
    busy = _busy(session, elder.id, now, now + LOOK_AHEAD)
    slot = _first_slot(now)
    while slot < now + LOOK_AHEAD:
        free = all(abs(slot - b) >= BUSY_GAP for b in busy)
        if opens <= slot.astimezone(IST).time() < closes and AWAKE[0] <= slot.astimezone(theirs).hour < AWAKE[1] and free:
            return slot
        slot += SLOT
    return None


def away_section(session: Session, family_id: int, now: datetime) -> list[dict]:
    members = list(session.scalars(select(Member).where(Member.family_id == family_id, Member.status == MemberStatus.ACTIVE)))
    away = [m for m in members if m.role in ADULT_ROLES and m.time_zone]
    elders = [m for m in members if m.role == Role.ELDER]
    if not away or not elders:
        return []
    settings = session.get(FamilySettings, family_id)
    window = (settings.inbound_start, settings.inbound_end) if settings else HER_WINDOW
    out = []
    for elder in elders:
        for member in away:
            at = good_time(session, elder, member.time_zone, window, now)
            out.append({"elder_id": elder.id, "member_id": member.id, "name": member.name, "time_zone": member.time_zone, "at_ist": ist_iso(at), "at_local": local_iso(at, member.time_zone)})
    return out


def register() -> None:
    register_section("away", away_section)
