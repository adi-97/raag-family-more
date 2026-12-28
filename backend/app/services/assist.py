import unicodedata
from datetime import datetime

from sqlalchemy.orm import Session

from app.languages import LANGUAGE_NAMES
from app.model_log import record
from app.models import Member
from app.services import closeness, intake, prefs
from app.services.lines import line
from app.services.agent import ToolCall, _tool, get_planner
from app.services.kids import grandparent_word

REPLY_LIMIT = 400
SCREENS = {
    "home": "Home: what {elder} is doing now, what needs you, and the five sections.",
    "today": "Home, then Today: whether everyone is okay, open alerts, approvals waiting and the family calendar.",
    "medicines": "Health, then Medicines: every medicine for {elder} and the family, with its times, tablet count, refills and restock orders. Add one with 'Add a medicine', change one with 'Edit', stop it with 'Stop'.",
    "records": "Health, then Papers: upload a photo or PDF of a prescription or lab report; Raag reads it and its medicines can be added in one tap.",
    "medical": "Health, then Readings: {elder}'s health profile, BP and sugar readings and charts, doctor visits and notes, and doctor booking links.",
    "calls": "Calls: Raag's reminder calls, call history with a short summary of each, consent, 'Speak as {elder}' and the Call & Log button.",
    "activity": "Calls, then Family activity: one timeline of {elder}'s updates, needs, expenses, alerts and messages. Type or speak an update at the top.",
    "reminders": "Calls, then Reminders: daily calls and reminders for {elder} and the family. Press 'Add reminder', pick who, the time and how often.",
    "bills": "Money, then Bills: electricity, water, gas, internet and insurance due dates with pay links. Mark a bill paid with 'Paid'.",
    "expenses": "Money, then Expenses: money spent for {elder} this month, including what she tells {assistant} or mentions on calls, and the monthly budget with what is left; you get an alert at 80% and when it goes over.",
    "orders": "Money, then Orders: things {elder} needs, who is getting them, and shop orders that wait for family approval.",
    "family": "Family, then People: members, their languages, phone numbers and time zones.",
    "messages": "Family, then Messages: messages {elder} sent through {assistant} at the top with a Reply button, then sending her a voice postcard, sharing a milestone, short notes for her calls, and what the family sent.",
    "stories": "Family, then Stories: the stories, memories and recipes {elder} told, what she enjoyed this week, and her favourite songs and shows.",
    "kids": "Family, then Kids: the grandchildren's corner with {kids_word} postcards, tasks and stars, riddles and a word a day.",
    "pets": "Family, then Pets: feeding, walks, vet visits and plant watering.",
    "applinks": "Family, then Apps: the payment, pharmacy and doctor apps Raag opens for you.",
    "guide": "☰, then Guide: how to do each thing in Raag, with a button to go there.",
    "users": "☰, then Users & access: sign-in IDs for {elder} and the grandkids, invite family members and choose who can see what.",
    "settings": "☰, then Customize: nicknames for {elder}, what the grandkids call her, the assistant's name, the hub title, themes and phone alerts.",
}


def names_for(session: Session, member: Member, elder: Member | None) -> dict:
    return {
        "elder": prefs.elder_word(elder),
        "kids_word": grandparent_word(elder) if elder else prefs.elder_word(None),
        "assistant": prefs.assistant_name(session, member.family_id),
    }


def screen_text(screen: str, names: dict) -> str:
    return SCREENS[screen].format(**names)


def tools(names: dict) -> list[dict]:
    quote = {"type": "string", "description": "Their exact words, copied from what they wrote, that give this update."}
    return [
        _tool("answer", "Answer a question about how to use Raag or what a screen does, in one to three short sentences.", {"text": {"type": "string"}}),
        _tool("open_screen", "Open the screen they ask for or need.", {"screen": {"type": "string", "enum": list(SCREENS)}, "reply": {"type": "string", "description": "A short line saying what you opened."}}),
        _tool("record_update", f"They are telling you something that happened for {names['elder']}'s care: money spent, something bought, a reading, a medicine, a need, a visit.", {"her_words": quote}),
    ]


def system_prompt(member: Member, screen: str | None, language: str, names: dict) -> str:
    guide = " ".join(screen_text(s, names) for s in SCREENS)
    here = f"They are on the {screen} screen. " if screen in SCREENS else ""
    tongue = LANGUAGE_NAMES.get(language, "English")
    return (
        f"You are {names['assistant']}, Raag's assistant inside the family app, talking with {member.name}, who looks after {names['elder']}, their elderly parent. "
        f"{here}The app's screens: {guide} "
        "Use exactly one tool. If they report something that happened, use record_update. If they ask how to do something, use answer and name the section, the tab and the button, as in 'Health, then Medicines, then Add a medicine'. "
        "If they want to see something, use open_screen. Never invent features that are not listed, never give medical or money advice, "
        f"and reply in {tongue}, briefly."
    )


def assist(session: Session, member: Member, elder: Member | None, text: str, screen: str | None, now: datetime, language: str) -> dict:
    text = text.strip()
    names = names_for(session, member, elder)
    call = _plan(member, text, screen, language, names)
    if call is not None and call.name == "open_screen" and call.args.get("screen") in SCREENS:
        return {"reply": _short(call.args.get("reply")) or screen_text(call.args["screen"], names).split(":")[0], "open": call.args["screen"]}
    if call is not None and call.name == "answer" and _short(call.args.get("text")):
        return {"reply": _short(call.args["text"])}
    if call is not None and call.name == "record_update" and not closeness.said_in(call.args.get("her_words"), text):
        record("sarvam-105b", "assist", "rejected_by_code", said=text, tool=call.name, args=call.args)
    if elder is None:
        return {"reply": line("add_parent", language)}
    result = intake.orchestrate(session, elder, text, now, language=language, actor=member)
    if not any(d["verdict"] != "dropped" for d in result["decisions"]):
        return {"reply": line("nothing_saved", language, **names), "decisions": result["decisions"]}
    return {"reply": result["reply"] or line("saved", language), "decisions": result["decisions"], "open": "activity"}


def _plan(member: Member, text: str, screen: str | None, language: str, names: dict) -> ToolCall | None:
    try:
        return get_planner().plan(system_prompt(member, screen, language, names), text, tools(names))
    except Exception:
        return None


def _short(value) -> str:
    text = "".join(ch for ch in str(value or "") if ch == "\n" or unicodedata.category(ch) not in ("Cc", "Cn", "Co", "Cs"))
    return " ".join(text.split())[:REPLY_LIMIT]
