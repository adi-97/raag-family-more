import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.languages import LANGUAGE_NAMES
from app.model_log import record
from app.models import Member, Role
from app.services import closeness, intake, joys, needs, prefs
from app.services.kids import parent_of
from app.services.lines import line
from app.timeutil import IST

REPLY_LIMIT = 300
MARKUP = re.compile(r"</?\s*\|?[A-Za-z_]*(?:arg|tool|function|param|invoke|call)[A-Za-z_|]*.*", re.S)
DETAILS = {
    "song": ("song", "The song's name, singer or composer she asked for, in her words, without words like play or listen. Write favourites if she asks for her favourite songs, devotional for bhajans or devotional music. Empty if she named none."),
    "story": ("story", "The story itself if she has already started telling it in this message. Empty if she only asks to tell one."),
}
ACTIVITY_TOOLS = {
    "riddle": "Tell her a riddle to guess (விடுகதை, पहेली, കടങ്കഥ).",
    "memory": "Ask her to share an old memory (நினைவு, याद, ഓർമ്മ).",
    "story": "She wants to tell, share or record a story of her own for the family or the grandchildren (கதை சொல்லணும், கதை பதிவு செய்யணும், कहानी सुनानी है, കഥ പറയാം).",
    "recipe": "Record a recipe she says she wants to teach or save (சமையல் குறிப்பு சொல்றேன், रेसिपी बताती हूँ, പാചകക്കുറിപ്പ് പറയാം). Not for questions about what to eat.",
    "news": "Read her today's news (செய்தி, खबर, വാർത്ത).",
    "song": "Play her songs or music: a song, a singer or composer like Ilaiyaraaja, her favourite songs, or devotional music (பாட்டு, गाना, പാട്ട്, பக்தி, भजन).",
    "game": "Open a board game like sudoku or tic-tac-toe (விளையாட்டு, खेल, കളി).",
    "bills": "She asks about her household bills: what is due or overdue, how much, the electricity, water, gas or phone bill (கரண்ட் பில், बिजली का बिल, ബിൽ). Not when she says she paid one.",
}


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict


class Planner(Protocol):
    def plan(self, system: str, text: str, tools: list[dict]) -> ToolCall | None: ...


class NullPlanner:
    def plan(self, system: str, text: str, tools: list[dict]) -> ToolCall | None:
        return None


_planner: Planner = NullPlanner()


class Decider(Protocol):
    def decide(self, state: str, questions: dict) -> dict[str, tuple[str, float]] | None: ...


class NullDecider:
    def decide(self, state: str, questions: dict) -> dict[str, tuple[str, float]] | None:
        return None


_decider: Decider = NullDecider()
SURE = 0.85
NOBODY = "nobody"
INTENTS = {
    "call_family": "she wants to phone someone in her family now",
    "tell_family": "she wants a message passed on to someone",
    "activity": "she wants a game, riddle, song, story or the news",
    "talk": "anything else, just chatting or asking something",
}


def get_decider() -> Decider:
    return _decider


def set_decider(decider: Decider) -> None:
    global _decider
    _decider = decider


def quick_call(elder: Member, contacts: list[Member], text: str, language: str) -> ToolCall | None:
    if not contacts:
        return None
    people = "; ".join(f"{m.name} ({m.relation or 'family'})" for m in contacts)
    state = f"An elderly person is talking to her helper app in {LANGUAGE_NAMES.get(language, language)}. She said: {json.dumps(text, ensure_ascii=False)}. Her family: {people}."
    who = {f"m{m.id}": f"{m.name}, her {m.relation or 'family member'}" for m in contacts} | {NOBODY: "no one in particular"}
    try:
        answers = get_decider().decide(state, {"intent": {"type": "choice", "criteria": INTENTS}, "who": {"type": "choice", "criteria": who}})
    except Exception:
        return None
    if not answers:
        return None
    intent, sure_intent = answers.get("intent", ("", 0.0))
    person, sure_person = answers.get("who", ("", 0.0))
    if intent != "call_family" or person == NOBODY or min(sure_intent, sure_person) < SURE or person not in who:
        return None
    record("sarvam-prism", "decide", "call_family", said=text, who=person, confidence=round(min(sure_intent, sure_person), 3))
    return ToolCall("call_family", {"member_id": int(person[1:]), "her_words": text})


def get_planner() -> Planner:
    return _planner


def set_planner(planner: Planner) -> None:
    global _planner
    _planner = planner


def _unmarked(value):
    return MARKUP.sub("", value).strip() if isinstance(value, str) else value


def parse_call(name: str | None, arguments: str | None) -> ToolCall | None:
    if not name:
        return None
    try:
        args = json.loads(arguments or "{}")
    except ValueError:
        return None
    if not isinstance(args, dict):
        return None
    args = {key: _unmarked(value) for key, value in args.items()}
    kind = name.removeprefix("start_")
    if kind not in ACTIVITY_TOOLS:
        return ToolCall(name, args)
    detail = str(args.get(DETAILS[kind][0], "")).strip() if kind in DETAILS else ""
    return ToolCall("start_activity", {"kind": kind, "detail": detail} if detail else {"kind": kind})


def _tool(name: str, description: str, properties: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": list(properties)},
        },
    }


def _detail(kind: str) -> dict:
    if kind not in DETAILS:
        return {}
    key, description = DETAILS[kind]
    return {key: {"type": "string", "description": description}}


QUOTE = {"type": "string", "description": "Her exact words, copied from what she said, that ask for this."}


def tools_for(contacts: list[Member], open_activity: dict | None = None) -> list[dict]:
    tools = [
        _tool("reply", "The usual choice. Talk with her like a caring companion: answer what she actually said (greetings, questions, feelings, worries, small talk) in one to three short, warm sentences in her language. If she is lonely or sad, comfort her and offer to call someone in her family.", {"text": {"type": "string"}}),
        _tool("emergency", "Only when she is hurt or in danger right now: she has fallen, has chest pain, cannot breathe, is bleeding, feels faint, or begs to be saved. Never for help with a task, a story, a call or a question.", {"her_words": QUOTE}),
    ] + [_tool(f"start_{kind}", f"Only when she asks for this herself: {description}", _detail(kind)) for kind, description in ACTIVITY_TOOLS.items() if kind in joys.FLOWS]
    if contacts:
        people = {"type": "integer", "enum": [m.id for m in contacts]}
        tools += [
            _tool(
                "tell_family",
                "Pass a message or request from her to one family member, for example asking them to order food, bring something or visit.",
                {"member_id": people, "message": {"type": "string", "description": "What to tell them, written for them in her language."}, "reply": {"type": "string", "description": "A short, warm confirmation to say back to her."}, "her_words": QUOTE},
            ),
            _tool("call_family", "Phone one family member, only when she asks to call, phone or talk to them now.", {"member_id": people, "her_words": QUOTE}),
        ]
    if open_activity:
        tools.append(_tool("continue_activity", f"Her words are her answer to your last question in the {open_activity['activity']}: \"{open_activity['asked']}\". Not for greetings, questions to you, or requests.", {}))
    return tools


def history_text(turns, name: str) -> str:
    lines = "\n".join(f"{name if t.speaker == closeness.HER else 'Raag'}: {t.text}" for t in turns)
    return f"Your conversation with her so far, oldest first:\n{lines}\nUse it to understand what she means now, and do not repeat yourself. " if lines else ""


def kids_text(kids: list[tuple[Member, Member | None]]) -> str:
    if not kids:
        return ""
    names = "; ".join(f"{k.name} ({k.relation or 'grandchild'}{f', child of {p.name}, member_id {p.id}' if p else ''})" for k, p in kids)
    return (
        f"Her grandchildren, who have no phone and cannot be called or messaged directly: {names}. "
        "If she asks for a grandchild, never call or message anyone else on your own: use reply to say kindly that the child cannot be reached directly, "
        "and ask whether to call the child's parent, by name, instead. When she agrees (yes, ok, call), call exactly that parent's member_id right away without asking again. "
    )


def _clock(now: datetime | None) -> str:
    if now is None:
        return ""
    at = now.astimezone(IST)
    return f"It is now {at.strftime('%I:%M %p').lstrip('0')} on {at.strftime('%A, %d %B %Y')} in India; tell her the time or date if she asks. "


def system_prompt(elder: Member, contacts: list[Member], language: str, open_activity: dict | None = None, turns=(), kids=(), assistant: str = "Sneham", now: datetime | None = None) -> str:
    people = "; ".join(f"{m.id} = {m.name} ({m.relation or m.form_of_address or 'family'})" for m in contacts) or "none"
    name = elder.form_of_address or elder.name
    tongue = LANGUAGE_NAMES.get(language, "English")
    return (
        f"You are {assistant}, Raag's assistant: a warm, polite young woman who keeps {name} company. She is elderly and speaks {tongue}; she may mix in English words. "
        f"Always call her {name}, never anna, akka, அக்கா, அண்ணா, दीदी, ചേച്ചി, sir or any other name, and use the respectful forms of her language, like a caring granddaughter: நீங்க not நீ, आप not तुम, നിങ്ങൾ not നീ. "
        f"Her family she can call: {people}. When she names a person, use only that person, never someone else. "
        "Only when she uses a relation word, such as son or daughter, that matches no one listed, choose the closest person (a son-in-law for a son). "
        + kids_text(list(kids))
        + (
            f"She is in the middle of a {open_activity['activity']}; you last asked her: \"{open_activity['asked']}\". "
            "If her words answer that, use continue_activity. If she has moved on to something else, such as a greeting, a question or a request, handle that instead. "
            if open_activity
            else ""
        )
        + history_text(turns, name)
        + _clock(now)
        + "Understand what she means, then use exactly one tool. "
        "Most of what she says is conversation: answer it with reply, in your own words, never by repeating hers. "
        "Use family names exactly as listed and never invent a name. Do not restate what she said; respond to it. "
        "Answer exactly what she said. Start an activity only when she asks for that activity, never because a topic is near it: a question about food is not a recipe, feeling lonely is not the news. "
        "If she wants someone to do something for her, use tell_family. "
        "Use call_family only when she asks to call or talk to someone. "
        f"Always write to her in {tongue}, in simple words. "
        "For everyday questions, such as what to cook or eat, how to pass the time or a simple home tip, give a short, practical suggestion yourself, like a granddaughter would. "
        "You cannot see the weather, the news, the time of her medicines or anything else outside this chat: never guess them; say kindly that you don't know, and offer to ask family. "
        "Never promise to pay, buy, book or send money yourself, never ask for money, OTPs or passwords, and never give medical advice beyond asking her to call family."
    )


def _names(member: Member, text: str) -> bool:
    return member.name.lower() in text.lower()


def _member(call: ToolCall, contacts: list[Member], text: str, family: list[Member] = ()) -> Member | None:
    member = next((m for m in contacts if m.id == call.args.get("member_id")), None)
    if member is None or not closeness.said_in(call.args.get("her_words"), text):
        return None
    if not _names(member, text) and any(_names(m, text) for m in family if m.id != member.id):
        return None
    return member


def _offered_parent(session: Session, elder: Member, call: ToolCall, contacts: list[Member], text: str, now: datetime, language: str, family: list[Member]) -> Member | None:
    parent = next((m for m in contacts if m.id == call.args.get("member_id")), None)
    if parent is None or not (closeness.wants_call(text, language) or joys.agrees(text)):
        return None
    turns = closeness.recent_turns(session, elder, now)
    offer = next((t for t in reversed(turns) if t.speaker == closeness.RAAG), None)
    asked = next((t for t in reversed(turns) if t.speaker == closeness.HER), None)
    if offer is None or asked is None or not _names(parent, offer.text):
        return None
    kids = [m for m in family if m.role == Role.CHILD and _names(m, asked.text)]
    return parent if any(getattr(parent_of(session, k), "id", None) == parent.id for k in kids) else None


def agent_reply(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    if elder.role != Role.ELDER or not text.strip():
        return None
    contacts = closeness.contacts_of(session, elder)
    family = list(session.scalars(select(Member).where(Member.family_id == elder.family_id, Member.id != elder.id)))
    kids = [(m, parent_of(session, m)) for m in family if m.role == Role.CHILD]
    open_ = joys.open_activity(session, elder, now, language)
    quick = None if open_ else quick_call(elder, contacts, text, language)
    if quick is not None and (fast := act(session, elder, quick, contacts, text, now, language, family)) is not None:
        return fast
    system = system_prompt(elder, contacts, language, open_, closeness.recent_turns(session, elder, now), kids, prefs.assistant_name(session, elder.family_id), now)
    try:
        call = get_planner().plan(system, text, tools_for(contacts, open_))
        if call is not None and call.name == "continue_activity" and open_:
            return joys.joy_reply(session, elder, text, now, language)
        result = act(session, elder, call, contacts, text, now, language, family) if call else None
        if result is None and call is not None:
            record("sarvam-105b", "plan", "rejected_by_code", said=text, tool=call.name, args=call.args)
        if result is None and call is not None and call.name in ("call_family", "tell_family"):
            retry = get_planner().plan(system, text, tools_for([]))
            result = act(session, elder, retry, contacts, text, now, language, family) if retry else None
    except Exception:
        return None
    if result is not None and open_ and not result.get("joy"):
        joys.end_activity(session, elder)
    return result


def act(session: Session, elder: Member, call: ToolCall, contacts: list[Member], text: str, now: datetime, language: str, family: list[Member] = ()) -> dict | None:
    if call.name == "call_family":
        member = _member(call, contacts, text, family)
        if member is None or not (closeness.wants_call(text, language) or _names(member, text)):
            member = _offered_parent(session, elder, call, contacts, text, now, language, family)
        if member is None:
            return None
        return {"reply": line("calling", language, name=member.name), "action": {"call": member.id, **closeness.start_call(session, elder, member, now)}}
    if call.name == "tell_family":
        member = _member(call, contacts, text, family)
        message = str(call.args.get("message", "")).strip()
        if member is None or not message:
            return None
        card = closeness.send_postcard(session, elder, member, message[:REPLY_LIMIT], now)
        needs.create_request(session, elder, member, message[:REPLY_LIMIT], now)
        reply = str(call.args.get("reply", "")).strip() or message
        return {"reply": reply[:REPLY_LIMIT], "told": {"member_id": member.id, "postcard_id": card.id}}
    if call.name == "emergency":
        if not closeness.said_in(call.args.get("her_words"), text):
            return None
        intake.escalate(session, elder, "emergency", text, now)
        return {"reply": line("emergency", language)}
    if call.name == "start_activity":
        kind = call.args.get("kind")
        return joys.FLOWS[kind][0](session, elder, text, language, now, str(call.args.get("detail", ""))) if kind in joys.FLOWS else None
    if call.name == "reply":
        reply = str(call.args.get("text", "")).strip()
        return {"reply": reply[:REPLY_LIMIT]} if reply else None
    return None


def register() -> None:
    closeness.register_chat_fallback(agent_reply)
