from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family
from app.alerts import BILLS_AREA, rota_owner
from app.models import ADULT_ROLES, Bill, BillCategory, BillFrequency, Member, Role
from app.reminders import schedule as sched
from app.reminders.engine import ReminderRuleError
from app.services import bills as svc
from app.services.check_in import MAX_PAISE
from app.timeutil import ist_date

router = APIRouter(prefix="/v1/families", tags=["bills"])
NULLABLE = {"provider", "amount_paise", "pay_app", "pay_url"}


class BillIn(BaseModel):
    home_member_id: int
    payer_id: int | None = None
    name: str = Field(min_length=1, max_length=120)
    category: BillCategory
    provider: str | None = Field(default=None, max_length=120)
    amount_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    frequency: BillFrequency
    next_due: date
    remind_days_before: int = Field(default=2, ge=0, le=15)
    pay_app: str | None = Field(default=None, max_length=24, pattern=r"^[a-z0-9_]+$")
    pay_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s<>\"]+$")


class BillPatch(BaseModel):
    home_member_id: int | None = None
    payer_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: BillCategory | None = None
    provider: str | None = Field(default=None, max_length=120)
    amount_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    frequency: BillFrequency | None = None
    next_due: date | None = None
    remind_days_before: int | None = Field(default=None, ge=0, le=15)
    pay_app: str | None = Field(default=None, max_length=24, pattern=r"^[a-z0-9_]+$")
    pay_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s<>\"]+$")
    active: bool | None = None


class PaidIn(BaseModel):
    member_id: int
    amount_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    paid_on: date | None = None


def _bill(session: Session, family_id: int, bill_id: int) -> Bill:
    bill = session.get(Bill, bill_id)
    if bill is None or bill.family_id != family_id or bill.archived:
        raise HTTPException(404, "bill not found")
    return bill


def _commit(session: Session, action) -> None:
    try:
        action()
    except (ReminderRuleError, sched.ScheduleError) as exc:
        session.rollback()
        raise HTTPException(422, str(exc)) from exc
    session.commit()


@router.get("/{family_id}/bills")
def list_bills(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    bills = session.scalars(
        select(Bill).where(Bill.family_id == family_id, Bill.archived.is_(False)).order_by(Bill.next_due, Bill.id)
    ).all()
    return svc.summary(list(bills), ist_date(now))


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
    for key, value in changes.items():
        if value is None and key not in NULLABLE:
            raise HTTPException(422, f"{key} cannot be null")
        setattr(bill, key, value)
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
