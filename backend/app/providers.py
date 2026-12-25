import uuid
from typing import Protocol

from app.models import Call, Member


class CallProvider(Protocol):
    name: str

    def start_call(self, call: Call, member: Member) -> str: ...

    def cancel_call(self, provider_attempt_id: str) -> None: ...


class SimulatorProvider:
    name = "simulator"

    def start_call(self, call: Call, member: Member) -> str:
        return f"sim-{uuid.uuid4().hex[:12]}"

    def cancel_call(self, provider_attempt_id: str) -> None:
        return None
