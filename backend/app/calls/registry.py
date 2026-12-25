from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Protocol

from sqlalchemy.orm import Session

from app.models import Call, Reminder, ReminderEvent


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict
    event_id: int | None = None


@dataclass
class CallResult:
    outcome: str
    replies: dict[int, str] = field(default_factory=dict)
    tools: list[ToolCall] = field(default_factory=list)
    transcript: str | None = None

    def tools_for(self, event_id: int | None) -> list[ToolCall]:
        return [t for t in self.tools if t.event_id == event_id]

    def texts(self) -> list[str]:
        found = [t for t in self.replies.values() if t]
        if self.transcript:
            found.append(self.transcript)
        for tool in self.tools:
            found.extend(str(v) for v in tool.args.values() if isinstance(v, str))
        return found


class CallPurpose(Protocol):
    name: str
    max_attempts: int

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None: ...

    def build_script(self, session: Session, call: Call) -> dict: ...

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None: ...

    def may_retry(self, session: Session, call: Call, at: datetime) -> bool: ...

    def on_retry(self, session: Session, old: Call, new: Call) -> None: ...

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None: ...


class ItemHandler(Protocol):
    def prompt(self, session: Session, reminder: Reminder, event: ReminderEvent) -> dict: ...

    def on_answer(
        self, session: Session, call: Call, event: ReminderEvent, result: CallResult, now: datetime
    ) -> None: ...


AnswerHook = Callable[[Session, Call, CallResult, datetime], None]
ScriptHook = Callable[[Session, Call, dict], None]
ToolHandler = Callable[[Session, Call, "ReminderEvent | None", dict, datetime], None]

PURPOSES: dict[str, CallPurpose] = {}
ITEM_HANDLERS: dict[str, ItemHandler] = {}
ANSWER_HOOKS: list[AnswerHook] = []
SCRIPT_HOOKS: list[ScriptHook] = []
TOOL_HANDLERS: dict[str, ToolHandler] = {}


def register_script_hook(hook: ScriptHook) -> ScriptHook:
    if hook not in SCRIPT_HOOKS:
        SCRIPT_HOOKS.append(hook)
    return hook


def register_tool(name: str, handler: ToolHandler) -> ToolHandler:
    TOOL_HANDLERS[name] = handler
    return handler


def run_tools(session: Session, call: Call, event: "ReminderEvent | None", result: CallResult, now: datetime) -> list[str]:
    unknown = []
    for tool in result.tools_for(event.id if event else None):
        handler = TOOL_HANDLERS.get(tool.name)
        if handler is None:
            unknown.append(tool.name)
            continue
        handler(session, call, event, tool.args, now)
    return unknown


def register_purpose(purpose: CallPurpose) -> CallPurpose:
    PURPOSES[purpose.name] = purpose
    return purpose


def register_item(kind: str, handler: ItemHandler) -> ItemHandler:
    ITEM_HANDLERS[kind] = handler
    return handler


def register_answer_hook(hook: AnswerHook) -> AnswerHook:
    if hook not in ANSWER_HOOKS:
        ANSWER_HOOKS.append(hook)
    return hook


def purpose_for(call: Call) -> CallPurpose:
    try:
        return PURPOSES[call.purpose]
    except KeyError as exc:
        raise LookupError(f"no handler for call purpose {call.purpose!r}") from exc
