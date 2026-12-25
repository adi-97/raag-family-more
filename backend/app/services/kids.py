from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.service import address_of, caregiver
from app.languages import Language
from app.models import (
    Channel,
    DoneRule,
    Member,
    ParentConsent,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
    Story,
)
from app.notifications import notify, register_renderer, rupees
from app.services.dashboard import upcoming
from app.services.demo import DemoFamily, register_seeder
from app.timeutil import ist_at, ist_date, to_ist

BEDTIME = time(20, 30)
BEDTIME_STORY = "bedtime_story"
CLOSED_STATUSES = {"done", "skipped", "cancelled", "declined"}
QUIET_ELDER_KINDS = {ReminderKind.MEDICINE, ReminderKind.CHECK_IN, ReminderKind.HABIT, ReminderKind.BRIEF}
GRANDPARENT_WORDS = {Language.MALAYALAM: "Ammamma", Language.TAMIL: "Paati", Language.HINDI: "Dadi"}
DAY_FORMAT = "%a %d %b"


@dataclass(frozen=True)
class Window:
    first: date
    last: date
    heading: str
    empty: str
    weekly: bool = False


def grandparent_word(elder: Member) -> str:
    return GRANDPARENT_WORDS.get(elder.language) or address_of(elder)


def parent_of(session: Session, child: Member) -> Member | None:
    parent_id = session.scalar(select(ParentConsent.parent_id).where(ParentConsent.child_id == child.id).order_by(ParentConsent.id))
    return session.get(Member, parent_id) if parent_id else caregiver(session, child.family_id)


def bedtime_text(elder: Member, child: Member) -> str:
    return f"{grandparent_word(elder)} recorded a story for {child.name} tonight."


def announce_bedtime_story(session: Session, story: Story, elder: Member, child: Member, now: datetime) -> None:
    parent = parent_of(session, child)
    if parent is None:
        return
    bedtime = ist_at(ist_date(now), BEDTIME)
    if now >= bedtime:
        notify(session, story.family_id, parent.id, bedtime_text(elder, child), now)
        return
    session.add(
        Reminder(
            family_id=story.family_id,
            for_member_id=child.id,
            reminded_member_id=parent.id,
            kind=ReminderKind.BRIEF,
            title=f"{BEDTIME_STORY}:{story.id}",
            channel=Channel.NOTIFICATION,
            schedule={"type": "once", "at": bedtime.isoformat()},
            done_rule=DoneRule.NONE,
        )
    )


def _window(kind: str, today: date) -> Window:
    tomorrow = today + timedelta(days=1)
    if kind == "morning":
        return Window(today, today, f"Today, {today.strftime(DAY_FORMAT)}", "Nothing due today.")
    if kind == "weekly":
        last = tomorrow + timedelta(days=6)
        heading = f"The week ahead, {tomorrow.strftime(DAY_FORMAT)} to {last.strftime(DAY_FORMAT)}"
        return Window(tomorrow, last, heading, "A quiet week ahead. Nothing due.", weekly=True)
    return Window(tomorrow, tomorrow, f"Tomorrow, {tomorrow.strftime(DAY_FORMAT)}", "Nothing due tomorrow.")


def _in_scope(row: dict, window: Window, members: dict[int, Member]) -> bool:
    subject = members[row["for_member_id"]]
    if row["kind"] == ReminderKind.BRIEF or row["status"] in CLOSED_STATUSES:
        return False
    if not window.first <= ist_date(row["at"]) <= window.last:
        return False
    return subject.role == Role.CHILD or (subject.role == Role.ELDER and row["kind"] not in QUIET_ELDER_KINDS)


def _entry(row: dict, members: dict[int, Member], window: Window) -> str:
    subject, handler = members[row["for_member_id"]], members[row["reminded_member_id"]]
    title = row["title"].removeprefix(f"{subject.name}: ")
    day = f"{to_ist(row['at']).strftime('%a')} " if window.weekly else ""
    amount = f" {rupees(row['amount_paise'])}" if row["amount_paise"] is not None else ""
    by = f" ({handler.name})" if handler.id != subject.id else ""
    return f"{day}{title}{amount}{by}"


def _member_lines(rows: list[dict], members: dict[int, Member], window: Window) -> list[str]:
    lines = []
    for member in sorted((m for m in members.values() if m.role in (Role.CHILD, Role.ELDER)), key=lambda m: (m.role == Role.ELDER, m.id)):
        entries = [_entry(r, members, window) for r in rows if r["for_member_id"] == member.id]
        if entries:
            lines.append(f"{address_of(member)}: " + "; ".join(entries))
    return lines


def _tonight_lines(session: Session, family_id: int, today: date, members: dict[int, Member]) -> list[str]:
    stories = session.scalars(
        select(Story).where(Story.family_id == family_id, Story.kind == "bedtime", Story.played_at.is_(None)).order_by(Story.id)
    )
    return [
        f"Tonight: {bedtime_text(members[s.elder_id], members[s.for_child_id])} Play it at bedtime."
        for s in stories
        if s.for_child_id in members and ist_date(s.created_at) == today
    ]


def _family_members(session: Session, family_id: int) -> dict[int, Member]:
    return {m.id: m for m in session.scalars(select(Member).where(Member.family_id == family_id))}


def render_brief_kind(session: Session, family_id: int, kind: str, now: datetime) -> str:
    today = ist_date(now)
    window = _window(kind, today)
    members = _family_members(session, family_id)
    rows = [r for r in upcoming(session, family_id, now, days=9) if _in_scope(r, window, members)]
    lines = _member_lines(rows, members, window)
    if kind == "evening_prep":
        lines += _tonight_lines(session, family_id, today, members)
    if not lines:
        return window.empty
    return "\n".join([f"{window.heading}:", *lines])


def render_bedtime_notice(session: Session, story_id: int) -> str:
    story = session.get(Story, story_id)
    return bedtime_text(session.get(Member, story.elder_id), session.get(Member, story.for_child_id))


def render_brief(session: Session, event: ReminderEvent, now: datetime) -> str:
    kind, _, argument = event.reminder.title.partition(":")
    if kind == BEDTIME_STORY:
        return render_bedtime_notice(session, int(argument))
    return render_brief_kind(session, event.reminder.family_id, kind, now)


def _brief(demo: DemoFamily, parent: str, title: str, schedule: dict) -> Reminder:
    member = demo.members[parent]
    return Reminder(
        family_id=demo.family.id,
        for_member_id=member.id,
        reminded_member_id=member.id,
        kind=ReminderKind.BRIEF,
        title=title,
        channel=Channel.NOTIFICATION,
        schedule=schedule,
        done_rule=DoneRule.NONE,
    )


def seed_briefs(session: Session, demo: DemoFamily, now: datetime) -> None:
    session.add_all(
        [
            _brief(demo, "priya", "evening_prep", {"type": "daily", "times": ["20:00"]}),
            _brief(demo, "priya", "morning", {"type": "daily", "times": ["07:00"]}),
            _brief(demo, "rahul", "weekly", {"type": "weekly", "days": ["sun"], "times": ["19:00"]}),
        ]
    )


def register() -> None:
    register_renderer(ReminderKind.BRIEF, render_brief)
    register_seeder(seed_briefs)
