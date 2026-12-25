from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert


def create_alert(
    session: Session,
    family_id: int,
    member_id: int | None,
    level: str,
    kind: str,
    text: str,
    dedupe_key: str,
) -> Alert:
    existing = session.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key))
    if existing:
        return existing
    alert = Alert(family_id=family_id, member_id=member_id, level=level, kind=kind, text=text, dedupe_key=dedupe_key)
    session.add(alert)
    session.flush()
    return alert


def is_handled(session: Session, dedupe_key: str) -> bool:
    alert = session.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key))
    return bool(alert and alert.handled_at)
