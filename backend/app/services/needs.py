from datetime import datetime

from sqlalchemy.orm import Session

from app.alerts import ORDERS_AREA, create_alert, rota_owner
from app.models import AlertLevel, Member, Need


def create_need(
    session: Session,
    member: Member,
    text: str,
    now: datetime,
    category: str | None = None,
    suggested_action: str | None = None,
    call_id: int | None = None,
    shared: bool = True,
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
        assigned_to_id=rota_owner(session, member.family_id, ORDERS_AREA),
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
        )
    return need
