from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ADULT_ROLES,
    Alert,
    AlertLevel,
    Conversation,
    EventStatus,
    FamilyMembership,
    Member,
    MemberStatus,
    Mood,
    Notification,
    Postcard,
    PushSubscription,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
    UserAccount,
)
from app.notifications import notify
from app.scheduler import register_periodic
from app.services import push
from app.timeutil import ist_at, ist_date, to_ist, zone_of

SUMMARY_AT = time(20, 0)
CHANNEL = "summary"
MAX_NOTES = 5


def _dose_line(session: Session, elder: Member, start: datetime, now: datetime) -> str | None:
    events = session.scalars(
        select(ReminderEvent)
        .join(Reminder)
        .where(
            Reminder.for_member_id == elder.id,
            Reminder.kind == ReminderKind.MEDICINE,
            ReminderEvent.scheduled_for >= start,
            ReminderEvent.scheduled_for <= now,
        )
    ).all()
    if not events:
        return None
    done = sum(1 for e in events if e.status == EventStatus.DONE)
    return f"{elder.form_of_address or elder.name} confirmed {done} of {len(events)} medicines"


def summary_text(session: Session, family_id: int, start: datetime, now: datetime) -> str | None:
    elders = session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER, Member.status == MemberStatus.ACTIVE))
    lines = [line for line in (_dose_line(session, e, start, now) for e in elders) if line]
    notes = session.scalars(
        select(Alert.text)
        .where(Alert.family_id == family_id, Alert.level == AlertLevel.INFO, Alert.created_at >= start, Alert.handled_at.is_(None))
        .order_by(Alert.created_at)
        .limit(MAX_NOTES)
    ).all()
    lines.extend(notes)
    if not lines:
        return None
    return "Good to know today: " + " · ".join(lines)


def evening_summary(session: Session, now: datetime) -> None:
    local = to_ist(now)
    if local.time() < SUMMARY_AT:
        return
    start = ist_at(ist_date(now), time(0, 0))
    sent = select(Notification.member_id).where(Notification.channel == CHANNEL, Notification.created_at >= start, Notification.member_id.is_not(None))
    helpers = session.scalars(
        select(Member).where(Member.role.in_(ADULT_ROLES), Member.status != MemberStatus.DECEASED, Member.id.not_in(sent))
    ).all()
    texts: dict[int, str | None] = {}
    for member in helpers:
        if member.family_id not in texts:
            texts[member.family_id] = summary_text(session, member.family_id, start, now)
        if texts[member.family_id]:
            notify(session, member.family_id, member.id, texts[member.family_id], now, channel=CHANNEL)


WEEKLY = "weekly"
WEEK = timedelta(days=7)
DIGEST_DAY, DIGEST_AT = 6, time(18, 0)


def _week_lines(session: Session, elder: Member, start: datetime, now: datetime) -> list[str]:
    name = elder.form_of_address or elder.name
    lines = [line for line in [_dose_line(session, elder, start, now)] if line]
    talks = session.scalars(select(Conversation).where(Conversation.elder_id == elder.id, Conversation.at >= start, Conversation.at <= now)).all()
    callers = sorted({c.with_member_id for c in talks if c.with_member_id})
    names = dict(session.execute(select(Member.id, Member.name).where(Member.id.in_(callers))).all()) if callers else {}
    lines.append(f"{len(talks)} {'call' if len(talks) == 1 else 'calls'} with {name}" + (f" ({', '.join(names[i] for i in callers if i in names)})" if names else "") if talks else f"No calls with {name} logged this week")
    cards = session.scalar(
        select(func.count(Postcard.id)).where((Postcard.from_member_id == elder.id) | (Postcard.to_member_id == elder.id), Postcard.created_at >= start, Postcard.created_at <= now)
    )
    if cards:
        lines.append(f"{cards} {'voice postcard' if cards == 1 else 'voice postcards'}")
    if elder.mood_consent:
        scores = session.scalars(select(Mood.score).where(Mood.member_id == elder.id, Mood.shared.is_(True), Mood.at >= start, Mood.at <= now)).all()
        if scores:
            lines.append(f"mood about {round(sum(scores) / len(scores), 1)}/5")
    return lines


def weekly_text(session: Session, family_id: int, now: datetime) -> str | None:
    elders = session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER, Member.status == MemberStatus.ACTIVE)).all()
    parts = [f"{e.form_of_address or e.name}: " + " · ".join(lines) for e in elders if (lines := _week_lines(session, e, now - WEEK, now))]
    return "This week: " + "\n".join(parts) if parts else None


def _digest_due(member: Member, now: datetime) -> bool:
    local = now.astimezone(zone_of(member.time_zone))
    return local.weekday() == DIGEST_DAY and local.time() >= DIGEST_AT


def _push_member(session: Session, member: Member) -> None:
    if not push.enabled():
        return
    rows = session.execute(
        select(PushSubscription, UserAccount.language)
        .join(UserAccount, UserAccount.id == PushSubscription.user_id)
        .join(FamilyMembership, FamilyMembership.user_id == PushSubscription.user_id)
        .where(FamilyMembership.member_id == member.id)
    ).all()
    push.push_rows(session, rows, (push.WEEK_TITLE, push.WEEK_BODY), "/family")


def weekly_digest(session: Session, now: datetime) -> None:
    recent = select(Notification.member_id).where(Notification.channel == WEEKLY, Notification.created_at >= now - timedelta(days=6))
    away = session.scalars(
        select(Member).where(Member.role.in_(ADULT_ROLES), Member.status == MemberStatus.ACTIVE, Member.time_zone.is_not(None), Member.id.not_in(recent))
    ).all()
    texts: dict[int, str | None] = {}
    for member in away:
        if not _digest_due(member, now):
            continue
        if member.family_id not in texts:
            texts[member.family_id] = weekly_text(session, member.family_id, now)
        if texts[member.family_id]:
            notify(session, member.family_id, member.id, texts[member.family_id], now, channel=WEEKLY)
            _push_member(session, member)


def register() -> None:
    register_periodic(evening_summary)
    register_periodic(weekly_digest)
