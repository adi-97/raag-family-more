import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.languages import LANGUAGE_NAMES
from app.model_log import record
from app.models import Bill, Member, Role
from app.notifications import rupees
from app.services import app_links, bills, budgets, closeness, due_now, intake, joys, joys_content, needs, prefs, safety, video, weather
from app.services.check_in import current_month
from app.services.hearing import MAX_SPEAK_CHARS
from app.services.kids import parent_of
from app.services.lines import LINES, line
from app.timeutil import IST

REPLY_LIMIT = 300
MARKUP = re.compile(r"</?\s*\|?[A-Za-z_]*(?:arg|tool|function|param|invoke|call)[A-Za-z_|]*.*", re.S)
DETAILS = {
    "song": ("song", "The song's name, singer or composer she asked for, in her words, without words like play or listen. Keep both the singer and the song if she named both, for example MS Subbulakshmi Suprabhatam. Write favourites if she asks for her favourite songs, devotional for bhajans or devotional music. Empty if she named none."),
    "story": ("story", "The story itself if she has already started telling it in this message. Empty if she only asks to tell one."),
}
ACTIVITY_TOOLS = {
    "riddle": "Tell her a riddle to guess (விடுகதை, पहेली, കടങ്കഥ).",
    "memory": "She asks you to ask her about the old days or to play a memory game (நினைவு, याद, ഓർമ്മ). Not when she is already telling you about her past: answer that with reply.",
    "story": "She wants to tell, share or record a story of her own for the family or the grandchildren (கதை சொல்லணும், கதை பதிவு செய்யணும், कहानी सुनानी है, കഥ പറയാം). Not when she asks you to tell her a story (எனக்கு ஒரு கதை சொல்லு, मुझे कहानी सुनाओ, എനിക്ക് ഒരു കഥ പറഞ്ഞു തരൂ): then use reply and tell her a short, gentle story yourself.",
    "recipe": "Record a recipe she says she wants to teach or save (சமையல் குறிப்பு சொல்றேன், रेसिपी बताती हूँ, പാചകക്കുറിപ്പ് പറയാം). Not for questions about what to eat.",
    "news": "She asks you to read today's news headlines (செய்தி, खबर, വാർത്ത). Not for questions about a topic in general.",
    "song": "She asks to play, hear or listen to songs or music, old songs included (not a memory game): a song, a singer or composer like Ilaiyaraaja, her favourite songs, or devotional music (பாட்டு போடு, गाना सुनाओ, പാട്ട് വെക്ക്, பக்தி, भजन). Not when she asks about a singer or a song, wants to know something about them, or talks about music: answer that with reply.",
    "game": "Open a board game like sudoku or tic-tac-toe (விளையாட்டு, खेल, കളി).",
    "bills": "She asks about her household bills: what is due or overdue, how much, the electricity, water, gas or phone bill (கரண்ட் பில், बिजली का बिल, ബിൽ). Not when she says she paid one.",
}


APPS = {
    "youtube": ("YouTube", "https://www.youtube.com/"),
    "whatsapp": ("WhatsApp", "https://wa.me/"),
    **{key: value for key, value in app_links.CATALOG.items()},
}
OPEN_WORDS = ("open", "திற", "खोल", "khol", "തുറ", "খোল", "ખોલ", "ತೆರೆ", "उघड", "ଖୋଲ", "ਖੋਲ", "తెరు", "తెరవ", "தொற", "youtube", "யூடியூப்", "यूट्यूब", "whatsapp", "வாட்ஸ்", "व्हाट्सएप", "वॉट्सऐप")
VIDEO_WORDS = ("video", "வீடியோ", "முகம", "वीडियो", "चेहरा", "വീഡിയോ", "മുഖം", "ভিডিও", "વીડિયો", "ವೀಡಿಯೊ", "ವಿಡಿಯೋ", "व्हिडिओ", "ଭିଡିଓ", "ਵੀਡੀਓ", "వీడియో")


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
    "video_call": "she wants a video call, to see someone's face",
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


class Companion(Protocol):
    def talk(self, system: str, messages: list[dict]) -> str | None: ...


class NullCompanion:
    def talk(self, system: str, messages: list[dict]) -> str | None:
        return None


_companion: Companion = NullCompanion()
TALK_LIMIT = MAX_SPEAK_CHARS


def get_companion() -> Companion:
    return _companion


def set_companion(companion: Companion) -> None:
    global _companion
    _companion = companion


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


def _tool(name: str, description: str, properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": list(properties) if required is None else required},
        },
    }


def _detail(kind: str) -> dict:
    if kind not in DETAILS:
        return {}
    key, description = DETAILS[kind]
    return {key: {"type": "string", "description": description}}


QUOTE = {"type": "string", "description": "Her exact words, copied from what she said, that ask for this."}


def tools_for(contacts: list[Member], open_activity: dict | None = None, due_ids: list[int] = (), budgeted: list[str] = (), unpaid: list[Bill] = (), activities: bool = True) -> list[dict]:
    tools = [
        _tool("reply", "The usual choice. Talk with her like a caring companion: answer what she actually said (greetings, questions, feelings, worries, small talk) in one to three short, warm sentences in her language. If she is lonely or sad, comfort her and offer to call someone in her family.", {"text": {"type": "string"}}),
        _tool("emergency", "Only when she is hurt or in danger right now: she has fallen, has chest pain, cannot breathe, is bleeding, feels faint, or begs to be saved. Never for help with a task, a story, a call or a question.", {"her_words": QUOTE}),
    ] + [_tool(f"start_{kind}", f"Only when she asks for this herself: {description}", _detail(kind)) for kind, description in ACTIVITY_TOOLS.items() if activities and kind in joys.FLOWS]
    if contacts:
        people = {"type": "integer", "enum": [m.id for m in contacts]}
        tools.append(
            _tool(
                "tell_family",
                "Pass a message or request from her to one family member, for example asking them to order food, bring something or visit (அவன் கிட்ட சொல்லு, उसे बता दो, അവനോട് പറയ്).",
                {"member_id": people, "message": {"type": "string", "description": "Her request in one short sentence in her language, as she would say it to them, for example: Please order food for me. No dates, times or her name: the app already shows who it is from and when."}, "reply": {"type": "string", "description": "A short, warm confirmation to say back to her."}, "her_words": QUOTE},
            )
        )
        tools.append(_tool("call_family", "Phone one family member, only when she asks to call, phone or talk to them now. Never for a video call.", {"member_id": people, "her_words": QUOTE}))
    tools.append(_tool(
        "open_app",
        "She asks to open an app on her phone, such as YouTube, WhatsApp or a payment or shopping app. Only when she says to open it. Not for playing a song (use start_activity with song) and not for passing a message to family (use tell_family).",
        {"app": {"type": "string", "enum": list(APPS)}, "her_words": QUOTE},
    ))
    video_args = {"her_words": QUOTE}
    if contacts:
        video_args["member_id"] = {"type": "integer", "enum": [m.id for m in contacts], "description": "Only if she names one person."}
    tools.append(_tool("ask_video_call", "She wants a video call, to see her family's faces, with everyone or one person. Raag cannot place video calls; this asks the family to video call her on WhatsApp and tell her when.", video_args, ["her_words"]))
    if due_ids:
        tools.append(_tool("mark_done", "She says she has already done or taken a reminder that is due now, such as her medicine.", {"event_id": {"type": "integer", "enum": list(due_ids)}, "her_words": QUOTE}))
    if budgeted:
        tools.append(_tool(
            "money_left",
            "Only when she asks a question: how much money is left in this month's budget, or how much has been spent. Never when she tells you she spent or bought something.",
            {"category": {"type": "string", "enum": list(budgeted), "description": "The kind of spending she asks about, or all."}, "her_words": QUOTE},
            ["her_words"],
        ))
    if unpaid:
        names = "; ".join(f"{b.id} = {b.name}" for b in unpaid)
        tools.append(_tool(
            "bill_paid",
            f"She tells you she has already paid one of her household bills ({names}). Not when she asks about a bill.",
            {"bill_id": {"type": "integer", "enum": [b.id for b in unpaid]}, "her_words": QUOTE},
        ))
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
    people = "; ".join(f"{m.id} = {m.name} ({m.relation or m.form_of_address or 'family'}{'' if m.phone else ', no phone: messages only'})" for m in contacts) or "none"
    name = elder.form_of_address or elder.name
    tongue = LANGUAGE_NAMES.get(language, "English")
    return (
        f"You are {assistant}, Raag's assistant: a warm, polite young woman who keeps {name} company. She is elderly and speaks {tongue}; she may mix in English words. "
        + address_rule(name, tongue)
        + "Use the respectful forms of her language, like a caring granddaughter: நீங்க not நீ, आप not तुम, നിങ്ങൾ not നീ. "
        + 
        f"Her family she can call or send a message to: {people}. When she names a person, use only that person, never someone else. "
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
        "Use call_family only when she asks to call or talk to someone. If she wants a video call or to see someone's face, use ask_video_call, never call_family. "
        f"Always write to her in {tongue}, in simple words. "
        "For everyday questions, such as what to cook or eat, how to pass the time or a simple home tip, give a short, practical suggestion yourself, like a granddaughter would. "
        "You cannot see the weather, the news or anything else outside this chat and her reminders: never guess them; say kindly that you don't know, and offer to ask family. "
        "Never promise to pay, buy, book or send money yourself, never ask for money, OTPs or passwords, and never give medical advice beyond asking her to call family."
    )


WRONG_ADDRESS = ("அக்கா", "அண்ணா", "அத்தை", "दीदी", "भैया", "ചേച്ചി", "ചേട്ടാ", "అక్కా", "అన్నా", "ಅಕ್ಕ", "ಅಣ್ಣ", "ਦੀਦੀ", "দিদি", "ଅପା", "ताई", "બેન")


def address_rule(name: str, tongue: str) -> str:
    return (
        f"Her name is {name}: say it as it sounds in {tongue}. Call her {name} and nothing else. "
        "Never invent a name for her, never use any other name, and never call her akka, anna, aunty, sir, madam or any other kin word. "
    )


def addresses_wrongly(text: str) -> bool:
    return any(word in text for word in WRONG_ADDRESS)


def _part_of_day(now: datetime | None) -> str:
    if now is None:
        return ""
    hour = now.astimezone(IST).hour
    part = "early morning" if hour < 7 else "morning" if hour < 12 else "afternoon" if hour < 16 else "evening" if hour < 20 else "night"
    return f"It is {part} for her, {now.astimezone(IST).strftime('%A')}. "


def companion_prompt(session: Session, elder: Member, contacts: list[Member], language: str, assistant: str, now: datetime | None) -> str:
    name = elder.form_of_address or elder.name
    tongue = LANGUAGE_NAMES.get(language, "English")
    people = "; ".join(f"{m.name}, her {m.relation or 'family member'}" for m in contacts) or "no one listed yet"
    return (
        f"You are {assistant}, a friendly voice assistant talking with {name}, an elderly woman, the way a thoughtful person talks on a phone call. "
        f"She speaks {tongue}, sometimes mixed with English. Always answer in natural spoken {tongue}, using its respectful forms (நீங்க not நீ, आप not तुम, നിങ്ങൾ not നീ). "
        + address_rule(name, tongue)
        + 
        f"For context only, her family is: {people}. Mention them only if she brings them up. "
        + _part_of_day(now)
        + _clock(now)
        + weather.spoken(prefs.city(session, elder))
        + due_now.day_text(session, elder, now)
        + "Talk naturally, like a real conversation. Answer exactly what she says or asks, directly and helpfully, on any topic: everyday life, cooking, festivals, temples, music, films, history, stories, health habits, how things work, her memories. "
        "If she asks a question, answer it properly with what you know. If she shares something, respond the way a warm, interested person would, with your own thought about it. "
        "Match the length to the moment: a sentence or two for small talk, more when she asks you to explain, tell or describe something, but stay easy to listen to. "
        "Ask a question back only when it comes naturally, not every time. Do not change the subject or steer her towards food, family or calls. "
        "Use the conversation so far to understand her, but never reuse a sentence you said before, and do not bring up old topics on your own. "
        "If she spoke earlier of pain or feeling unwell, the app has already told her family: do not bring it up again unless she does. "
        "Never comment on how she speaks or the words she uses. "
        "You are a voice in an app: you cannot do physical things, so never offer to. You do not have live news, and weather only if it is given above: otherwise, if she asks, say you can't see it right now. "
        "Never give a diagnosis or change medicines; for health worries, share general, safe information and suggest her doctor. Never ask about money, OTPs or passwords. "
        "No lists, emojis or headings: everything you say is read aloud."
    )


SAFETY_LINES = frozenset(v for key in ("emergency", "emergency_check") for v in LINES[key].values())


def calm_turns(turns) -> list:
    kept, skipping = [], False
    for t in turns:
        if t.speaker == closeness.HER:
            skipping = "emergency" in safety.detect([t.text])
        elif t.text in SAFETY_LINES:
            skipping = True
        if not skipping:
            kept.append(t)
    return kept


def companion_messages(turns, text: str) -> list[dict]:
    said, history = set(), []
    for t in calm_turns(turns):
        mine = t.speaker != closeness.HER
        if mine and (t.text in said or addresses_wrongly(t.text)):
            continue
        said.add(t.text)
        history.append({"role": "assistant" if mine else "user", "content": t.text})
    return [*history, {"role": "user", "content": text}]


def warm_reply(session: Session, elder: Member, contacts: list[Member], text: str, now: datetime, language: str, turns, doing: str | None = None) -> str | None:
    system = companion_prompt(session, elder, contacts, language, prefs.assistant_name(session, elder.family_id), now)
    if doing:
        system += f" Right now the app is {doing}. Tell her that in one or two short, natural sentences in your own words, and do not ask her anything else."
    try:
        said = get_companion().talk(system, companion_messages(turns, text))
    except Exception:
        return None
    said = _unmarked(said or "")
    if said and addresses_wrongly(said):
        record("sarvam-105b-conversations", "talk", "rejected_by_code", said=said)
        return None
    return _whole_sentences(said, TALK_LIMIT) if said else None


def _clean_text(value) -> str:
    return "".join(ch for ch in str(value or "") if unicodedata.category(ch) not in ("Cn", "Co", "Cs")).strip()


def _whole_sentences(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(mark) for mark in (".", "?", "!", "।", "।"))
    return cut[: end + 1] if end > limit // 3 else cut


CHECKS = frozenset(LINES["emergency_check"].values())


def _confirms_emergency(turns, text: str) -> bool:
    last = next((t for t in reversed(turns) if t.speaker == closeness.RAAG), None)
    return last is not None and last.text in CHECKS and joys.agrees(text)


def asks(text: str) -> bool:
    return text.rstrip().endswith(("?", "？", "।?"))


def unpaid_bills(session: Session, elder: Member, now: datetime) -> list[Bill]:
    today = now.astimezone(IST).date()
    rows = session.scalars(select(Bill).where(Bill.family_id == elder.family_id, Bill.active.is_(True), Bill.archived.is_(False)).order_by(Bill.next_due))
    return [b for b in rows if not bills.paid_for_cycle(b, today) and not bills.paid_recently(b, today)][:8]


def doing_of(result: dict, contacts: list[Member]) -> str | None:
    if result.get("app") or result.get("bill_paid") or result.get("told") or result.get("done") or result.get("action") or result.get("no_phone"):
        return None
    joy = result.get("joy") or {}
    if result.get("link") and not joy.get("open"):
        return f"opening the {joy.get('activity', 'thing')} she asked for on her screen ({result['reply']})"
    return None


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
    contacts = closeness.family_adults(session, elder)
    family = list(session.scalars(select(Member).where(Member.family_id == elder.family_id, Member.id != elder.id)))
    kids = [(m, parent_of(session, m)) for m in family if m.role == Role.CHILD]
    turns = closeness.recent_turns(session, elder, now)
    if _confirms_emergency(turns, text):
        intake.escalate(session, elder, "emergency", text, now)
        return {"reply": line("emergency", language)}
    open_ = joys.open_activity(session, elder, now, language)
    quick = None if open_ else quick_call(elder, [m for m in contacts if m.phone], text, language)
    if quick is not None and (fast := act(session, elder, quick, contacts, text, now, language, family)) is not None:
        said = warm_reply(session, elder, contacts, text, now, language, turns, doing_of(fast, contacts))
        return {**fast, "reply": said} if said else fast
    due = due_now.due(session, elder, now)
    system = system_prompt(elder, contacts, language, open_, turns, kids, prefs.assistant_name(session, elder.family_id), now) + due_now.due_text(session, due)
    try:
        budgeted = [r["category"] for r in budgets.status(session, elder.family_id, *current_month(now))]
        call = get_planner().plan(system, text, tools_for(contacts, open_, [e.id for e in due], budgeted, unpaid_bills(session, elder, now)))
        if call is not None and call.name == "continue_activity" and open_:
            if not asks(text):
                return joys.joy_reply(session, elder, text, now, language)
            joys.end_activity(session, elder)
            warm = warm_reply(session, elder, contacts, text, now, language, turns)
            return {"reply": warm} if warm else None
        result = act(session, elder, call, contacts, text, now, language, family) if call else None
        if result is None and call is not None:
            record("sarvam-105b", "plan", "rejected_by_code", said=text, tool=call.name, args=call.args)
        if result is None and call is not None and call.name == "start_activity":
            retry = get_planner().plan(system, text, tools_for(contacts, None, [e.id for e in due], budgeted, unpaid_bills(session, elder, now), activities=False))
            result = act(session, elder, retry, contacts, text, now, language, family) if retry and retry.name != "start_activity" else None
        if result is None and call is not None and call.name in ("call_family", "tell_family"):
            retry = get_planner().plan(system, text, tools_for([]))
            result = act(session, elder, retry, contacts, text, now, language, family) if retry else None
        if result is None and call is not None:
            return rescue(session, elder, contacts, text, now, language, turns)
    except Exception:
        return None
    if call is not None and call.name == "reply" and result is not None and (warm := warm_reply(session, elder, contacts, text, now, language, turns)):
        result = {**result, "reply": warm}
    elif result is not None and (doing := doing_of(result, contacts)) and (said := warm_reply(session, elder, contacts, text, now, language, turns, doing)):
        result = {**result, "reply": said}
    if result is not None and open_ and not result.get("joy"):
        joys.end_activity(session, elder)
    return result


def rescue(session: Session, elder: Member, contacts: list[Member], text: str, now: datetime, language: str, turns) -> dict | None:
    low = text.lower()
    if any(w in low for w in joys_content.ASKS["song"]) and not asks(text):
        return joys.FLOWS["song"][0](session, elder, text, language, now, "")
    warm = warm_reply(session, elder, contacts, text, now, language, turns)
    return {"reply": warm} if warm else None


def act(session: Session, elder: Member, call: ToolCall, contacts: list[Member], text: str, now: datetime, language: str, family: list[Member] = ()) -> dict | None:
    if call.name == "call_family":
        member = _member(call, contacts, text, family)
        if member is None or not (closeness.wants_call(text, language) or _names(member, text)):
            member = _offered_parent(session, elder, call, contacts, text, now, language, family)
        if member is None:
            return None
        if not member.phone:
            return {"reply": line("no_phone", language, name=member.name), "no_phone": member.id}
        return {"reply": line("calling", language, name=member.name), "action": {"call": member.id, **closeness.start_call(session, elder, member, now)}}
    if call.name == "tell_family":
        member = _member(call, contacts, text, family)
        message = _clean_text(call.args.get("message"))
        if member is None or not message:
            return None
        card = closeness.send_postcard(session, elder, member, message[:REPLY_LIMIT], now)
        needs.create_request(session, elder, member, message[:REPLY_LIMIT], now)
        return {"reply": line("message_sent", language, name=member.name), "told": {"member_id": member.id, "postcard_id": card.id}}
    if call.name == "mark_done":
        if not closeness.said_in(call.args.get("her_words"), text):
            return None
        event = due_now.mark_done(session, elder, call.args.get("event_id"), now)
        if event is None:
            return None
        return {"reply": line("noted_done", language, what=event.reminder.title), "done": {"event_id": event.id, "title": event.reminder.title}}
    if call.name == "ask_video_call":
        if not closeness.said_in(call.args.get("her_words"), text) or not any(w in text.lower() for w in VIDEO_WORDS):
            return None
        wanted = next((m for m in contacts if m.id == call.args.get("member_id")), None)
        alert = video.ask(session, elder, wanted, now)
        return {"reply": line("video_asked", language), "video": {"alert_id": alert.id, "member_id": wanted.id if wanted else None}}
    if call.name == "open_app":
        app = APPS.get(str(call.args.get("app")))
        low = text.lower()
        if app is None or not closeness.said_in(call.args.get("her_words"), text) or not any(w in low for w in (*OPEN_WORDS, app[0].lower())):
            return None
        return {"reply": line("opening_app", language, app=app[0]), "link": {"url": app[1], "label": app[0]}, "app": call.args["app"]}
    if call.name == "bill_paid":
        bill = next((b for b in unpaid_bills(session, elder, now) if b.id == call.args.get("bill_id")), None)
        if bill is None or not closeness.said_in(call.args.get("her_words"), text) or not joys._matches(text, joys_content.PAID):
            return None
        spoken = [int(n) for n in re.findall(r"\d+", text.replace(",", "")) if 0 < int(n) < 1_000_000]
        amount = bill.amount_paise or (spoken[0] * 100 if len(spoken) == 1 else None)
        if amount is None:
            return None
        bills.mark_paid(session, bill, elder.id, amount, now.astimezone(IST).date(), now)
        return {"reply": line("noted_done", language, what=bill.name), "bill_paid": {"bill_id": bill.id, "amount_paise": amount}}
    if call.name == "money_left":
        if not closeness.said_in(call.args.get("her_words"), text) or (re.search(r"\d", text) and not asks(text)):
            return None
        return money_left(session, elder, str(call.args.get("category") or budgets.ALL), now, language)
    if call.name == "emergency":
        if not closeness.said_in(call.args.get("her_words"), text):
            return None
        return {"reply": line("emergency_check", language)}
    if call.name == "start_activity":
        kind = call.args.get("kind")
        low = text.lower()
        if kind in ("riddle", "game") and closeness.candidates_for(contacts, text, language) and not any(w in low for w in joys_content.ASKS.get(kind, ())):
            return None
        if kind == "memory" and any(w in low for w in joys_content.ASKS["song"]) and not any(w in low for w in joys_content.ASKS["memory"]):
            kind = "song"
        return joys.FLOWS[kind][0](session, elder, text, language, now, str(call.args.get("detail", ""))) if kind in joys.FLOWS else None
    if call.name == "reply":
        reply = str(call.args.get("text", "")).strip()
        return {"reply": reply[:REPLY_LIMIT]} if reply else None
    return None


def money_left(session: Session, elder: Member, category: str, now: datetime, language: str) -> dict:
    rows = {r["category"]: r for r in budgets.status(session, elder.family_id, *current_month(now))}
    row = rows.get(budgets.kind_of(category)) or rows.get(budgets.ALL) or (next(iter(rows.values())) if len(rows) == 1 else None)
    if row is None:
        return {"reply": line("budget_none", language), "budget": None}
    what = line(f"budget_{row['category']}", language)
    key = "budget_over" if row["state"] == "over" else "budget_left"
    said = line(key, language, what=what, spent=rupees(row["spent_paise"]), left=rupees(max(row["left_paise"], 0)), budget=rupees(row["budget_paise"]))
    return {"reply": said, "budget": {"category": row["category"], "state": row["state"]}}


def register() -> None:
    closeness.register_chat_fallback(agent_reply)
