from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert, CaptureDecision, CaptureVerdict, Call, Conversation, Expense, Need, Postcard, Story
from app.notifications import rupees
from app.services.closeness import names_of
from app.services.needs import CLOSED
from app.timeutil import ist_iso

LIMIT = 50
VERDICT_BADGES = {
    CaptureVerdict.SAVED_SHARED: "saved",
    CaptureVerdict.SAVED_PRIVATE: "private",
    CaptureVerdict.ESCALATED: "escalated",
    CaptureVerdict.DROPPED: "ignored",
}
MEMBER_PREFIX = "member:"
SOURCES: list = []


def register_source(source) -> None:
    if source not in SOURCES:
        SOURCES.append(source)


def _recent(session: Session, model, family_id: int, order, limit: int, *where):
    return session.scalars(select(model).where(model.family_id == family_id, *where).order_by(order.desc()).limit(limit))


def entry(at: datetime, kind: str, key, who: str | None, text: str, translated_text: str | None = None, badge: str | None = None) -> dict:
    item = {"at": at, "id": f"{kind}:{key}", "kind": kind, "who": who, "text": text}
    if translated_text:
        item["translated_text"] = translated_text
    if badge:
        item["badge"] = badge
    return item


def _need_text(need: Need, names: dict[int, str]) -> str:
    return f"{need.text} · {names.get(need.claimed_by_id, 'someone')} is on it" if need.claimed_by_id else need.text


def _decision_who(row: CaptureDecision, names: dict[int, str]) -> str | None:
    if row.source.startswith(MEMBER_PREFIX) and row.source[len(MEMBER_PREFIX):].isdigit():
        return names.get(int(row.source[len(MEMBER_PREFIX):]))
    return names.get(row.elder_id)


def feed(session: Session, family_id: int, now: datetime, limit: int = LIMIT) -> list[dict]:
    names = names_of(session, family_id)
    decisions = list(_recent(session, CaptureDecision, family_id, CaptureDecision.created_at, limit))
    linked = {(d.target_table, d.target_id) for d in decisions if d.target_table}
    needs = {n.id: n for n in _recent(session, Need, family_id, Need.created_at, limit, Need.shared.is_(True))}
    items = []
    useful = {d.trace_id for d in decisions if d.verdict != CaptureVerdict.DROPPED}
    for d in decisions:
        if d.verdict == CaptureVerdict.DROPPED and d.trace_id in useful:
            continue
        text = d.summary or d.utterance
        if d.target_table == "needs" and d.target_id in needs and d.verdict == CaptureVerdict.SAVED_SHARED:
            text = f"Needs: {_need_text(needs[d.target_id], names)}"
        badge = VERDICT_BADGES.get(d.verdict, d.verdict)
        if d.target_table == "needs" and d.target_id in needs and needs[d.target_id].status in CLOSED:
            badge = needs[d.target_id].status
        items.append(entry(d.created_at, "intake", d.id, _decision_who(d, names), text, badge=badge))
    for n in needs.values():
        if ("needs", n.id) not in linked:
            items.append(entry(n.created_at, "need", n.id, names.get(n.member_id), _need_text(n, names), badge="open" if n.status == "open" else n.status))
    for e in _recent(session, Expense, family_id, Expense.at, limit, Expense.shared.is_(True)):
        if ("expenses", e.id) not in linked:
            detail = " · ".join(filter(None, [e.category, e.note]))
            items.append(entry(e.at, "expense", e.id, names.get(e.member_id), f"{rupees(e.amount_paise)} {detail}".strip()))
    for a in _recent(session, Alert, family_id, Alert.created_at, limit, Alert.kind != "need"):
        if ("alerts", a.id) not in linked:
            items.append(entry(a.created_at, "alert", a.id, names.get(a.member_id), a.text, badge=a.level))
    for c in _recent(session, Postcard, family_id, Postcard.created_at, limit):
        items.append(entry(c.created_at, "message", c.id, names.get(c.from_member_id), c.original_text, c.translated_text))
    for s in _recent(session, Story, family_id, Story.created_at, limit):
        items.append(entry(s.created_at, "story", s.id, names.get(s.elder_id), s.text, s.translated_text, badge=s.kind))
    for c in _recent(session, Call, family_id, Call.scheduled_for, limit, Call.scheduled_for <= now):
        items.append(entry(c.scheduled_for, "call", c.id, names.get(c.member_id), c.purpose.replace("_", " "), badge=c.status))
    for c in _recent(session, Conversation, family_id, Conversation.at, limit):
        items.append(entry(c.at, "conversation", c.id, names.get(c.with_member_id), f"{c.kind} with {names.get(c.elder_id)}", badge="real"))
    for source in SOURCES:
        items.extend(source(session, family_id, names, limit))
    items.sort(key=lambda i: i["at"], reverse=True)
    return [{**i, "at": ist_iso(i["at"])} for i in items[:limit]]
