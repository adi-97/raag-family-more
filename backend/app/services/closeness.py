import re
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.services import needs, spoken_names
from app.timeutil import ist_iso
from app.calls.registry import register_script_hook, register_tool
from app.calls.service import address_of, caregiver
from app.languages import Language
from app.models import (
    ADULT_ROLES,
    ChatTurn,
    AlertLevel,
    Call,
    Conversation,
    Member,
    MemberStatus,
    Postcard,
    Role,
    Story,
    TranslationStatus,
)
from app.notifications import notify
from app.scheduler import register_periodic
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder
from app.services.kids import announce_bedtime_story
from app.services.lines import line
from app.services.translation import reply_language, translate
from app.timeutil import ist_date

NUDGE_AFTER = timedelta(days=7)
CONVERSATION_KINDS = ("call", "video")
STORY_KINDS = ("story", "bedtime", "memory", "recipe")
STORY_REPEAT = timedelta(minutes=10)
STORY_WORDS = {"story": "a new story", "memory": "a memory", "recipe": "a recipe"}
CHAT_HANDLERS: list = []
CHAT_FALLBACKS: list = []
CHAT_FINALS: list = []
CHAT_RULES: list = []
RECENT_POSTCARDS = 5
SNIPPET = 80
HER, RAAG = "her", "raag"
HISTORY_TURNS = 12
HISTORY_CHARS = 400
HISTORY_WINDOW = timedelta(hours=3)
SITTING_GAP = timedelta(minutes=30)
HISTORY_KEEP = timedelta(days=1)

CALL_WORDS = {
    Language.ENGLISH: ("call", "phone", "ring", "talk", "speak"),
    Language.HINDI: ("baat", "phone", "call", "bulao", "फोन", "फ़ोन", "बात", "कॉल", "बुला"),
    Language.TAMIL: ("koopidu", "kooptu", "pesanum", "pesu", "phone", "call", "போன்", "அழை", "பேச", "கூப்பிட", "கூப்டு", "கால்"),
    Language.MALAYALAM: ("vilikk", "samsaric", "phone", "call", "വിളി", "ഫോൺ", "സംസാര"),
    Language.BENGALI: ("kotha", "phone", "call", "ফোন", "কথা", "কল"),
    Language.GUJARATI: ("vaat", "phone", "call", "ફોન", "વાત", "કોલ"),
    Language.KANNADA: ("maatad", "kare", "phone", "call", "ಫೋನ್", "ಕರೆ", "ಮಾತಾಡ", "ಕಾಲ್"),
    Language.MARATHI: ("bolaych", "phone", "call", "फोन", "कॉल", "बोलाय"),
    Language.ODIA: ("katha", "phone", "call", "ଫୋନ", "କଥା", "କଲ"),
    Language.PUNJABI: ("gall", "phone", "call", "ਫੋਨ", "ਫ਼ੋਨ", "ਗੱਲ", "ਕਾਲ"),
    Language.TELUGU: ("matlad", "phone", "call", "ఫోన్", "కాల్", "మాట్లాడ"),
}
RELATION_WORDS = {
    Language.ENGLISH: ("daughter", "son"),
    Language.HINDI: ("beta", "beti"),
    Language.TAMIL: ("kanna", "ponnu", "paiyan", "magale", "magane"),
    Language.MALAYALAM: ("mol", "molu", "monu", "mon"),
    Language.BENGALI: ("chele", "meye"),
    Language.GUJARATI: ("dikro", "dikri"),
    Language.KANNADA: ("maga", "magalu"),
    Language.MARATHI: ("mulga", "mulgi"),
    Language.ODIA: ("pua", "jhia"),
    Language.PUNJABI: ("puttar", "dhee"),
    Language.TELUGU: ("abbai", "ammayi"),
}


class ClosenessError(ValueError):
    pass


def _elders(session: Session) -> list[Member]:
    return list(session.scalars(select(Member).where(Member.role == Role.ELDER, Member.status == MemberStatus.ACTIVE)))


def names_of(session: Session, family_id: int) -> dict[int, str]:
    return {m.id: m.name for m in session.scalars(select(Member).where(Member.family_id == family_id))}


def contacts_of(session: Session, elder: Member) -> list[Member]:
    return list(
        session.scalars(
            select(Member)
            .where(Member.family_id == elder.family_id, Member.role.in_(ADULT_ROLES), Member.phone.is_not(None))
            .order_by(Member.id)
        )
    )


def family_adults(session: Session, elder: Member) -> list[Member]:
    return list(session.scalars(select(Member).where(Member.family_id == elder.family_id, Member.role.in_(ADULT_ROLES)).order_by(Member.id)))


def contact_out(member: Member) -> dict:
    return {"id": member.id, "name": member.name, "relation": member.form_of_address}


def log_conversation(session: Session, elder: Member, with_member: Member, kind: str, now: datetime) -> Conversation:
    if elder.role != Role.ELDER:
        raise ClosenessError("conversations are logged for an elder")
    if with_member.family_id != elder.family_id or with_member.role not in ADULT_ROLES:
        raise ClosenessError("a conversation is with an adult in the family")
    if kind not in CONVERSATION_KINDS:
        raise ClosenessError("kind is call or video")
    conversation = Conversation(family_id=elder.family_id, elder_id=elder.id, with_member_id=with_member.id, kind=kind, at=now)
    session.add(conversation)
    session.flush()
    needs.settle_for_reply(session, elder, with_member, now)
    return conversation


def last_conversation(session: Session, elder_id: int) -> Conversation | None:
    return session.scalar(select(Conversation).where(Conversation.elder_id == elder_id).order_by(Conversation.at.desc()).limit(1))


def days_since(at: datetime, now: datetime) -> int:
    return (ist_date(now) - ist_date(at)).days


def _body(card: Postcard) -> str:
    return card.translated_text or card.original_text


def _snippet(text: str) -> str:
    return text if len(text) <= SNIPPET else text[: SNIPPET - 1] + "…"


def latest_topic(session: Session, elder: Member) -> str | None:
    story = session.scalar(
        select(Story).where(Story.elder_id == elder.id, Story.question.is_not(None)).order_by(Story.created_at.desc()).limit(1)
    )
    card = session.scalar(select(Postcard).where(Postcard.from_member_id == elder.id).order_by(Postcard.created_at.desc()).limit(1))
    candidates = [(story.created_at, f"Maybe ask: {story.question}")] if story else []
    if card:
        candidates.append((card.created_at, f"Her latest message: {_snippet(_body(card))}"))
    return max(candidates)[1] if candidates else None


def nudge_text(session: Session, elder: Member) -> str:
    topic = latest_topic(session, elder)
    return " ".join(filter(None, [f"{address_of(elder)} would love to hear from you.", topic]))


def _nudge_due(session: Session, elder: Member, now: datetime) -> bool:
    last = last_conversation(session, elder.id)
    return now - (last.at if last else elder.created_at) >= NUDGE_AFTER


def weekly_nudge(session: Session, now: datetime) -> None:
    year, week, _ = ist_date(now).isocalendar()
    for elder in _elders(session):
        if _nudge_due(session, elder, now):
            create_alert(
                session, elder.family_id, elder.id, AlertLevel.INFO, "call_nudge", nudge_text(session, elder), f"nudge:{elder.id}:{year}-W{week:02d}", now
            )


def postcard_out(card: Postcard, names: dict[int, str]) -> dict:
    return {
        "id": card.id,
        "from_member_id": card.from_member_id,
        "from": names.get(card.from_member_id),
        "to_member_id": card.to_member_id,
        "to": names.get(card.to_member_id),
        "text": _body(card),
        "kind": card.kind,
        "about_child_id": card.about_child_id,
        "about": names.get(card.about_child_id),
        "original_text": card.original_text,
        "original_language": card.original_language,
        "target_language": card.target_language,
        "translation_status": card.translation_status,
        "audio_seconds": card.audio_seconds,
        "created_at_ist": ist_iso(card.created_at),
        "delivered_at_ist": ist_iso(card.delivered_at),
        "heard_at_ist": ist_iso(card.heard_at),
    }


def _starter(session: Session, elder: Member) -> dict | None:
    story = session.scalar(select(Story).where(Story.elder_id == elder.id).order_by(Story.created_at.desc(), Story.id.desc()).limit(1))
    if story is None:
        return None
    return {"kind": story.kind, "question": story.question, "text": _snippet(story.text), "language": story.language, "translated_text": story.translated_text and _snippet(story.translated_text)}


def _elder_summary(session: Session, elder: Member, names: dict[int, str], now: datetime) -> dict:
    last = last_conversation(session, elder.id)
    cards = session.scalars(
        select(Postcard)
        .where((Postcard.to_member_id == elder.id) | (Postcard.from_member_id == elder.id))
        .order_by(Postcard.created_at.desc(), Postcard.id.desc())
        .limit(RECENT_POSTCARDS)
    )
    return {
        "elder_id": elder.id,
        "name": address_of(elder),
        "last_real_conversation_days": days_since(last.at, now) if last else None,
        "last_with": names.get(last.with_member_id) if last else None,
        "nudge_due": _nudge_due(session, elder, now),
        "phone": elder.phone,
        "starter": _starter(session, elder),
        "postcards": [postcard_out(c, names) for c in cards],
    }


def closeness_section(session: Session, family_id: int, now: datetime) -> list[dict]:
    names = names_of(session, family_id)
    return [_elder_summary(session, e, names, now) for e in _elders(session) if e.family_id == family_id]


def _check_postcard_parties(sender: Member, recipient: Member, recorded_by: Member | None) -> None:
    if recipient.family_id != sender.family_id:
        raise ClosenessError("members must be in the same family")
    if recipient.role == Role.CHILD:
        raise ClosenessError("children are never sent messages; send it to a parent")
    if recipient.id == sender.id:
        raise ClosenessError("a postcard goes to someone else")
    if sender.role == Role.CHILD and (recorded_by is None or recorded_by.family_id != sender.family_id or recorded_by.role not in ADULT_ROLES):
        raise ClosenessError("a child's message must be recorded by a parent")


def send_postcard(
    session: Session, sender: Member, recipient: Member, text: str, now: datetime, recorded_by: Member | None = None, call_id: int | None = None
) -> Postcard:
    _check_postcard_parties(sender, recipient, recorded_by)
    translation = translate(text, sender.language, recipient.language)
    card = Postcard(
        family_id=sender.family_id,
        from_member_id=sender.id,
        to_member_id=recipient.id,
        original_text=text,
        original_language=sender.language,
        target_language=recipient.language,
        translated_text=translation.text,
        translation_status=translation.status,
        call_id=call_id,
        created_at=now,
    )
    session.add(card)
    session.flush()
    if recipient.role != Role.ELDER:
        card.delivered_at = now
        notify(session, card.family_id, recipient.id, f"{address_of(sender)} sent you a message: {_body(card)}", now)
    elif sender.role in ADULT_ROLES:
        needs.settle_for_reply(session, recipient, sender, now)
    return card


def send_milestone(session: Session, sender: Member, recipient: Member, child: Member, text: str, now: datetime) -> Postcard:
    if sender.role not in ADULT_ROLES:
        raise ClosenessError("only a parent can share a milestone")
    if child.family_id != sender.family_id or child.role != Role.CHILD:
        raise ClosenessError("a milestone is about a child in the family")
    card = send_postcard(session, sender, recipient, text, now)
    card.kind = "milestone"
    card.about_child_id = child.id
    return card


def postcards_for(session: Session, member_id: int) -> list[Postcard]:
    return list(session.scalars(select(Postcard).where(Postcard.to_member_id == member_id).order_by(Postcard.created_at.desc(), Postcard.id.desc())))


def mark_heard(card: Postcard, now: datetime) -> None:
    card.heard_at = card.heard_at or now
    card.delivered_at = card.delivered_at or now


def _announcement(card: Postcard, names: dict[int, str]) -> str:
    sender = names[card.from_member_id]
    if card.kind == "milestone":
        return f"{sender} has good news about {names.get(card.about_child_id, 'the little one')}. {_body(card)}"
    return f"You have a message from {sender}. {_body(card)}"


def announce_postcards(session: Session, call: Call, script: dict) -> None:
    member = session.get(Member, call.member_id)
    if member.role != Role.ELDER:
        return
    waiting = [c for c in postcards_for(session, member.id) if c.delivered_at is None]
    if not waiting:
        return
    names = names_of(session, call.family_id)
    script["postcards"] = [
        {"id": c.id, "from": names[c.from_member_id], "text": _announcement(c, names)}
        for c in reversed(waiting)
    ]
    for card in waiting:
        card.delivered_at = call.scheduled_for


def _story_child(session: Session, elder: Member, kind: str, child_id: int | None) -> Member | None:
    if kind not in STORY_KINDS:
        raise ClosenessError("kind is story or bedtime")
    child = session.get(Member, child_id) if child_id else None
    if child is not None and (child.family_id != elder.family_id or child.role != Role.CHILD):
        raise ClosenessError("a story is for a child in the family")
    if kind == "bedtime" and child is None:
        raise ClosenessError("a bedtime story needs a child")
    return child


def save_story(
    session: Session, elder: Member, text: str, kind: str, now: datetime, child_id: int | None = None, question: str | None = None, call_id: int | None = None
) -> Story:
    child = _story_child(session, elder, kind, child_id)
    same = session.scalars(select(Story).where(Story.elder_id == elder.id, Story.text == text, Story.created_at >= now - STORY_REPEAT)).first()
    if same is not None:
        return same
    owner = caregiver(session, elder.family_id)
    translation = translate(text, elder.language, owner.language if owner else Language.ENGLISH)
    story = Story(
        family_id=elder.family_id,
        elder_id=elder.id,
        for_child_id=child.id if child else None,
        kind=kind,
        question=question,
        text=text,
        language=elder.language,
        translated_text=translation.text,
        translation_status=translation.status,
        call_id=call_id,
        created_at=now,
    )
    session.add(story)
    session.flush()
    if kind == "bedtime":
        announce_bedtime_story(session, story, elder, child, now)
    else:
        create_alert(
            session, elder.family_id, elder.id, AlertLevel.INFO, "story", f"{address_of(elder)} shared {STORY_WORDS.get(kind, 'a new story')}: {_snippet(story.translated_text or text)}", f"story:{story.id}", now
        )
    return story


def story_out(story: Story, names: dict[int, str]) -> dict:
    return {
        "id": story.id,
        "elder": names.get(story.elder_id),
        "kind": story.kind,
        "for_child": names.get(story.for_child_id),
        "question": story.question,
        "text": story.text,
        "language": story.language,
        "translated_text": story.translated_text,
        "translation_status": story.translation_status,
        "created_at_ist": ist_iso(story.created_at),
        "played_at_ist": ist_iso(story.played_at),
    }


def _text_arg(args: dict) -> str | None:
    text = args.get("text")
    return text.strip() if isinstance(text, str) and text.strip() else None


def _tool_send_postcard(session: Session, call: Call, event, args: dict, now: datetime) -> None:
    text, recipient = _text_arg(args), session.get(Member, args.get("to_member_id") or 0)
    if text is None or recipient is None:
        return
    try:
        send_postcard(session, session.get(Member, call.member_id), recipient, text, now, call_id=call.id)
    except ClosenessError:
        return


def _tool_save_story(session: Session, call: Call, event, args: dict, now: datetime) -> None:
    text = _text_arg(args)
    if text is None:
        return
    try:
        save_story(session, session.get(Member, call.member_id), text, args.get("kind", "story"), now, args.get("for_child_id"), args.get("question"), call.id)
    except ClosenessError:
        return


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[\s,.!?;:]+", text.lower()) if t]


def _wants_call(tokens: list[str], language: str) -> bool:
    stems = CALL_WORDS.get(language, ()) + CALL_WORDS[Language.ENGLISH]
    return any(t.startswith(stem) for t in tokens for stem in stems)


def wants_call(text: str, language: str) -> bool:
    return _wants_call(_tokens(text), language)


def register_chat_handler(handler) -> None:
    if handler not in CHAT_HANDLERS:
        CHAT_HANDLERS.append(handler)


def said_in(quote, text: str) -> bool:
    words = "".join(str(quote or "").split()).lower()
    return len(words) >= 2 and words in "".join(text.split()).lower()


def register_chat_rule(handler) -> None:
    if handler not in CHAT_RULES:
        CHAT_RULES.append(handler)


def register_chat_fallback(handler) -> None:
    if handler not in CHAT_FALLBACKS:
        CHAT_FALLBACKS.append(handler)


def register_chat_final(handler) -> None:
    if handler not in CHAT_FINALS:
        CHAT_FINALS.append(handler)


def _mentions_relation(tokens: list[str]) -> bool:
    return any(t in words for t in tokens for words in RELATION_WORDS.values())


def _is_named(member: Member, text: str) -> bool:
    keys = {member.name.split()[0].lower(), (member.form_of_address or "").lower()} - {""}
    return any(len(key) >= 2 and key in text for key in keys) or spoken_names.said_in_script(member.name, text)


def candidates_for(contacts: list[Member], text: str, language: str) -> list[Member]:
    tokens = _tokens(text)
    named = [m for m in contacts if _is_named(m, text.lower())]
    if named:
        return named
    return contacts if _wants_call(tokens, language) or _mentions_relation(tokens) else []


def start_call(session: Session, elder: Member, member: Member, now: datetime) -> dict:
    if member.role not in ADULT_ROLES or member.family_id != elder.family_id or not member.phone:
        raise ClosenessError("that person cannot be called from here")
    log_conversation(session, elder, member, "call", now)
    return {"tel": f"tel:{member.phone}"}


def _first(handlers, session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    return next((r for h in handlers if (r := h(session, elder, text, now, language)) is not None), None)


def recent_turns(session: Session, elder: Member, now: datetime) -> list[ChatTurn]:
    rows = session.scalars(
        select(ChatTurn)
        .where(ChatTurn.elder_id == elder.id, ChatTurn.at >= now - HISTORY_WINDOW)
        .order_by(ChatTurn.at.desc(), ChatTurn.id.desc())
        .limit(HISTORY_TURNS)
    )
    sitting, after = [], now
    for turn in rows:
        if after - turn.at > SITTING_GAP:
            break
        sitting.append(turn)
        after = turn.at
    return sitting[::-1]


def _remember(session: Session, elder: Member, her: str, reply: str | None, now: datetime) -> None:
    session.execute(delete(ChatTurn).where(ChatTurn.elder_id == elder.id, ChatTurn.at < now - HISTORY_KEEP))
    session.add(ChatTurn(family_id=elder.family_id, elder_id=elder.id, speaker=HER, text=her[:HISTORY_CHARS], at=now))
    if reply:
        session.add(ChatTurn(family_id=elder.family_id, elder_id=elder.id, speaker=RAAG, text=reply[:HISTORY_CHARS], at=now))
    session.flush()


def chat_reply(session: Session, elder: Member, text: str, now: datetime, language: str | None = None) -> dict:
    asked = language or elder.language
    lang = reply_language(text, asked)
    result = _chat_reply(session, elder, text, now, lang)
    if lang != asked:
        result.setdefault("language", lang)
    _remember(session, elder, text.strip(), result.get("reply"), now)
    return result


def _chat_reply(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict:
    for handlers in (CHAT_HANDLERS, CHAT_FALLBACKS, CHAT_RULES):
        if (handled := _first(handlers, session, elder, text, now, language)) is not None:
            return handled
    contacts = contacts_of(session, elder)
    matches = candidates_for(contacts, text, language)
    if len(matches) == 1:
        member = matches[0]
        return {"reply": line("calling", language, name=member.name), "action": {"call": member.id, **start_call(session, elder, member, now)}}
    if (handled := _first(CHAT_FINALS, session, elder, text, now, language)) is not None:
        return handled
    if not (matches or contacts):
        return {"reply": line("say_again", language)}
    return {"reply": line("who_to_call", language), "choices": [contact_out(m) for m in (matches or contacts)]}


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma, priya, arjun, kavya = (demo.members[k] for k in ("amma", "priya", "arjun", "kavya"))
    session.add(Conversation(family_id=demo.family.id, elder_id=amma.id, with_member_id=priya.id, kind="call", at=now - timedelta(days=5)))
    session.add(
        Postcard(
            family_id=demo.family.id,
            from_member_id=arjun.id,
            to_member_id=amma.id,
            original_text="Paati, I won the school quiz! Come and visit soon.",
            original_language=arjun.language,
            target_language=amma.language,
            translated_text="பாட்டி, நான் பள்ளி வினாடி வினாவில் ஜெயிச்சேன்! சீக்கிரம் வந்து பாருங்க.",
            translation_status=TranslationStatus.DONE,
            created_at=now,
        )
    )
    session.add(
        Story(
            family_id=demo.family.id,
            elder_id=amma.id,
            for_child_id=kavya.id,
            kind="bedtime",
            text="ஒரு காலத்துல ஒரு குட்டி யானை இருந்துச்சு.",
            language=amma.language,
            translated_text="Once upon a time there was a little baby elephant.",
            translation_status=TranslationStatus.DONE,
            created_at=now,
        )
    )


def register() -> None:
    register_tool("send_postcard", _tool_send_postcard)
    register_tool("save_story", _tool_save_story)
    register_script_hook(announce_postcards)
    register_periodic(weekly_nudge)
    register_section("closeness", closeness_section)
    register_seeder(seed_demo)
