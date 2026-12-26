from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.registry import CallResult, ToolCall
from app.calls.service import record_call_result
from app.models import Call, CallStatus, Member, ReminderKind
from app.providers import APP
from app.reminders.acks import Ack, classify
from app.scheduler import register_periodic
from app.services.dashboard import register_section

RING_TIMEOUT = timedelta(minutes=3)
TALK_TIMEOUT = timedelta(minutes=15)
YES_NO = ("yes", "no")
SAY, REPLY, CHOICE, CHECK_IN = "say", "reply", "choice", "check_in"


def _say(text, who="helper", **extra) -> dict | None:
    return {"kind": SAY, "text": text, "who": who, **extra} if text else None


def _item_step(item: dict) -> dict | None:
    prompt = item.get("prompt") or (f"{item.get('qty', 1)} × {item['name']}" if item.get("name") else None)
    if not prompt:
        return None
    if item.get("tool") and item.get("answers"):
        step = {"kind": CHOICE, "text": prompt, "tool": item["tool"], "arg": item.get("arg", "answer"), "answers": list(item["answers"]), "key": item.get("key")}
        if item.get("ask_if"):
            step["ask_if"] = item["ask_if"]
        return step
    if item.get("kind") == ReminderKind.CHECK_IN and item.get("event_id") is not None:
        asked = " ".join(q.get("text", "") if isinstance(q, dict) else str(q) for q in item.get("questions") or [])
        return {"kind": CHECK_IN, "text": f"{prompt} {asked}".strip(), "key": item["event_id"]}
    key = item.get("event_id", item.get("key"))
    if item.get("expects_answer") and key is not None and not item.get("tool"):
        return {"kind": REPLY, "text": prompt, "key": key}
    return _say(prompt)


def steps(script: dict | None) -> list[dict]:
    s = script or {}
    family = s.get("family_message") or {}
    found = [
        _say(s.get("greeting")),
        *(_say(line) for line in s.get("lines") or []),
        _say(family.get("text"), "family", clip_id=family.get("clip_id")) if family else None,
        _say(s.get("message")),
        _say(s.get("safety_refresh"), "safety"),
        *(_item_step(i) for i in s.get("items") or [] if isinstance(i, dict)),
    ]
    if s.get("prompt"):
        key = s.get("reply_key", 0)
        found.append({"kind": REPLY, "text": s["prompt"], "key": key} if s.get("expects_answer") else _say(s["prompt"]))
    found.append(_say(s.get("closing")))
    return [{"i": i, **step} for i, step in enumerate(x for x in found if x)]


def state(call: Call) -> dict:
    return dict((call.context or {}).get("app") or {})


def _save(call: Call, values: dict) -> None:
    call.context = {**(call.context or {}), "app": {**state(call), **values}}


def ringing(session: Session, elder: Member) -> Call | None:
    return session.scalar(
        select(Call)
        .where(Call.member_id == elder.id, Call.provider == APP, Call.status == CallStatus.IN_PROGRESS)
        .order_by(Call.scheduled_for)
        .limit(1)
    )


def view(call: Call) -> dict:
    own = state(call)
    return {
        "id": call.id,
        "purpose": call.purpose,
        "language": (call.script or {}).get("language"),
        "answered": bool(own.get("answered_at")),
        "steps": steps(call.script),
        "replies": own.get("replies", {}),
    }


def answer(call: Call, now: datetime) -> None:
    if not state(call).get("answered_at"):
        _save(call, {"answered_at": now.isoformat(), "rang_at": state(call).get("rang_at") or now.isoformat()})


def remember_said(call: Call, index: int, said: str) -> None:
    _save(call, {"said": {**state(call).get("said", {}), str(index): said}})


def step_of(call: Call, index: int) -> dict:
    found = steps(call.script)
    if not 0 <= index < len(found):
        raise LookupError("no such step")
    return found[index]


def choice_of(step: dict, text: str) -> str | None:
    word = text.strip().lower()
    if word in step["answers"]:
        return word
    if tuple(step["answers"]) == YES_NO:
        ack = classify(text)
        return "yes" if ack == Ack.DONE else "no" if ack == Ack.NO else None
    return next((a for a in step["answers"] if a.lower() in word), None)


def reply(call: Call, step: dict, text: str) -> dict:
    own = state(call)
    replies = dict(own.get("replies", {}))
    if step["kind"] == CHOICE:
        picked = choice_of(step, text)
        if picked is None:
            return {"understood": False}
        replies[str(step["i"])] = picked
        tools = [t for t in own.get("tools", []) if t["step"] != step["i"]]
        tools.append({"step": step["i"], "name": step["tool"], "args": {step.get("arg", "answer"): picked}})
        _save(call, {"replies": replies, "tools": tools})
        return {"understood": True, "answer": picked}
    replies[str(step["i"])] = text.strip()
    _save(call, {"replies": replies, "keys": {**own.get("keys", {}), str(step["i"]): step["key"]}})
    return {"understood": True, "answer": text.strip()}


def _key(raw):
    return int(raw) if isinstance(raw, int) or (isinstance(raw, str) and raw.isdigit()) else raw


def finish(session: Session, call: Call, now: datetime) -> Call:
    own = state(call)
    if not own.get("answered_at"):
        return record_call_result(session, call.id, CallResult(outcome="no_answer"), now)
    keys = own.get("keys", {})
    replies = {_key(keys[i]): text for i, text in own.get("replies", {}).items() if i in keys}
    tools = [ToolCall(t["name"], t["args"], None) for t in own.get("tools", [])]
    return record_call_result(session, call.id, CallResult(outcome="answered", replies=replies, tools=tools), now)


def ring_timeout(session: Session, now: datetime) -> None:
    rows = session.scalars(select(Call).where(Call.provider == APP, Call.status == CallStatus.IN_PROGRESS)).all()
    for call in rows:
        own = state(call)
        if own.get("answered_at"):
            if now - datetime.fromisoformat(own["answered_at"]) >= TALK_TIMEOUT:
                finish(session, call, now)
            continue
        if not own.get("rang_at"):
            _save(call, {"rang_at": now.isoformat()})
        elif now - datetime.fromisoformat(own["rang_at"]) >= RING_TIMEOUT:
            record_call_result(session, call.id, CallResult(outcome="no_answer"), now)
    session.flush()


def live(session: Session, family_id: int, now: datetime) -> list[dict]:
    rows = session.scalars(
        select(Call).where(Call.family_id == family_id, Call.provider == APP, Call.status == CallStatus.IN_PROGRESS).order_by(Call.scheduled_for)
    ).all()
    return [{"id": c.id, "member_id": c.member_id, "purpose": c.purpose, "answered": bool(state(c).get("answered_at"))} for c in rows]


def register() -> None:
    register_periodic(ring_timeout)
    register_section("app_calls", live)
