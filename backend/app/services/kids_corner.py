import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.calls.service import address_of
from app.languages import Language
from app.models import (
    Channel,
    DoneRule,
    EventStatus,
    KidCard,
    KidStar,
    KidUpdate,
    Member,
    Notification,
    ParentConsent,
    Postcard,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
    Story,
    TranslationStatus,
)
from app.notifications import notify
from app.reminders import schedule as sched
from app.reminders.engine import ReminderRuleError, validate_reminder
from app.services import activity, closeness, joys
from app.services.demo import DemoFamily, register_seeder
from app.services.joys_content import RIDDLES
from app.services.kids import grandparent_word, parent_of
from app.services.kids_words import WORDS
from app.services.safety import mask_secrets
from app.services.translation import translate
from app.textmatch import normalise
from app.timeutil import ist_at, ist_date, ist_iso, parse_hhmm

LITTLE_UNDER = 5
SIMPLE_UNDER = 13
CARD_CHARS = 400
VOICE_ONLY = "🎙️"
CARD_STORIES = 5
UPDATES_SHOWN = 3
CARD_KINDS = ("memory", "story", "recipe")
TASK_KINDS = (ReminderKind.HABIT, ReminderKind.OTHER)
CALL_TASK = "Call Paati"
REQUEST_GAP = timedelta(minutes=10)
SEED_AGE = timedelta(days=2)
RIDDLE_PREFIX = "🧩 "
STAR_TEXT = {"task": "finished {label}", "word": "learned the word {label}", "riddle": "solved Paati's riddle"}
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
GROWN_UP_TOPICS = [
    "bomb", "explosive", "gun", "pistol", "rifle", "shoot someone", "kill someone", "murder", "stab", "knife someone", "poison",
    "suicide", "kill myself", "hurt myself", "cut myself", "drugs", "cocaine", "heroin", "weed", "ganja", "alcohol", "vodka",
    "sex", "porn", "naked", "nude", "how to steal", "hack into",
    "बम", "बंदूक", "मार डालो", "ज़हर", "जहर", "आत्महत्या", "ड्रग्स", "गांजा",
    "வெடிகுண்டு", "துப்பாக்கி", "கொலை", "விஷம்", "தற்கொலை", "போதை",
]
GROWN_UP = "That one is a question for {parent}. Ask them first."


class KidError(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Rewriter(Protocol):
    def rewrite(self, text: str, language: str) -> str | None: ...


class NullRewriter:
    def rewrite(self, text: str, language: str) -> str | None:
        return None


_rewriter: Rewriter = NullRewriter()


def get_rewriter() -> Rewriter:
    return _rewriter


def set_rewriter(rewriter: Rewriter) -> None:
    global _rewriter
    _rewriter = rewriter


@dataclass(frozen=True)
class Kid:
    child: Member
    parent: Member
    elder: Member | None


def kid_mode(member: Member, today: date) -> str:
    if member.birth_date is None:
        return "simple"
    years = today.year - member.birth_date.year - ((today.month, today.day) < (member.birth_date.month, member.birth_date.day))
    if years < LITTLE_UNDER:
        return "little"
    return "simple" if years < SIMPLE_UNDER else "teen"


def elder_of(session: Session, family_id: int) -> Member | None:
    return session.scalar(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER).order_by(Member.id))


def kid_of(session: Session, family_id: int, child_id: int) -> Kid:
    child = session.get(Member, child_id)
    if child is None or child.family_id != family_id or child.role != Role.CHILD:
        raise KidError(404, "child not found")
    if session.scalar(select(ParentConsent.id).where(ParentConsent.child_id == child.id)) is None:
        raise KidError(403, "a parent's consent is needed first")
    return Kid(child, parent_of(session, child), elder_of(session, family_id))


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _stars(session: Session, child_id: int) -> list[KidStar]:
    return list(session.scalars(select(KidStar).where(KidStar.child_id == child_id).order_by(KidStar.at.desc(), KidStar.id.desc())))


def stars_this_week(stars: list[KidStar], today: date) -> int:
    first = _week_start(today)
    return sum(1 for s in stars if ist_date(s.at) >= first)


def streak(stars: list[KidStar], today: date) -> int:
    days = {ist_date(s.at) for s in stars if s.kind == "task"}
    day = today if today in days else today - timedelta(days=1)
    count = 0
    while day in days:
        count += 1
        day -= timedelta(days=1)
    return count


def award(session: Session, kid: Kid, kind: str, ref: str, label: str, now: datetime) -> bool:
    if session.scalar(select(KidStar.id).where(KidStar.child_id == kid.child.id, KidStar.kind == kind, KidStar.ref == ref)):
        return False
    session.add(KidStar(family_id=kid.child.family_id, child_id=kid.child.id, kind=kind, ref=ref, label=label[:200], at=now))
    session.flush()
    return True


def _task_title(child: Member, title: str) -> str:
    return title.removeprefix(f"{child.name}: ")


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = ist_at(day, parse_hhmm("00:00"))
    return start, start + timedelta(days=1)


def _task_reminders(session: Session, child: Member) -> list[Reminder]:
    return list(
        session.scalars(
            select(Reminder).where(
                Reminder.for_member_id == child.id,
                Reminder.active.is_(True),
                Reminder.archived.is_(False),
                Reminder.kind.in_(TASK_KINDS),
            )
        )
    )


def tasks_today(session: Session, kid: Kid, now: datetime) -> list[dict]:
    day = ist_date(now)
    start, end = _day_bounds(day)
    done = {s.ref for s in _stars(session, kid.child.id) if s.kind == "task"}
    rows = []
    for reminder in _task_reminders(session, kid.child):
        for at in sched.occurrences(reminder.schedule, start, end):
            rows.append(
                {
                    "reminder_id": reminder.id,
                    "title": _task_title(kid.child, reminder.title),
                    "at_ist": ist_iso(at),
                    "done": f"{reminder.id}:{day}" in done,
                }
            )
    return sorted(rows, key=lambda r: r["at_ist"])


def complete_task(session: Session, kid: Kid, reminder_id: int, now: datetime) -> dict:
    row = next((t for t in tasks_today(session, kid, now) if t["reminder_id"] == reminder_id), None)
    if row is None:
        raise KidError(404, "task not found")
    day = ist_date(now)
    earned = award(session, kid, "task", f"{reminder_id}:{day}", row["title"], now)
    start, end = _day_bounds(day)
    for event in session.scalars(
        select(ReminderEvent).where(
            ReminderEvent.reminder_id == reminder_id,
            ReminderEvent.scheduled_for >= start,
            ReminderEvent.scheduled_for < end,
            ReminderEvent.status.in_((EventStatus.PENDING, EventStatus.DELIVERED, EventStatus.LATER)),
        )
    ):
        event.status = EventStatus.DONE
        event.outcome_text = "by kid"
        event.resolved_at = now
    return {"earned": earned}


def add_task(session: Session, kid: Kid, title: str, at: str, now: datetime) -> Reminder:
    if kid_mode(kid.child, ist_date(now)) != "teen":
        raise KidError(403, "teens add their own tasks")
    clean = mask_secrets(title).strip()
    if not clean:
        raise KidError(422, "a task needs a title")
    reminder = Reminder(
        family_id=kid.child.family_id,
        for_member_id=kid.child.id,
        reminded_member_id=kid.parent.id,
        kind=ReminderKind.HABIT,
        title=f"{kid.child.name}: {clean[:120]}",
        channel=Channel.NOTIFICATION,
        schedule={"type": "daily", "times": [at]},
        done_rule=DoneRule.TAP,
    )
    try:
        validate_reminder(session, reminder)
    except (ReminderRuleError, sched.ScheduleError, ValueError) as error:
        raise KidError(422, str(error)) from error
    session.add(reminder)
    session.flush()
    return reminder


def word_of_day(language: str, day: date) -> dict | None:
    words = WORDS.get(language)
    if not words:
        return None
    word, meaning = words[day.toordinal() % len(words)]
    return {"word": word, "meaning": meaning, "language": language}


def _distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def word_matches(heard: str, word: str) -> bool:
    target = normalise(word).strip()
    spoken = normalise(heard).strip()
    if not target or not spoken:
        return False
    allowed = len(target) // 3
    return any(_distance(candidate, target) <= allowed for candidate in {spoken, *spoken.split()})


def check_word(session: Session, kid: Kid, heard: str, now: datetime) -> dict:
    if kid.elder is None:
        raise KidError(404, "no grandparent in this family")
    today = word_of_day(kid.elder.language, ist_date(now))
    if today is None:
        raise KidError(422, "no words for this language yet")
    correct = word_matches(mask_secrets(heard), today["word"])
    earned = correct and award(session, kid, "word", f"{ist_date(now)}", today["word"], now)
    if earned:
        closeness.send_postcard(
            session, kid.child, kid.elder, f"I learned the word '{today['word']}' today! ({today['meaning']})", now, recorded_by=kid.parent
        )
    return {"correct": correct, "earned": bool(earned), **today}


def riddle_of_day(kid: Kid, day: date) -> dict:
    index = day.toordinal() % len(RIDDLES)
    question, answers = joys._riddle(index, kid.child.language)
    return {"index": index, "question": question, "language": kid.child.language, "answers": answers}


def answer_riddle(session: Session, kid: Kid, text: str, reveal: bool, now: datetime) -> dict:
    riddle = riddle_of_day(kid, ist_date(now))
    correct = joys._matches(mask_secrets(text), riddle["answers"])
    earned = correct and award(session, kid, "riddle", f"{ist_date(now)}", riddle["question"], now)
    return {"correct": correct, "earned": bool(earned), "answer": riddle["answers"][0] if correct or reveal else None}


GROWN_UP_RE = re.compile(
    "|".join(rf" {re.escape(t)}(?:s|es|ed|ing)? " if t.isascii() else re.escape(t) for t in (normalise(topic).strip() for topic in GROWN_UP_TOPICS))
)


def grown_up_topic(text: str) -> bool:
    return bool(GROWN_UP_RE.search(normalise(text)))


def _safe_words(kid: Kid, text: str) -> str:
    body = mask_secrets(text).strip()
    if not body:
        raise KidError(422, "write something first")
    if grown_up_topic(body):
        raise KidError(422, GROWN_UP.format(parent=kid.parent.form_of_address or kid.parent.name if kid.parent else "a grown-up"))
    return body


def log_update(session: Session, kid: Kid, text: str, now: datetime) -> KidUpdate:
    row = KidUpdate(family_id=kid.child.family_id, child_id=kid.child.id, text=_safe_words(kid, text), created_at=now)
    session.add(row)
    session.flush()
    return row


def recent_updates(session: Session, kid: Kid) -> list[dict]:
    rows = session.scalars(
        select(KidUpdate).where(KidUpdate.child_id == kid.child.id).order_by(KidUpdate.created_at.desc(), KidUpdate.id.desc()).limit(UPDATES_SHOWN)
    )
    return [{"id": r.id, "text": r.text, "created_at_ist": ist_iso(r.created_at)} for r in rows]


def send_to_elder(session: Session, kid: Kid, text: str, riddle: bool, now: datetime) -> Postcard:
    if kid.elder is None:
        raise KidError(404, "no grandparent in this family")
    body = _safe_words(kid, text)
    try:
        return closeness.send_postcard(session, kid.child, kid.elder, f"{RIDDLE_PREFIX if riddle else ''}{body}", now, recorded_by=kid.parent)
    except closeness.ClosenessError as error:
        raise KidError(422, str(error)) from error


def request_call(session: Session, kid: Kid, now: datetime) -> dict:
    if kid.elder is None:
        raise KidError(404, "no grandparent in this family")
    text = f"{kid.child.name} wants to call {grandparent_word(kid.elder)}. Please call and tap Call & Log."
    recent = session.scalar(
        select(Notification.id).where(Notification.member_id == kid.parent.id, Notification.text == text, Notification.created_at >= now - REQUEST_GAP)
    )
    if recent is None:
        notify(session, kid.child.family_id, kid.parent.id, text, now)
    return {"requested": True, "parent": address_of(kid.parent)}


def _plain_card(session: Session, story: Story, child: Member) -> str:
    if story.language == child.language:
        return story.text
    return translate(story.text, story.language, child.language).text or story.translated_text or story.text


def _capped(text: str) -> str:
    if len(text) <= CARD_CHARS:
        return text
    return text[:CARD_CHARS].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def _valid(text: str | None) -> str | None:
    clean = (text or "").strip()
    return clean if clean and len(clean) <= CARD_CHARS else None


def card_text(session: Session, story: Story, kid: Kid, now: datetime) -> str:
    cached = session.scalar(select(KidCard.text).where(KidCard.story_id == story.id, KidCard.child_id == kid.child.id))
    if cached:
        return cached
    plain = _plain_card(session, story, kid.child)
    rewriter = get_rewriter()
    if isinstance(rewriter, NullRewriter):
        return _capped(plain.strip())
    try:
        rewritten = _valid(rewriter.rewrite(plain, kid.child.language))
    except Exception:
        return _capped(plain.strip())
    card = rewritten or _capped(plain.strip())
    session.add(KidCard(family_id=story.family_id, story_id=story.id, child_id=kid.child.id, text=card, created_at=now))
    session.flush()
    return card


def cards(session: Session, kid: Kid, now: datetime) -> list[dict]:
    stories = session.scalars(
        select(Story)
        .where(
            Story.family_id == kid.child.family_id,
            Story.kind.in_(CARD_KINDS),
            Story.text != VOICE_ONLY,
            Story.question.is_(None),
            or_(Story.for_child_id.is_(None), Story.for_child_id == kid.child.id),
        )
        .order_by(Story.created_at.desc(), Story.id.desc())
        .limit(CARD_STORIES)
    )
    return [{"story_id": s.id, "text": card_text(session, s, kid, now), "created_at_ist": ist_iso(s.created_at)} for s in stories]


def screen(session: Session, kid: Kid, now: datetime) -> dict:
    day = ist_date(now)
    names = closeness.names_of(session, kid.child.family_id)
    stars = _stars(session, kid.child.id)
    elder = kid.elder
    inbox = (
        session.scalars(select(Postcard).where(Postcard.to_member_id == kid.child.id).order_by(Postcard.created_at.desc(), Postcard.id.desc()).limit(5))
        if elder
        else []
    )
    bedtime = session.scalars(select(Story).where(Story.for_child_id == kid.child.id).order_by(Story.created_at.desc(), Story.id.desc()).limit(3))
    today_word = word_of_day(elder.language, day) if elder else None
    return {
        "child": {"id": kid.child.id, "name": kid.child.name, "language": kid.child.language},
        "mode": kid_mode(kid.child, day),
        "parent": address_of(kid.parent),
        "grandparent": {"id": elder.id, "name": address_of(elder), "word": grandparent_word(elder), "language": elder.language} if elder else None,
        "postcards": [closeness.postcard_out(c, names) for c in inbox],
        "stories": [closeness.story_out(s, names) for s in bedtime],
        "tasks": tasks_today(session, kid, now),
        "updates": recent_updates(session, kid),
        "stars_week": stars_this_week(stars, day),
        "streak": streak(stars, day),
        "word": {**today_word, "done": any(s.kind == "word" and s.ref == str(day) for s in stars)} if today_word else None,
        "riddle": {**{k: v for k, v in riddle_of_day(kid, day).items() if k != "answers"}, "done": any(s.kind == "riddle" and s.ref == str(day) for s in stars)},
    }


def _star_items(session: Session, family_id: int, names: dict[int, str], limit: int) -> list[dict]:
    rows = session.scalars(select(KidStar).where(KidStar.family_id == family_id).order_by(KidStar.at.desc()).limit(limit))
    return [
        activity.entry(s.at, "kid", s.id, names.get(s.child_id), f"⭐ {STAR_TEXT.get(s.kind, s.kind).format(label=s.label)}")
        for s in rows
    ]


def _update_items(session: Session, family_id: int, names: dict[int, str], limit: int) -> list[dict]:
    rows = session.scalars(select(KidUpdate).where(KidUpdate.family_id == family_id).order_by(KidUpdate.created_at.desc()).limit(limit))
    return [activity.entry(r.created_at, "kid_note", r.id, names.get(r.child_id), r.text) for r in rows]


def _weekly(demo: DemoFamily, child: Member, parent: Member, title: str, schedule: dict, kind: str = ReminderKind.HABIT) -> Reminder:
    return Reminder(
        family_id=demo.family.id,
        for_member_id=child.id,
        reminded_member_id=parent.id,
        kind=kind,
        title=f"{child.name}: {title}",
        channel=Channel.NOTIFICATION,
        schedule=schedule,
        done_rule=DoneRule.TAP,
    )


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    m = demo.members
    priya, amma, arjun = m["priya"], m["amma"], m["arjun"]
    weekday = WEEKDAYS[demo.today.weekday()]
    reminders = [
        _weekly(demo, arjun, priya, "Finish homework", {"type": "daily", "times": ["17:00"]}),
        _weekly(demo, arjun, priya, "Read for 15 minutes", {"type": "daily", "times": ["19:00"]}),
        _weekly(demo, arjun, priya, "Pack school bag", {"type": "daily", "times": ["20:00"]}),
    ]
    reminders += [_weekly(demo, m[name], priya, CALL_TASK, {"type": "weekly", "days": [weekday], "times": ["18:00"]}) for name in ("arjun", "kavya", "meera")]
    session.add_all(reminders)
    session.add(
        Story(
            family_id=demo.family.id,
            elder_id=amma.id,
            kind="story",
            text="நான் சின்ன வயசுல தெருவுல நண்பர்களோட கிட்டிப்புள் விளையாடுவேன். மாலை நேரத்துல அம்மா கூப்பிடற வரைக்கும் விளையாடிட்டே இருப்போம்.",
            language=amma.language,
            translated_text="When I was little I played gilli-danda with my friends in the street. We played until our mothers called us home in the evening.",
            translation_status=TranslationStatus.DONE,
            created_at=now - SEED_AGE,
        )
    )
    question_ta, _ = joys._riddle(0, Language.TAMIL)
    question_en, _ = joys._riddle(0, Language.ENGLISH)
    session.add(
        Postcard(
            family_id=demo.family.id,
            from_member_id=amma.id,
            to_member_id=arjun.id,
            original_text=f"{RIDDLE_PREFIX}{question_ta}",
            original_language=amma.language,
            target_language=arjun.language,
            translated_text=f"{RIDDLE_PREFIX}{question_en}",
            translation_status=TranslationStatus.DONE,
            created_at=now - SEED_AGE,
            delivered_at=now - SEED_AGE,
        )
    )


def register() -> None:
    register_seeder(seed_demo)
    activity.register_source(_star_items)
    activity.register_source(_update_items)
