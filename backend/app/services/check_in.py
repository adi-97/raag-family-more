import logging
import zlib
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.calls.registry import CallResult, register_item, register_tool, run_tools
from app.calls.reminder_calls import resolve
from app.calls.service import address_of, caregiver
from app.models import (
    AlertLevel,
    Call,
    Channel,
    DoneRule,
    Expense,
    EventStatus,
    Member,
    Mood,
    Need,
    Reading,
    Reminder,
    ReminderKind,
    Role,
)
from app.notifications import notify, rupees
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder
from app.services.medical import reading_label, reading_out, record_reading
from app.services.needs import create_need
from app.services.safety import owner_name
from app.timeutil import ist_at, ist_date, to_ist

logger = logging.getLogger(__name__)

LOW_MOOD = 2
LOW_MOOD_DAYS = 3
MAX_PAISE = 10**9
HOLDABLE = ("mood", "reading", "expense", "need")
READING_KINDS = ("bp", "sugar", "weight", "temperature")
SCALAR_RANGES = {
    "sugar": {"mg/dL": (20, 600)},
    "weight": {"kg": (10, 250)},
    "temperature": {"C": (30, 43), "F": (86, 109.5)},
}
BP_RANGES = {"systolic": (50, 260), "diastolic": (30, 160)}

TEXT = {
    "check_in": {
        "prompt": "Shall we do our daily chat, {address}?",
        "questions": [
            {"key": "sleep", "text": "How did you sleep?"},
            {"key": "pain", "text": "Is anything hurting today?"},
            {"key": "mood", "text": "How are you feeling today, from 1 to 5, in your own words?", "mood_consent": True},
            {"key": "readings", "text": "Did you check your BP or sugar today? What was it?"},
            {"key": "expenses", "text": "Did you spend on anything today?"},
            {"key": "needs", "text": "Is there anything you need?"},
        ],
        "pass_on": "I'll tell {caregiver} what you told me. Is that all right? You can say don't tell {caregiver}.",
    },
    "summary": {
        "mood": "mood {score}/5",
        "concern": "mentioned {text}",
        "spent": "Spent {amount}",
        "needs": "Needs: {items}.",
    },
    "alerts": {
        "reading_unclear": "{kind} reading unclear. Please check with {address}.",
        "concern": "{address} mentioned a concern: {text}",
        "low_mood": "{address} has sounded low this week. A call or visit might mean a lot.",
    },
}


EXPENSE_CATEGORIES = (
    ("medicine", ("medicine", "tablet", "pill", "pharmacy", "medical", "maathirai", "dawa")),
    ("groceries", ("vegetable", "vegetables", "grocery", "groceries", "milk", "dosa", "fruit", "fruits", "provision", "rice", "batter")),
    ("transport", ("auto", "bus", "cab", "taxi", "rickshaw", "temple", "travel")),
    ("bills", ("bill", "electricity", "water", "gas", "internet", "recharge")),
)

SPENDING = ("medicine", "groceries", "food", "bills", "transport", "other")
SPENDING_ALIASES = {"medicines": "medicine", "grocery": "groceries", "bill": "bills"}


def spending_kind(category: str | None, note: str = "") -> str | None:
    key = (category or "").strip().lower()
    key = SPENDING_ALIASES.get(key, key)
    if key in SPENDING:
        return key
    low = f"{key} {note}".lower()
    found = next((kind for kind, words in EXPENSE_CATEGORIES if any(w in low for w in words)), None)
    return found or ("other" if key else None)


def _whole(value, low: float, high: float) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value):
        return None
    return int(value) if low <= value <= high else None


def _number(value, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if low <= value <= high else None


def _text(value, limit: int) -> str | None:
    return value.strip()[:limit] or None if isinstance(value, str) else None


def _remembered(call: Call, key: str) -> list:
    return list((call.context or {}).get(key, []))


def _remember(call: Call, key: str, items: list) -> None:
    merged = _remembered(call, key)
    merged.extend(i for i in items if i not in merged)
    call.context = {**(call.context or {}), key: merged}


def _shared(call: Call, kind: str) -> bool:
    return kind not in _remembered(call, "held_back")


def _bp_fields(args: dict) -> dict | None:
    systolic = _whole(args.get("systolic"), *BP_RANGES["systolic"])
    diastolic = _whole(args.get("diastolic"), *BP_RANGES["diastolic"])
    if systolic is None or diastolic is None or systolic <= diastolic:
        return None
    return {"systolic": systolic, "diastolic": diastolic, "unit": "mmHg"}


def _scalar_fields(kind: str, args: dict) -> dict | None:
    units = SCALAR_RANGES.get(kind)
    unit = args.get("unit") or next(iter(units), None) if units else None
    if unit not in (units or {}):
        return None
    value = _number(args.get("value"), *units[unit])
    return None if value is None else {"value": value, "unit": unit}


def _reading_fields(kind: str, args: dict) -> dict | None:
    return _bp_fields(args) if kind == "bp" else _scalar_fields(kind, args)


def _flag_unclear_reading(session: Session, call: Call, member: Member, kind: str, now: datetime) -> None:
    text = TEXT["alerts"]["reading_unclear"].format(kind="BP" if kind == "bp" else kind.capitalize(), address=address_of(member))
    create_alert(session, call.family_id, member.id, AlertLevel.INFO, "reading_unclear", text, f"reading_unclear:{call.id}:{kind}", now)


def log_reading(session: Session, call: Call, member: Member, args: dict, now: datetime) -> bool:
    kind = args.get("kind")
    if kind not in READING_KINDS:
        return False
    fields = _reading_fields(kind, args)
    if fields is None:
        _flag_unclear_reading(session, call, member, kind, now)
        return False
    record_reading(session, call.family_id, member.id, kind, fields, now, call_id=call.id, shared=_shared(call, "reading"))
    return True


def log_mood(session: Session, call: Call, member: Member, args: dict, now: datetime) -> bool:
    score = _whole(args.get("score"), 1, 5)
    if score is None or not member.mood_consent:
        return False
    session.add(Mood(family_id=call.family_id, member_id=member.id, score=score, words=_text(args.get("words"), 300), call_id=call.id, shared=_shared(call, "mood"), at=now))
    session.flush()
    check_low_mood(session, member, now)
    return True


def log_expense(session: Session, call: Call, member: Member, args: dict, now: datetime) -> bool:
    amount = _whole(args.get("amount_paise"), 0, MAX_PAISE)
    if amount is None:
        return False
    session.add(
        Expense(
            family_id=call.family_id,
            member_id=member.id,
            amount_paise=amount,
            category=spending_kind(_text(args.get("category"), 40), _text(args.get("note"), 300) or ""),
            note=_text(args.get("note"), 300),
            call_id=call.id,
            shared=_shared(call, "expense"),
            at=now,
        )
    )
    return True


def add_need(session: Session, call: Call, member: Member, args: dict, now: datetime) -> bool:
    text = _text(args.get("text"), 500)
    if text is None:
        return False
    create_need(session, member, text, now, _text(args.get("category"), 40), call_id=call.id, shared=_shared(call, "need"))
    return True


def hold_back(session: Session, call: Call, member: Member, args: dict, now: datetime) -> bool:
    items = args.get("items")
    valid = [i for i in items if i in HOLDABLE] if isinstance(items, list) else []
    _remember(call, "held_back", valid)
    return bool(valid)


def flag_concern(session: Session, call: Call, member: Member, args: dict, now: datetime) -> bool:
    text = _text(args.get("text"), 300)
    if text is None:
        return False
    _remember(call, "concerns", [text])
    key = f"concern:{call.id}:{zlib.crc32(text.encode()):08x}"
    create_alert(session, call.family_id, member.id, AlertLevel.ACTION, "concern", TEXT["alerts"]["concern"].format(address=address_of(member), text=text), key, now)
    return True


TOOLS = {
    "log_mood": log_mood,
    "log_reading": log_reading,
    "log_expense": log_expense,
    "create_need": add_need,
    "hold_back": hold_back,
    "flag_concern": flag_concern,
}


def _guarded(name: str, tool):
    def handler(session: Session, call: Call, event, args: dict, now: datetime) -> None:
        if not tool(session, call, session.get(Member, call.member_id), args, now):
            logger.warning("ignored %s from call %s: %r", name, call.id, args)

    return handler


def check_low_mood(session: Session, member: Member, now: datetime | None = None) -> None:
    if not member.mood_consent:
        return
    rows = session.scalars(select(Mood).where(Mood.member_id == member.id, Mood.shared.is_(True)).order_by(Mood.at.desc()).limit(30))
    latest_per_day: dict[date, int] = {}
    for row in rows:
        latest_per_day.setdefault(ist_date(row.at), row.score)
    days = sorted(latest_per_day, reverse=True)[:LOW_MOOD_DAYS]
    if len(days) < LOW_MOOD_DAYS or days[0] - days[-1] != timedelta(days=LOW_MOOD_DAYS - 1):
        return
    if any(latest_per_day[d] > LOW_MOOD for d in days):
        return
    year, week, _ = days[0].isocalendar()
    text = TEXT["alerts"]["low_mood"].format(address=address_of(member))
    create_alert(session, member.family_id, member.id, AlertLevel.ACTION, "low_mood", text, f"low_mood:{member.id}:{year}-W{week}", now)


def _by_call(session: Session, model, call: Call) -> list:
    return list(session.scalars(select(model).where(model.call_id == call.id, model.shared.is_(True)).order_by(model.id)))


def summary_lines(session: Session, call: Call, member: Member) -> list[str]:
    text = TEXT["summary"]
    health = [text["mood"].format(score=m.score) for m in _by_call(session, Mood, call)]
    health += [reading_label(r) for r in _by_call(session, Reading, call)]
    health += [text["concern"].format(text=c) for c in _remembered(call, "concerns")]
    expenses = _by_call(session, Expense, call)
    needs = [n.text for n in _by_call(session, Need, call)]
    lines = []
    if health:
        lines.append(f"{address_of(member)}: {', '.join(health)}.")
    if expenses:
        categories = sorted({e.category for e in expenses if e.category})
        spent = text["spent"].format(amount=rupees(sum(e.amount_paise for e in expenses)))
        lines.append(f"{spent} ({', '.join(categories)})." if categories else f"{spent}.")
    if needs:
        lines.append(text["needs"].format(items=", ".join(needs)))
    return lines


def send_summary(session: Session, call: Call, member: Member, now: datetime) -> None:
    owner = caregiver(session, call.family_id)
    lines = summary_lines(session, call, member)
    if owner and lines:
        notify(session, call.family_id, owner.id, "\n".join(lines), now)


class CheckInItem:
    def prompt(self, session: Session, reminder: Reminder, event) -> dict:
        member = reminder.for_member
        text = TEXT["check_in"]
        who = owner_name(caregiver(session, reminder.family_id))
        questions = [
            {"key": q["key"], "text": q["text"]} for q in text["questions"] if member.mood_consent or not q.get("mood_consent")
        ]
        return {
            "prompt": text["prompt"].format(address=address_of(member)),
            "expects_answer": True,
            "questions": questions,
            "pass_on": text["pass_on"].format(caregiver=who),
            "read_back": True,
        }

    def on_answer(self, session: Session, call: Call, event, result: CallResult, now: datetime) -> None:
        holds_first = sorted(result.tools, key=lambda t: t.name != "hold_back")
        run_tools(session, call, event, CallResult(result.outcome, result.replies, holds_first, result.transcript), now)
        reply = result.replies.get(event.id)
        if result.tools_for(event.id) or (reply and reply.strip()):
            resolve(event, EventStatus.DONE, now, reply)
        else:
            resolve(event, EventStatus.MISSED, now, reason="unclear")
        session.flush()
        send_summary(session, call, session.get(Member, call.member_id), now)


def month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    following = date(year + month // 12, month % 12 + 1, 1)
    return ist_at(date(year, month, 1), time(0, 0)), ist_at(following, time(0, 0))


def current_month(now: datetime) -> tuple[int, int]:
    local = to_ist(now)
    return local.year, local.month


def shared_expenses(session: Session, family_id: int, start: datetime, end: datetime, member_id: int | None = None) -> list[Expense]:
    query = select(Expense).where(Expense.family_id == family_id, Expense.shared.is_(True), Expense.at >= start, Expense.at < end)
    if member_id is not None:
        query = query.where(Expense.member_id == member_id)
    return list(session.scalars(query.order_by(Expense.at.desc(), Expense.id.desc())))


def latest_readings(session: Session, member_id: int) -> list[dict]:
    found = []
    for kind in READING_KINDS:
        row = session.scalar(
            select(Reading).where(Reading.member_id == member_id, Reading.kind == kind, Reading.shared.is_(True)).order_by(Reading.at.desc(), Reading.id.desc()).limit(1)
        )
        if row:
            found.append(reading_out(row))
    return found


def mood_trend(session: Session, member_id: int, limit: int = 7) -> list[dict]:
    rows = session.scalars(select(Mood).where(Mood.member_id == member_id, Mood.shared.is_(True)).order_by(Mood.at.desc()).limit(limit))
    return [{"score": m.score, "words": m.words, "at_ist": to_ist(m.at).isoformat()} for m in reversed(list(rows))]


def care_section(session: Session, family_id: int, now: datetime) -> list[dict]:
    start, end = month_bounds(*current_month(now))
    elders = session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER).order_by(Member.id))
    return [
        {
            "member_id": m.id,
            "name": m.name,
            "readings": latest_readings(session, m.id),
            "mood_trend": mood_trend(session, m.id) if m.mood_consent else None,
            "expenses_month_paise": sum(e.amount_paise for e in shared_expenses(session, family_id, start, end, m.id)),
        }
        for m in elders
    ]


DEMO_EXPENSES = [(1, 45_000, "medicine", "BP tablets"), (2, 12_000, "groceries", "vegetables"), (4, 8_000, "transport", "auto to temple"), (6, 60_000, "groceries", "monthly provisions")]
DEMO_READINGS = [
    (1, {"kind": "bp", "systolic": 138, "diastolic": 88, "unit": "mmHg"}),
    (2, {"kind": "bp", "systolic": 142, "diastolic": 90, "unit": "mmHg"}),
    (1, {"kind": "sugar", "value": 126.0, "unit": "mg/dL"}),
]
DEMO_MOODS = [(3, 4), (2, 3), (1, 4)]


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma, fid = demo.members["amma"], demo.family.id
    amma.mood_consent = True
    session.add(
        Reminder(
            family_id=fid,
            for_member_id=amma.id,
            reminded_member_id=amma.id,
            kind=ReminderKind.CHECK_IN,
            title="Daily check-in",
            channel=Channel.CALL,
            schedule={"type": "daily", "times": ["18:30"]},
            done_rule=DoneRule.ACK,
        )
    )
    session.add_all(Expense(family_id=fid, member_id=amma.id, amount_paise=a, category=c, note=n, at=now - timedelta(days=d)) for d, a, c, n in DEMO_EXPENSES)
    session.add_all(Reading(family_id=fid, member_id=amma.id, at=now - timedelta(days=d), **fields) for d, fields in DEMO_READINGS)
    session.add_all(Mood(family_id=fid, member_id=amma.id, score=s, at=now - timedelta(days=d)) for d, s in DEMO_MOODS)


def register() -> None:
    register_item(ReminderKind.CHECK_IN, CheckInItem())
    for name, tool in TOOLS.items():
        register_tool(name, _guarded(name, tool))
    register_section("care", care_section)
    register_seeder(seed_demo)
