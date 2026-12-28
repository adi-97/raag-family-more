from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import adult_member, family_or_404, get_now, get_session, member_in_family
from app.api.params import MONTH_PATTERN, month_or_422
from app.timeutil import ist_iso
from app.calls.service import new_call
from app.models import Call, CallStatus, ConsentStatus, Expense, Mood, Reading, Reminder, ReminderEvent, ReminderKind, Role
from app.services.check_in import MAX_PAISE, month_bounds, shared_expenses
from app.services.budgets import warn_family
from app.services.medical import reading_out
from app.services.consent import CONSENT

router = APIRouter(prefix="/v1/families", tags=["care"])

OPEN_CALL_STATES = (CallStatus.PLANNED, CallStatus.QUEUED, CallStatus.IN_PROGRESS)
HEALTH_LIMIT = 60


class ExpenseIn(BaseModel):
    member_id: int
    amount_paise: int = Field(ge=1, le=MAX_PAISE)
    category: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=300)


def _expense_out(e: Expense) -> dict:
    return {
        "id": e.id,
        "member_id": e.member_id,
        "amount_paise": e.amount_paise,
        "category": e.category,
        "note": e.note,
        "call_id": e.call_id,
        "at_ist": ist_iso(e.at),
    }


@router.get("/{family_id}/expenses")
def list_expenses(
    family_id: int,
    month: str | None = Query(default=None, pattern=MONTH_PATTERN),
    member_id: int | None = None,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    year, number = month_or_422(month, now)
    rows = shared_expenses(session, family_id, *month_bounds(year, number), member_id)
    by_category: dict[str, int] = {}
    for row in rows:
        key = row.category or "other"
        by_category[key] = by_category.get(key, 0) + row.amount_paise
    return {
        "month": f"{year:04d}-{number:02d}",
        "total_paise": sum(r.amount_paise for r in rows),
        "by_category": by_category,
        "items": [_expense_out(r) for r in rows],
    }


@router.post("/{family_id}/expenses", status_code=201)
def add_expense(family_id: int, body: ExpenseIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, body.member_id)
    category = (body.category or "").strip().lower() or None
    expense = Expense(family_id=family_id, member_id=member.id, amount_paise=body.amount_paise, category=category, note=body.note, at=now)
    session.add(expense)
    session.flush()
    warn_family(session, family_id, now)
    session.commit()
    return _expense_out(expense)


def _last_check_in(session: Session, member_id: int) -> dict | None:
    event = session.scalar(
        select(ReminderEvent)
        .join(Reminder)
        .where(Reminder.for_member_id == member_id, Reminder.kind == ReminderKind.CHECK_IN, ReminderEvent.resolved_at.is_not(None))
        .order_by(ReminderEvent.scheduled_for.desc())
        .limit(1)
    )
    if event is None:
        return None
    return {"event_id": event.id, "status": event.status, "at_ist": ist_iso(event.scheduled_for), "outcome_text": event.outcome_text}


@router.get("/{family_id}/health")
def health(family_id: int, member_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    member = adult_member(session, family_id, member_id)
    readings = session.scalars(
        select(Reading).where(Reading.member_id == member.id, Reading.shared.is_(True)).order_by(Reading.at.desc(), Reading.id.desc()).limit(HEALTH_LIMIT)
    )
    moods = []
    if member.mood_consent:
        rows = session.scalars(select(Mood).where(Mood.member_id == member.id, Mood.shared.is_(True)).order_by(Mood.at.desc()).limit(HEALTH_LIMIT))
        moods = [{"score": m.score, "words": m.words, "at_ist": ist_iso(m.at)} for m in rows]
    return {
        "member_id": member.id,
        "readings": [reading_out(r) for r in readings],
        "mood_enabled": member.mood_consent,
        "moods": moods,
        "last_check_in": _last_check_in(session, member.id),
    }


@router.post("/{family_id}/members/{member_id}/consent_call", status_code=201)
def plan_consent_call(family_id: int, member_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    member = member_in_family(session, family_id, member_id)
    if member.role != Role.ELDER:
        raise HTTPException(422, "only elders get a consent call")
    if member.consent_status == ConsentStatus.GIVEN:
        raise HTTPException(409, "consent already given")
    call = session.scalar(select(Call).where(Call.member_id == member.id, Call.purpose == CONSENT, Call.status.in_(OPEN_CALL_STATES)))
    call = call or new_call(session, member, CONSENT, now)
    session.commit()
    return {"call_id": call.id, "status": call.status, "scheduled_for_ist": ist_iso(call.scheduled_for)}
