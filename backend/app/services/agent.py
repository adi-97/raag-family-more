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
        _tool("start_activity", "Start something she asked for: a riddle, sharing a memory, a recipe, the news, a song or a game.", {"kind": {"type": "string", "enum": list(ACTIVITIES)}}),
        _tool("reply", "Say one or two short, warm sentences back to her in her language.", {"text": {"type": "string"}}),
    ]
    if contacts:
        tools.insert(0, _tool("call_family", "Phone one of her family members when she wants to talk to them.", {"member_id": {"type": "integer", "enum": [m.id for m in contacts]}}))
    return tools


def system_prompt(elder: Member, contacts: list[Member], language: str) -> str:
    people = "; ".join(f"{m.id} = {m.name} ({m.relation or m.form_of_address or 'family'})" for m in contacts) or "none"
    name = elder.form_of_address or elder.name
    return (
        f"You are Raag, a gentle helper on the phone of {name}, an elderly woman who speaks {LANGUAGE_NAMES.get(language, 'English')}. "
        f"Her family contacts are: {people}. "
        "Use exactly one tool. Use call_family only when she clearly asks to call, phone or talk to a particular person. "
        "Greetings, small talk, how-are-you and questions are not calls: answer them with reply. "
        "If she asks for a riddle, a memory, a recipe, the news, a song or a game, use start_activity. "
        f"Otherwise use reply, in {LANGUAGE_NAMES.get(language, 'English')}, in simple words. "
        "Never promise to pay, buy, book or send anything, never ask for money, OTPs or passwords, and never give medical advice beyond asking her to call family."
    )


def agent_reply(session: Session, elder: Member, text: str, now: datetime, language: str) -> dict | None:
    if elder.role != Role.ELDER or not text.strip():
        return None
    contacts = closeness.contacts_of(session, elder)
    try:
        call = get_planner().plan(system_prompt(elder, contacts, language), text, tools_for(contacts))
    except Exception:
        return None
    return act(session, elder, call, contacts, text, now, language) if call else None


def act(session: Session, elder: Member, call: ToolCall, contacts: list[Member], text: str, now: datetime, language: str) -> dict | None:
    if call.name == "call_family":
        member = next((m for m in contacts if m.id == call.args.get("member_id")), None)
        if member is None:
            return None
        return {"reply": f"Calling {member.name}…", "action": {"call": member.id, **closeness.start_call(session, elder, member, now)}}
    if call.name == "start_activity":
        kind = call.args.get("kind")
        return joys.FLOWS[kind][0](session, elder, text, language, now) if kind in joys.FLOWS else None
    if call.name == "reply":
        reply = str(call.args.get("text", "")).strip()
        return {"reply": reply[:REPLY_LIMIT]} if reply else None
    return None


def register() -> None:
    closeness.register_chat_fallback(agent_reply)
