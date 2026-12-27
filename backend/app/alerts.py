from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert, RotaEntry
from app.timeutil import utcnow

CARE_AREA = "care"
ORDERS_AREA = "orders"
BILLS_AREA = "bills"


def rota_owner(session: Session, family_id: int, area: str) -> int | None:
    return session.scalar(select(RotaEntry.member_id).where(RotaEntry.family_id == family_id, RotaEntry.area == area))


def create_alert(
    session: Session,
    family_id: int,
    member_id: int | None,
    level: str,
    kind: str,
    text: str,
    dedupe_key: str,
    now: datetime | None = None,
) -> Alert:
    existing = session.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key))
    if existing:
        return existing
    alert = Alert(
        family_id=family_id,
        member_id=member_id,
        level=level,
        kind=kind,
        text=text,
        dedupe_key=dedupe_key,
        created_at=now or utcnow(),
        assigned_to_id=rota_owner(session, family_id, CARE_AREA),
    )
    session.add(alert)
    session.flush()
    return alert


def is_handled(session: Session, dedupe_key: str) -> bool:
    alert = session.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key))
    return bool(alert and alert.handled_at)
