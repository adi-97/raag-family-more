from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.alerts import ORDERS_AREA, create_alert, rota_owner
from app.models import Alert, AlertLevel, Member, Need, NeedStatus

REQUEST_CATEGORY = "request"
CLOSED = (NeedStatus.HANDLED, NeedStatus.DECLINED)


def create_need(
    session: Session,
    member: Member,
    text: str,
    now: datetime,
    category: str | None = None,
    suggested_action: str | None = None,
    call_id: int | None = None,
    shared: bool = True,
    assigned_to_id: int | None = None,
) -> Need:
    need = Need(
        family_id=member.family_id,
        member_id=member.id,
        text=text.strip(),
        category=category,
        suggested_action=suggested_action,
        call_id=call_id,
        shared=shared,
        created_at=now,
        assigned_to_id=assigned_to_id or rota_owner(session, member.family_id, ORDERS_AREA),
    )
    session.add(need)
    session.flush()
    if shared:
        create_alert(
            session,
            member.family_id,
            member.id,
            AlertLevel.ACTION,
            "need",
            f"{member.form_of_address or member.name} needs: {need.text}",
            f"need:{need.id}",
            now,
        )
    return need


def set_status(session: Session, need: Need, status: str, now: datetime, by_id: int | None = None) -> None:
    need.status = status
    if status not in CLOSED:
        need.resolved_at = None
        return
    need.resolved_at = need.resolved_at or now
    if by_id is not None and need.claimed_by_id is None:
        need.claimed_by_id = by_id
    alert = session.scalar(select(Alert).where(Alert.dedupe_key == f"need:{need.id}"))
    if alert is not None and alert.handled_at is None:
        alert.handled_at = now
        alert.handled_by_id = by_id or need.claimed_by_id or need.assigned_to_id


def create_request(session: Session, elder: Member, member: Member, text: str, now: datetime) -> Need:
    text = text.strip()
    open_ = session.scalars(
        select(Need).where(Need.member_id == elder.id, Need.assigned_to_id == member.id, Need.category == REQUEST_CATEGORY, Need.status == NeedStatus.OPEN)
    )
    for need in open_:
        if need.text.strip().lower() == text.lower():
            return need
    return create_need(session, elder, text, now, REQUEST_CATEGORY, assigned_to_id=member.id)


def settle_for_reply(session: Session, elder: Member, member: Member, now: datetime) -> list[Need]:
    rows = session.scalars(
        select(Need).where(
            Need.member_id == elder.id,
            Need.status == NeedStatus.OPEN,
            Need.created_at <= now,
            or_(Need.claimed_by_id == member.id, (Need.assigned_to_id == member.id) & (Need.category == REQUEST_CATEGORY)),
        )
    ).all()
    for need in rows:
        set_status(session, need, NeedStatus.HANDLED, now, member.id)
    return list(rows)
