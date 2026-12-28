import re
from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.calls.registry import CallResult, register_purpose, register_script_hook
from app.calls.service import address_of, new_call
from app.models import AlertLevel, Call, CallStatus, ConsentStatus, Member, Role
from app.models.care import ElderPrefs
from app.policy import stopped_reason, window_for
from app.reminders.call_policy import deliver_time
from app.reminders.engine import REMINDER_CALL, reopen_lifted
from app.services.safety import SimplePurpose, owner_name
from app.timeutil import ist_at, ist_date, parse_hhmm

CONSENT = "consent"
PRACTICE = "practice"
PRACTICE_DELAY = timedelta(minutes=1)
SPEECH_RATES = ("normal", "slow", "slower")
DEFAULT_RATES = {Role.ELDER: "slow"}
WINDOW_FLOOR, WINDOW_CEILING = time(9, 0), time(20, 0)
HHMM = re.compile(r"([01]\d|2[0-3]):[0-5]\d")

TEXT = {
    CONSENT: {
        "lines": [
            "I am a computer helper, set up by {caregiver}.",
            "I will call to remind you about tablets and to ask how your day is going.",
            "I will never ask you for money, an OTP, a PIN, or ask you to install anything.",
            "Your voice is not recorded. I only pass on what you agree to share with {caregiver}.",
            "You can say stop these calls at any time, on any call.",
        ],
        "consent": "Is it all right if I call you? Please say yes or no.",
        "mood_consent": "May I also listen for how you are feeling and tell {caregiver}? Please say yes or no.",
        "closing": "Thank you, {address}.",
    },
    PRACTICE: {
        "teach": [
            ("repeat", "If you want me to say something again, say repeat."),
            ("slower", "If I am too fast, say slower."),
            ("later", "If it is a bad time, say later and I will call back."),
        ],
        "speed": "Is this speed all right, or should I speak slower?",
        "best_time": "What time is best for me to call you? Any time between 9 in the morning and 8 in the evening.",
        "closing": "Well done, {address}. That was only practice, nothing was saved.",
    },
    "safety_basics": (
        "Never share an OTP or PIN with anyone. Digital arrest is always fake, no police officer arrests anyone "
        "by phone or video. Pension offices do not call. If you are unsure, hang up and tell {caregiver}."
    ),
}


def _answer(args: dict) -> str | None:
    value = str(args.get("answer", "")).strip().lower()
    return value if value in ("yes", "no") else None


def _answers(result: CallResult) -> dict[str, str]:
    found = {t.name: _answer(t.args) for t in result.tools if t.name in (CONSENT, "mood_consent")}
    return {name: answer for name, answer in found.items() if answer}


def _valid_window(args: dict) -> tuple[str, str] | None:
    start, end = args.get("start"), args.get("end")
    if not all(isinstance(v, str) and HHMM.fullmatch(v) for v in (start, end)):
        return None
    if not WINDOW_FLOOR <= parse_hhmm(start) < parse_hhmm(end) <= WINDOW_CEILING:
        return None
    return start, end


def _set_call_window(session: Session, member: Member, args: dict) -> None:
    window = _valid_window(args)
    if window:
        member.call_window_start, member.call_window_end = window


def default_rate(member: Member) -> str:
    return DEFAULT_RATES.get(member.role, "normal")


def speech_rate_for(session: Session, member: Member) -> str:
    prefs = session.get(ElderPrefs, member.id)
    return prefs.speech_rate if prefs else default_rate(member)


def _set_speech_rate(session: Session, member: Member, args: dict) -> None:
    if args.get("rate") not in SPEECH_RATES:
        return
    prefs = session.get(ElderPrefs, member.id)
    if prefs is None:
        session.add(ElderPrefs(member_id=member.id, speech_rate=args["rate"]))
    else:
        prefs.speech_rate = args["rate"]


TUNERS = {"set_call_window": _set_call_window, "set_speech_rate": _set_speech_rate}


class ConsentPurpose(SimplePurpose):
    name = CONSENT

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        member = session.get(Member, call.member_id)
        if member.consent_status == ConsentStatus.GIVEN:
            return "already_given"
        return stopped_reason(member, ist_date(now))

    def body(self, session: Session, call: Call, member: Member, owner: Member | None) -> dict:
        text = TEXT[CONSENT]
        who = owner_name(owner)
        return {
            "lines": [line.format(caregiver=who) for line in text["lines"]],
            "items": [
                {"key": "consent", "tool": "consent", "answers": ["yes", "no"], "prompt": text["consent"], "expects_answer": True},
                {
                    "key": "mood_consent",
                    "tool": "mood_consent",
                    "answers": ["yes", "no"],
                    "prompt": text["mood_consent"].format(caregiver=who),
                    "ask_if": {"key": "consent", "answer": "yes"},
                    "expects_answer": True,
                },
            ],
            "closing": text["closing"].format(address=address_of(member)),
        }

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        answers = _answers(result)
        member = session.get(Member, call.member_id)
        if CONSENT not in answers:
            return
        agreed = answers[CONSENT] == "yes"
        member.consent_status = ConsentStatus.GIVEN if agreed else ConsentStatus.DECLINED
        member.mood_consent = agreed and answers.get("mood_consent") == "yes"
        if agreed:
            reopen_lifted(session, member, now)
            new_call(session, member, PRACTICE, deliver_time(now + PRACTICE_DELAY, False, window_for(member)))
            return
        address = address_of(member)
        text = f"{address} said no to the helper's calls, so no calls will be made. You can ask again after talking to {address}."
        create_alert(session, call.family_id, member.id, AlertLevel.INFO, "consent_declined", text, f"consent_declined:{call.id}", now)


class PracticePurpose(SimplePurpose):
    name = PRACTICE

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        member = session.get(Member, call.member_id)
        if member.consent_status != ConsentStatus.GIVEN:
            return "no_consent"
        return stopped_reason(member, ist_date(now))

    def body(self, session: Session, call: Call, member: Member, owner: Member | None) -> dict:
        text = TEXT[PRACTICE]
        who = owner_name(owner)
        teach = [{"key": key, "prompt": prompt, "expects_answer": True} for key, prompt in text["teach"]]
        return {
            "practice": True,
            "items": [
                *teach,
                {"key": "speed", "tool": "set_speech_rate", "arg": "rate", "answers": list(SPEECH_RATES), "prompt": text["speed"], "expects_answer": True},
                {"key": "best_time", "tool": "set_call_window", "args": ["start", "end"], "prompt": text["best_time"], "expects_answer": True},
                {"key": "safety_basics", "prompt": TEXT["safety_basics"].format(caregiver=who), "expects_answer": False},
            ],
            "closing": text["closing"].format(address=address_of(member)),
        }

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        member = session.get(Member, call.member_id)
        for tool in result.tools:
            tuner = TUNERS.get(tool.name)
            if tuner:
                tuner(session, member, tool.args)


def _month_start(at: datetime) -> datetime:
    return ist_at(ist_date(at).replace(day=1), time(0, 0))


def _refreshed_this_month(session: Session, call: Call) -> bool:
    earlier = session.scalars(
        select(Call).where(
            Call.member_id == call.member_id,
            Call.purpose == REMINDER_CALL,
            Call.id != call.id,
            Call.status == CallStatus.COMPLETED,
            Call.scheduled_for >= _month_start(call.scheduled_for),
        )
    )
    return any("safety_refresh" in (c.script or {}) for c in earlier)


def add_safety_refresh(session: Session, call: Call, script: dict) -> None:
    member = session.get(Member, call.member_id)
    if call.purpose != REMINDER_CALL or member.role != Role.ELDER or _refreshed_this_month(session, call):
        return
    owner = session.scalar(select(Member).where(Member.family_id == call.family_id, Member.role == Role.ME))
    script["safety_refresh"] = TEXT["safety_basics"].format(caregiver=owner_name(owner))


def add_speech_rate(session: Session, call: Call, script: dict) -> None:
    script["speech_rate"] = speech_rate_for(session, session.get(Member, call.member_id))


def register() -> None:
    register_purpose(ConsentPurpose())
    register_purpose(PracticePurpose())
    register_script_hook(add_safety_refresh)
    register_script_hook(add_speech_rate)
