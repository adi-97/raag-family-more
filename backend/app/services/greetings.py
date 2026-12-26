import calendar
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.registry import register_item
from app.calls.reminder_calls import INFO_ITEM
from app.calls.service import address_of
from app.languages import Language, written_in
from app.models import (
    ADULT_ROLES,
    Channel,
    DoneRule,
    Greeting,
    Member,
    MemberStatus,
    Occasion,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
)
from app.notifications import notify
from app.reminders.engine import validate_reminder
from app.reminders.manage import archive, reschedule
from app.scheduler import register_periodic
from app.services.translation import translate
from app.timeutil import ist_date

KINDS = ("birthday", "anniversary", "festival")
YEARLY_KINDS = ("birthday", "anniversary")
CALL_TIME = "10:00"
MAX_TEXT = 500
PROMPT = "Record a greeting for {who} for {occasion} tomorrow"
FESTIVALS_2027 = [
    {"name": "New Year", "date": "2027-01-01"},
    {"name": "Pongal", "date": "2027-01-14"},
    {"name": "Sankranti", "date": "2027-01-15"},
    {"name": "Republic Day", "date": "2027-01-26"},
    {"name": "Eid", "date": "2027-03-10"},
    {"name": "Holi", "date": "2027-03-22"},
    {"name": "Ugadi", "date": "2027-04-07"},
    {"name": "Baisakhi", "date": "2027-04-14"},
    {"name": "Bihu", "date": "2027-04-14"},
    {"name": "Tamil New Year", "date": "2027-04-14"},
    {"name": "Independence Day", "date": "2027-08-15"},
    {"name": "Raksha Bandhan", "date": "2027-08-17"},
    {"name": "Janmashtami", "date": "2027-08-25"},
    {"name": "Ganesh Chaturthi", "date": "2027-09-04"},
    {"name": "Onam", "date": "2027-09-12"},
    {"name": "Navratri begins", "date": "2027-09-30"},
    {"name": "Gandhi Jayanti", "date": "2027-10-02"},
    {"name": "Durga Puja", "date": "2027-10-06"},
    {"name": "Dussehra", "date": "2027-10-09"},
    {"name": "Diwali", "date": "2027-10-29"},
    {"name": "Christmas", "date": "2027-12-25"},
]
FESTIVALS = [{"name": "Christmas", "date": "2026-12-25"}, *FESTIVALS_2027]


class GreetingError(ValueError):
    pass


class OccasionNotFound(LookupError):
    pass


def occasion_title(occasion: Occasion) -> str:
    return occasion.name if occasion.kind == "festival" else occasion.kind.capitalize()


def next_date(occasion: Occasion, today: date) -> date:
    if occasion.kind not in YEARLY_KINDS:
        return occasion.on_date
    for year in (today.year, today.year + 1):
        day = occasion.on_date.day
        if occasion.on_date.month == 2 and day == 29 and not calendar.isleap(year):
            day = 28
        found = date(year, occasion.on_date.month, day)
        if found >= today:
            return found
    return found


def _schedule(kind: str, on_date: date) -> dict:
    if kind in YEARLY_KINDS:
        return {"type": "yearly", "month": on_date.month, "day": on_date.day, "times": [CALL_TIME]}
    return {"type": "once", "at": f"{on_date.isoformat()}T{CALL_TIME}:00+05:30"}


def _sync_reminder(session: Session, occasion: Occasion, elder: Member, now: datetime) -> None:
    schedule = _schedule(occasion.kind, occasion.on_date)
    title = f"{occasion_title(occasion)} greetings for {elder.name}"
    reminder = session.get(Reminder, occasion.reminder_id) if occasion.reminder_id else None
    if reminder is None:
        reminder = Reminder(
            family_id=occasion.family_id,
            for_member_id=elder.id,
            reminded_member_id=elder.id,
            kind=ReminderKind.GREETING,
            title=title,
            channel=Channel.CALL if elder.phone else Channel.LINK,
            schedule=schedule,
            done_rule=DoneRule.NONE,
        )
        session.add(reminder)
        validate_reminder(session, reminder)
        session.flush()
        occasion.reminder_id = reminder.id
        reschedule(session, reminder, now)
        return
    reminder.title = title
    reminder.schedule = schedule
    validate_reminder(session, reminder)
    reschedule(session, reminder, now)


def _elder(session: Session, family_id: int, elder_id: int) -> Member:
    elder = session.get(Member, elder_id)
    if elder is None or elder.family_id != family_id or elder.role != Role.ELDER:
        raise GreetingError("occasions are for an elder in the family")
    return elder


def _check(kind: str, name: str) -> str:
    name = name.strip()
    if kind not in KINDS:
        raise GreetingError("kind is birthday, anniversary or festival")
    if not name:
        raise GreetingError("name the occasion")
    return name[:80]


def add(session: Session, family_id: int, elder_id: int, kind: str, name: str, on_date: date, now: datetime) -> Occasion:
    elder = _elder(session, family_id, elder_id)
    name = _check(kind, name)
    occasion = Occasion(family_id=family_id, elder_id=elder.id, kind=kind, name=name, on_date=on_date, created_at=now)
    session.add(occasion)
    session.flush()
    _sync_reminder(session, occasion, elder, now)
    session.flush()
    return occasion


def get(session: Session, family_id: int, occasion_id: int) -> Occasion:
    occasion = session.get(Occasion, occasion_id)
    if occasion is None or occasion.family_id != family_id:
        raise OccasionNotFound("occasion not found")
    return occasion


def change(session: Session, occasion: Occasion, name: str | None, on_date: date | None, now: datetime) -> Occasion:
    if name is not None:
        occasion.name = _check(occasion.kind, name)
    if on_date is not None:
        occasion.on_date = on_date
        occasion.notified_for = None
    _sync_reminder(session, occasion, session.get(Member, occasion.elder_id), now)
    session.flush()
    return occasion


def remove(session: Session, occasion: Occasion, now: datetime) -> None:
    reminder = session.get(Reminder, occasion.reminder_id) if occasion.reminder_id else None
    if reminder is not None:
        archive(session, reminder, now)
    session.delete(occasion)
    session.flush()


def record(session: Session, occasion: Occasion, from_member_id: int, text: str, now: datetime) -> Greeting:
    member = session.get(Member, from_member_id)
    if member is None or member.family_id != occasion.family_id or member.role not in ADULT_ROLES:
        raise GreetingError("greetings are recorded by an adult in the family")
    text = text.strip()
    if not text:
        raise GreetingError("write or say a greeting")
    day = next_date(occasion, ist_date(now))
    row = session.scalar(
        select(Greeting).where(Greeting.occasion_id == occasion.id, Greeting.from_member_id == member.id, Greeting.for_date == day)
    )
    if row is None:
        row = Greeting(family_id=occasion.family_id, occasion_id=occasion.id, from_member_id=member.id, for_date=day, created_at=now)
        session.add(row)
    row.text = text[:MAX_TEXT]
    elder = session.get(Member, occasion.elder_id)
    source = written_in(row.text, member.language)
    row.elder_text = row.text if elder is None or source == elder.language else translate(row.text, source, elder.language).text
    session.flush()
    return row


def greetings_for(session: Session, occasion: Occasion, day: date) -> list[Greeting]:
    return list(
        session.scalars(select(Greeting).where(Greeting.occasion_id == occasion.id, Greeting.for_date == day).order_by(Greeting.created_at, Greeting.id))
    )


def _names(session: Session, family_id: int) -> dict[int, str]:
    return dict(session.execute(select(Member.id, Member.name).where(Member.family_id == family_id)).all())


def spoken_line(row: Greeting, names: dict[int, str]) -> dict:
    speaker = names.get(row.from_member_id, "")
    return {"speaker": speaker, "text": f"{speaker} says: {row.elder_text or row.text}"}


def wish(occasion: Occasion) -> str:
    if occasion.kind == "birthday":
        return "Happy birthday!"
    if occasion.kind == "anniversary":
        return "Happy anniversary!"
    return f"Happy {occasion.name}!"


def occasion_out(session: Session, occasion: Occasion, now: datetime, names: dict[int, str] | None = None) -> dict:
    today = ist_date(now)
    day = next_date(occasion, today)
    names = names if names is not None else _names(session, occasion.family_id)
    return {
        "id": occasion.id,
        "elder_id": occasion.elder_id,
        "kind": occasion.kind,
        "name": occasion.name,
        "on_date": occasion.on_date.isoformat(),
        "next_date": day.isoformat(),
        "days_left": (day - today).days,
        "past": day < today,
        "greetings": [
            {"id": g.id, "from_member_id": g.from_member_id, "from": names.get(g.from_member_id), "text": g.text}
            for g in greetings_for(session, occasion, day)
        ],
    }


def listed(session: Session, family_id: int, now: datetime) -> dict:
    rows = session.scalars(select(Occasion).where(Occasion.family_id == family_id)).all()
    names = _names(session, family_id)
    out = sorted((occasion_out(session, o, now, names) for o in rows), key=lambda o: (o["past"], o["next_date"]))
    return {"occasions": out, "festivals": FESTIVALS_2027}


def todays(session: Session, elder: Member, now: datetime) -> list[dict]:
    today = ist_date(now)
    found = []
    names = _names(session, elder.family_id)
    for occasion in session.scalars(select(Occasion).where(Occasion.elder_id == elder.id)):
        if next_date(occasion, today) != today:
            continue
        found.append(
            {
                "occasion": occasion_title(occasion),
                "wish": wish(occasion),
                "greetings": [{"from": names.get(g.from_member_id), "text": g.elder_text or g.text} for g in greetings_for(session, occasion, today)],
            }
        )
    return found


def _adults(session: Session, family_id: int) -> list[Member]:
    return list(
        session.scalars(
            select(Member).where(Member.family_id == family_id, Member.role.in_(ADULT_ROLES), Member.status != MemberStatus.DECEASED)
        )
    )


def remind_adults(session: Session, now: datetime) -> None:
    today = ist_date(now)
    for occasion in session.scalars(select(Occasion)).all():
        day = next_date(occasion, today)
        if day - today != timedelta(days=1) or occasion.notified_for == day:
            continue
        elder = session.get(Member, occasion.elder_id)
        if elder is None or elder.status == MemberStatus.DECEASED:
            continue
        english = PROMPT.format(who=address_of(elder), occasion=occasion_title(occasion))
        said: dict[str, str] = {}
        for adult in _adults(session, occasion.family_id):
            if adult.language not in said:
                said[adult.language] = translate(english, Language.ENGLISH.value, adult.language).text or english
            notify(session, occasion.family_id, adult.id, said[adult.language], now)
        occasion.notified_for = day


class GreetingItem:
    def prompt(self, session: Session, reminder: Reminder, event: ReminderEvent) -> dict:
        occasion = session.scalar(select(Occasion).where(Occasion.reminder_id == reminder.id))
        if occasion is None:
            return {"prompt": reminder.title, "expects_answer": False}
        names = _names(session, occasion.family_id)
        lines = [spoken_line(g, names) for g in greetings_for(session, occasion, ist_date(event.scheduled_for))]
        text = " ".join([wish(occasion), *(line["text"] for line in lines)])
        return {"prompt": text, "expects_answer": False, "greetings": lines}

    def on_answer(self, session, call, event, result, now) -> None:
        INFO_ITEM.on_answer(session, call, event, result, now)


def register() -> None:
    register_periodic(remind_adults)
    register_item(ReminderKind.GREETING, GreetingItem())
