from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family, owned_or_404, refused
from app.alerts import BILLS_AREA, rota_owner
from app.models import ADULT_ROLES, Bill, BillCategory, BillFrequency, Member, Role
from app.reminders import schedule as sched
from app.reminders.engine import ReminderRuleError
from app.services import bill_insights, bills as svc
from app.services.check_in import MAX_PAISE
from app.timeutil import ist_date

router = APIRouter(prefix="/v1/families", tags=["bills"])
NULLABLE = {"provider", "amount_paise", "pay_app", "pay_url"}
EARLIEST_DUE = date(2000, 1, 1)
LATEST_DUE = date(2100, 12, 31)
BillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _due_in_range(value: date | None) -> date | None:
    if value is not None and not EARLIEST_DUE <= value <= LATEST_DUE:
        raise ValueError("the due date must be between 2000 and 2100")
    return value


class BillIn(BaseModel):
    home_member_id: int
    payer_id: int | None = None
    name: BillName
    category: BillCategory
    provider: str | None = Field(default=None, max_length=120)
    amount_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    frequency: BillFrequency
    next_due: date
    remind_days_before: int = Field(default=2, ge=0, le=15)
    pay_app: str | None = Field(default=None, max_length=24, pattern=r"^[a-z0-9_]+$")
    pay_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s<>\"]+$")

    _check_due = field_validator("next_due")(_due_in_range)


class BillPatch(BaseModel):
    home_member_id: int | None = None
    payer_id: int | None = None
    name: BillName | None = None
    category: BillCategory | None = None
    provider: str | None = Field(default=None, max_length=120)
    amount_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    frequency: BillFrequency | None = None
    next_due: date | None = None
    remind_days_before: int | None = Field(default=None, ge=0, le=15)
    pay_app: str | None = Field(default=None, max_length=24, pattern=r"^[a-z0-9_]+$")
    pay_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s<>\"]+$")
    active: bool | None = None

    _check_due = field_validator("next_due")(_due_in_range)


class PaidIn(BaseModel):
    member_id: int
    amount_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    paid_on: date | None = None


class AskIn(BaseModel):
    question: str = Field(max_length=300)
    language: str = Field(default="en", max_length=5)


def _language(value: str) -> str:
    short = (value or "").split("-")[0].lower()
    return short if short in bill_insights.LANGUAGES else "en"


def _bill(session: Session, family_id: int, bill_id: int) -> Bill:
    return owned_or_404(session, Bill, bill_id, family_id, "bill not found", usable=lambda b: not b.archived)


def _commit(session: Session, action) -> None:
    with refused(session, ReminderRuleError, sched.ScheduleError, status=422):
        action()
    session.commit()


@router.get("/{family_id}/bills")
def list_bills(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    bills = session.scalars(
        select(Bill).where(Bill.family_id == family_id, Bill.archived.is_(False)).order_by(Bill.next_due, Bill.id)
    ).all()
    return svc.summary(list(bills), ist_date(now))


@router.get("/{family_id}/bills/insights")
def bill_insights_list(
    family_id: int, language: str = "en", session: Session = Depends(get_session), now: datetime = Depends(get_now)
):
    family_or_404(session, family_id)
    lang = _language(language)
    items = bill_insights.insights(session, family_id, ist_date(now))
    return {"items": [{**i, "spoken": bill_insights.spoken(i, lang)} for i in items]}


@router.post("/{family_id}/bills/ask")
def ask_about_bills(family_id: int, body: AskIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    return {"answer": bill_insights.answer_for(session, family_id, body.question, ist_date(now), _language(body.language))}


def _caregiver_id(session: Session, family_id: int) -> int | None:
    return session.scalar(select(Member.id).where(Member.family_id == family_id, Member.role == Role.ME).order_by(Member.id).limit(1))


@router.post("/{family_id}/bills", status_code=201)
def create_bill(family_id: int, body: BillIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    member_in_family(session, family_id, body.home_member_id)
    payer_id = body.payer_id or rota_owner(session, family_id, BILLS_AREA) or _caregiver_id(session, family_id)
    if payer_id is None:
        raise HTTPException(422, "the payer must be an adult")
    member_in_family(session, family_id, payer_id)
    bill = Bill(family_id=family_id, **(body.model_dump() | {"payer_id": payer_id}))
    _commit(session, lambda: svc.create_bill(session, bill, now))
    return svc.bill_out(bill, ist_date(now))


@router.patch("/{family_id}/bills/{bill_id}")
def patch_bill(
    family_id: int, bill_id: int, body: BillPatch, session: Session = Depends(get_session), now: datetime = Depends(get_now)
):
    family_or_404(session, family_id)
    bill = _bill(session, family_id, bill_id)
    changes = body.model_dump(exclude_unset=True)
    for key in ("home_member_id", "payer_id"):
        if changes.get(key) is not None:
            member_in_family(session, family_id, changes[key])
    previous_due = bill.next_due
    for key, value in changes.items():
        if value is None and key not in NULLABLE:
            raise HTTPException(422, f"{key} cannot be null")
        setattr(bill, key, value)
    if bill.next_due != previous_due:
        bill.due_day = bill.next_due.day
        svc.forget_payment(bill)
    _commit(session, lambda: svc.sync_reminder(session, bill, now))
    return svc.bill_out(bill, ist_date(now))


@router.delete("/{family_id}/bills/{bill_id}", status_code=204)
def delete_bill(family_id: int, bill_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    svc.archive_bill(session, _bill(session, family_id, bill_id), now)
    session.commit()
    return Response(status_code=204)


@router.post("/{family_id}/bills/{bill_id}/paid")
def pay_bill(
    family_id: int, bill_id: int, body: PaidIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)
):
    family_or_404(session, family_id)
    bill = _bill(session, family_id, bill_id)
    member = member_in_family(session, family_id, body.member_id)
    if svc.paid_for_cycle(bill, ist_date(now)):
        raise HTTPException(409, "this bill is already marked as paid for this period; undo that payment first if it was a mistake")
    if member.role not in ADULT_ROLES:
        raise HTTPException(422, "the payer must be an adult")
    amount = body.amount_paise if body.amount_paise is not None else bill.amount_paise
    if amount is None:
        raise HTTPException(422, "amount_paise is required for a bill with no usual amount")
    expense = []
    _commit(
        session,
        lambda: expense.append(svc.mark_paid(session, bill, member.id, amount, body.paid_on or ist_date(now), now)),
    )
    return {**svc.bill_out(bill, ist_date(now)), "expense_id": expense[0].id}


@router.post("/{family_id}/bills/{bill_id}/undo-paid")
def undo_paid(family_id: int, bill_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    bill = _bill(session, family_id, bill_id)
    if bill.paid_expense_id is None or bill.prev_due is None:
        raise HTTPException(409, "there is no payment to undo for this bill")
    _commit(session, lambda: svc.undo_paid(session, bill, now))
    return svc.bill_out(bill, ist_date(now))
