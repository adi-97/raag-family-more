import uuid
from typing import Protocol

from sqlalchemy.orm import Session

from app.models import Call, Member, MemberStatus, Role
from app.services import prefs

APP = "app"
SIMULATOR = "simulator"
SHOP_PURPOSES = frozenset({"shop_order"})


class CallProvider(Protocol):
    name: str

    def start_call(self, call: Call, member: Member) -> str: ...

    def cancel_call(self, provider_attempt_id: str) -> None: ...


class SimulatorProvider:
    name = SIMULATOR

    def start_call(self, call: Call, member: Member) -> str:
        return f"sim-{uuid.uuid4().hex[:12]}"

    def cancel_call(self, provider_attempt_id: str) -> None:
        return None


class AppCallProvider:
    name = APP

    def start_call(self, call: Call, member: Member) -> str:
        return f"app-{uuid.uuid4().hex[:12]}"

    def cancel_call(self, provider_attempt_id: str) -> None:
        return None


def rings_in_app(session: Session, member: Member | None) -> bool:
    if member is None or member.role != Role.ELDER or member.status != MemberStatus.ACTIVE or not member.link_token:
        return False
    return bool(prefs.stored(session, member.family_id).get("elders", {}).get(str(member.id), {}).get("ring_app"))


class RoutingProvider:
    name = SIMULATOR

    def __init__(self) -> None:
        self.simulator, self.app = SimulatorProvider(), AppCallProvider()

    def pick(self, session: Session, call: Call, member: Member) -> CallProvider:
        if call.purpose not in SHOP_PURPOSES and rings_in_app(session, member):
            return self.app
        return self.simulator

    def start_call(self, call: Call, member: Member) -> str:
        return self.simulator.start_call(call, member)

    def cancel_call(self, provider_attempt_id: str) -> None:
        return None
