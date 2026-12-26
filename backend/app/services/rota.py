from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ADULT_ROLES, Member, RotaEntry
from app.alerts import BILLS_AREA, CARE_AREA, ORDERS_AREA
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder

AREAS = (CARE_AREA, ORDERS_AREA, BILLS_AREA)


class RotaError(ValueError):
    pass


def assign(session: Session, family_id: int, area: str, member_id: int | None) -> None:
    if area not in AREAS:
        raise RotaError("unknown area")
    entry = session.scalar(select(RotaEntry).where(RotaEntry.family_id == family_id, RotaEntry.area == area))
    if member_id is None:
        if entry is not None:
            session.delete(entry)
        session.flush()
        return
    member = session.get(Member, member_id)
    if member is None or member.family_id != family_id or member.role not in ADULT_ROLES:
        raise RotaError("only an adult in the family can take a rota area")
    if entry is None:
        session.add(RotaEntry(family_id=family_id, area=area, member_id=member_id))
    else:
        entry.member_id = member_id
    session.flush()


def listed(session: Session, family_id: int, now: datetime | None = None) -> dict:
    owners = {e.area: e.member_id for e in session.scalars(select(RotaEntry).where(RotaEntry.family_id == family_id))}
    return {area: owners.get(area) for area in AREAS}


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    priya, rahul = demo.members.get("priya"), demo.members.get("rahul")
    for area, member in ((CARE_AREA, priya), (ORDERS_AREA, priya), (BILLS_AREA, rahul)):
        if member is not None:
            assign(session, demo.family.id, area, member.id)


def register() -> None:
    register_section("rota", listed)
    register_seeder(seed_demo)
