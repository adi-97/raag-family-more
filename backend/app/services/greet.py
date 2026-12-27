from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChatTurn, Member, Postcard
from app.services import agent, closeness, prefs
from app.services.lines import line

QUIET = timedelta(minutes=10)
LOOK_BACK = timedelta(days=3)
MAX_MESSAGES = 3


def _last_turn(session: Session, elder: Member) -> ChatTurn | None:
    return session.scalar(select(ChatTurn).where(ChatTurn.elder_id == elder.id).order_by(ChatTurn.at.desc()).limit(1))


def new_messages(session: Session, elder: Member, since: datetime) -> list[Postcard]:
    rows = session.scalars(
        select(Postcard)
        .where(Postcard.to_member_id == elder.id, Postcard.heard_at.is_(None), Postcard.created_at > since)
        .order_by(Postcard.created_at.desc())
        .limit(MAX_MESSAGES)
    )
    return list(rows)[::-1]


def hello(session: Session, elder: Member, now: datetime, language: str) -> str:
    name = elder.form_of_address or elder.name
    contacts = closeness.contacts_of(session, elder)
    system = agent.companion_prompt(session, elder, contacts, language, prefs.assistant_name(session, elder.family_id), now) + (
        " She has just opened the app. Greet her warmly by name, right for this time of day, and ask how she is feeling today. "
        "One or two short sentences, nothing else."
    )
    try:
        said = agent.get_companion().talk(system, [{"role": "user", "content": "(opens the app)"}])
    except Exception:
        said = None
    said = agent._unmarked(said or "")
    if said and agent.addresses_wrongly(said):
        said = ""
    return agent._whole_sentences(said, 240) if said else line("greet_open", language, name=name)


def _message_line(session: Session, card: Postcard, language: str) -> str:
    sender = session.get(Member, card.from_member_id)
    name = (sender.form_of_address or sender.name) if sender else ""
    if card.audio_seconds and card.original_text == "🎤":
        return line("voice_from", language, name=name)
    return line("message_from", language, name=name, text=closeness._body(card))


def greet(session: Session, elder: Member, now: datetime, language: str) -> dict:
    last = _last_turn(session, elder)
    if last is not None and now - last.at < QUIET:
        return {"reply": None, "messages": []}
    since = max(last.at, now - LOOK_BACK) if last is not None else now - LOOK_BACK
    cards = new_messages(session, elder, since)
    greeting = hello(session, elder, now, language)
    told = [_message_line(session, c, language) for c in cards]
    for card in cards:
        if not card.audio_seconds:
            closeness.mark_heard(card, now)
    session.add(ChatTurn(family_id=elder.family_id, elder_id=elder.id, speaker=closeness.RAAG, text=greeting[: closeness.HISTORY_CHARS], at=now))
    session.flush()
    return {"reply": " ".join([greeting, *told]), "greeting": greeting, "messages": [c.id for c in cards]}
