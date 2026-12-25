from datetime import datetime

from sqlalchemy.orm import Session

from app.languages import LANGUAGE_NAMES
from app.model_log import record
from app.models import Member
from app.services import closeness, intake
from app.services.agent import ToolCall, _tool, get_planner

REPLY_LIMIT = 400
NOTHING_SAVED = "I didn't find an update to save there. I can save updates, answer questions about Raag, or open a screen. Try: 'Bought Amma's tablets for ₹240'."
SCREENS = {
    "activity": "Family activity: one live timeline of Amma's updates, needs, expenses, alerts and messages. Type or speak an update at the top.",
    "home": "Home: the family hub with every section as a tile.",
    "today": "Today: whether everyone is okay, open alerts, approvals waiting and the family calendar.",
    "calls": "Calls to parents: Raag's reminder calls, call history, consent, 'Speak as Amma' and the Call & Log button.",
    "reminders": "Reminders: add or change medicine, bill, kids and family reminders. Press 'Add reminder', pick who it is for, the time and how often.",
    "medical": "Medical records: Amma's health profile, medicines (add with 'Add medicine'), BP and sugar charts, visits and doctor booking links.",
    "bills": "House bills: electricity, water, gas, internet and insurance due dates with pay links. Mark a bill paid with 'Paid'.",
    "expenses": "Expenses: money spent for Amma this month, including cash she mentions on calls.",
    "orders": "Needs & orders: things Amma needs, who is getting them, and shop orders that wait for family approval.",
    "family": "Family: members, their languages and phone numbers, postcards and Amma's stories.",
    "kids": "Kids: the grandchildren's corner with Paati postcards, tasks and stars, riddles and a word a day.",
    "applinks": "Apps: the payment, pharmacy and doctor apps Raag opens for you.",
    "users": "Users & access: sign in, invite family members and choose who can see what.",
}


def tools() -> list[dict]:
    quote = {"type": "string", "description": "Their exact words, copied from what they wrote, that give this update."}
    return [
        _tool("answer", "Answer a question about how to use Raag or what a screen does, in one to three short sentences.", {"text": {"type": "string"}}),
        _tool("open_screen", "Open the screen they ask for or need.", {"screen": {"type": "string", "enum": list(SCREENS)}, "reply": {"type": "string", "description": "A short line saying what you opened."}}),
        _tool("record_update", "They are telling you something that happened for Amma's care: money spent, something bought, a reading, a medicine, a need, a visit.", {"her_words": quote}),
    ]


def system_prompt(member: Member, screen: str | None, language: str) -> str:
    guide = " ".join(SCREENS.values())
    here = f"They are on the {screen} screen. " if screen in SCREENS else ""
    tongue = LANGUAGE_NAMES.get(language, "English")
    return (
        f"You are Sneham, Raag's assistant inside the family app, talking with {member.name}, who looks after their elderly parent. "
        f"{here}The app's screens: {guide} "
        "Use exactly one tool. If they report something that happened, use record_update. If they ask how to do something, use answer and name the screen and button. "
        "If they want to see something, use open_screen. Never invent features that are not listed, never give medical or money advice, "
        f"and reply in {tongue}, briefly."
    )


def assist(session: Session, member: Member, elder: Member | None, text: str, screen: str | None, now: datetime, language: str) -> dict:
    text = text.strip()
    call = _plan(member, text, screen, language)
    if call is not None and call.name == "open_screen" and call.args.get("screen") in SCREENS:
        return {"reply": _short(call.args.get("reply")) or SCREENS[call.args["screen"]].split(":")[0], "open": call.args["screen"]}
    if call is not None and call.name == "answer" and _short(call.args.get("text")):
        return {"reply": _short(call.args["text"])}
    if call is not None and call.name == "record_update" and not closeness.said_in(call.args.get("her_words"), text):
        record("sarvam-105b", "assist", "rejected_by_code", said=text, tool=call.name, args=call.args)
    if elder is None:
        return {"reply": "Add your parent to the family first, then I can save updates."}
    result = intake.orchestrate(session, elder, text, now, language=language, actor=member)
    saved = any(d["verdict"] != "dropped" for d in result["decisions"])
    if not saved:
        return {"reply": NOTHING_SAVED, "decisions": result["decisions"]}
    return {"reply": result["reply"] or "Saved.", "decisions": result["decisions"], "open": "activity"}


def _plan(member: Member, text: str, screen: str | None, language: str) -> ToolCall | None:
    try:
        return get_planner().plan(system_prompt(member, screen, language), text, tools())
    except Exception:
        return None


def _short(value) -> str:
    return str(value or "").strip()[:REPLY_LIMIT]
