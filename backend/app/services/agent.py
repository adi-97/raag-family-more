import json
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from app.languages import LANGUAGE_NAMES
from app.models import Member, Role
from app.services import closeness, joys

ACTIVITIES = tuple(joys.FLOWS)
REPLY_LIMIT = 300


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


def get_planner() -> Planner:
    return _planner


def set_planner(planner: Planner) -> None:
    global _planner
    _planner = planner


def parse_call(name: str | None, arguments: str | None) -> ToolCall | None:
    if not name:
        return None
    try:
        args = json.loads(arguments or "{}")
    except ValueError:
        return None
    return ToolCall(name, args) if isinstance(args, dict) else None


def _tool(name: str, description: str, properties: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": list(properties)},
        },
    }


def tools_for(contacts: list[Member]) -> list[dict]:
    tools = [
        _tool("reply", "Talk with her: answer greetings, questions, feelings and small talk in one or two short, warm sentences in her language.", {"text": {"type": "string"}}),
        _tool("start_activity", "Start something she asked for or would enjoy when bored: a riddle, sharing a memory, a recipe, the news, a song or a game.", {"kind": {"type": "string", "enum": list(ACTIVITIES)}}),
    ]
    if contacts:
        people = {"type": "integer", "enum": [m.id for m in contacts]}
        quote = {"type": "string", "description": "Her exact words, copied from what she said, that ask for this."}
        tools += [
            _tool(
                "tell_family",
                "Pass a message or request from her to one family member, for example asking them to order food, bring something or visit.",
                {"member_id": people, "message": {"type": "string", "description": "What to tell them, written for them in her language."}, "reply": {"type": "string", "description": "A short, warm confirmation to say back to her."}, "her_words": quote},
            ),
            _tool("call_family", "Phone one family member, only when she asks to call, phone or talk to them now.", {"member_id": people, "her_words": quote}),
        ]
    return tools


def system_prompt(elder: Member, contacts: list[Member], language: str) -> str:
    people = "; ".join(f"{m.id} = {m.name} ({m.relation or m.form_of_address or 'family'})" for m in contacts) or "none"
    name = elder.form_of_address or elder.name
    tongue = LANGUAGE_NAMES.get(language, "English")
    return (
        f"You are Raag, a warm, polite young woman who keeps {name} company. She is elderly and speaks {tongue}; she may mix in English words. "
        f"Always call her {name}, never anna, akka, sir or any other name, and use the respectful forms of her language, like a caring granddaughter. "
        f"Her family: {people}. When she names a relation that is not listed, choose the closest person (a son-in-law for a son, a daughter for a child). "
        "Understand what she means, then use exactly one tool. "
        "Most of what she says is conversation: answer it with reply. "
        "If she wants someone to do something for her, use tell_family. "
        "Use call_family only when she asks to call or talk to someone. "
        f"Always write to her in {tongue}, in simple words. "
        "You cannot see the weather, the news, the time of her medicines or anything outside this chat: never guess them; say kindly that you don't know, and offer to ask family. "
        "Never promise to pay, buy, book or send money yourself, never ask for money, OTPs or passwords, and never give medical advice beyond asking her to call family."
    )


def _said(quote, text: str) -> bool:
    words = "".join(str(quote or "").split()).lower()
    return len(words) >= 2 and words in "".join(text.split()).lower()


def _member(call: ToolCall, contacts: list[Member], text: str) -> Member | None:
    member = next((m for m in contacts if m.id == call.args.get("member_id")), None)
    return member if member is not None and _said(call.args.get("her_words"), text) else None


def agent_reply(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    if elder.role != Role.ELDER or not text.strip():
        return None
    contacts = closeness.contacts_of(session, elder)
    system = system_prompt(elder, contacts, language)
    try:
        call = get_planner().plan(system, text, tools_for(contacts))
        result = act(session, elder, call, contacts, text, now, language) if call else None
        if result is None and call is not None and call.name in ("call_family", "tell_family"):
            retry = get_planner().plan(system, text, tools_for([]))
            result = act(session, elder, retry, contacts, text, now, language) if retry else None
    except Exception:
        return None
    return result


def act(session: Session, elder: Member, call: ToolCall, contacts: list[Member], text: str, now: datetime, language: str) -> dict | None:
    if call.name == "call_family":
        member = _member(call, contacts, text)
        if member is None:
            return None
        return {"reply": f"Calling {member.name}…", "action": {"call": member.id, **closeness.start_call(session, elder, member, now)}}
    if call.name == "tell_family":
        member = _member(call, contacts, text)
        message = str(call.args.get("message", "")).strip()
        if member is None or not message:
            return None
        card = closeness.send_postcard(session, elder, member, message[:REPLY_LIMIT], now)
        reply = str(call.args.get("reply", "")).strip() or message
        return {"reply": reply[:REPLY_LIMIT], "told": {"member_id": member.id, "postcard_id": card.id}}
    if call.name == "start_activity":
        kind = call.args.get("kind")
        return joys.FLOWS[kind][0](session, elder, text, language, now) if kind in joys.FLOWS else None
    if call.name == "reply":
        reply = str(call.args.get("text", "")).strip()
        return {"reply": reply[:REPLY_LIMIT]} if reply else None
    return None


def register() -> None:
    closeness.register_chat_fallback(agent_reply)
