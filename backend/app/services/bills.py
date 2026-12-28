import calendar
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ADULT_ROLES,
    Bill,
    BillFrequency,
    Channel,
    DoneRule,
    EventStatus,
    Expense,
    Member,
    Reminder,
    ReminderEvent,
    ReminderKind,
    Role,
)
from app.notifications import notify
from app.reminders import manage
from app.reminders.engine import ReminderRuleError, validate_reminder
from app.services.demo import DemoFamily, register_seeder

CYCLE_MONTHS = {
    BillFrequency.MONTHLY: 1,
    BillFrequency.EVERY_2_MONTHS: 2,
    BillFrequency.QUARTERLY: 3,
    BillFrequency.YEARLY: 12,
}
PAID_RECENTLY_DAYS = 7
REMINDER_TIME = "09:00"


def add_months(day: date, months: int, day_of_month: int | None = None) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(day_of_month or day.day, calendar.monthrange(year, month)[1]))


def advance(due: date, frequency: str, day_of_month: int | None = None) -> date:
    return add_months(due, CYCLE_MONTHS[BillFrequency(frequency)], day_of_month)


def paid_for_cycle(bill: Bill, today: date) -> bool:
    return bill.paid_expense_id is not None and bill.prev_due is not None and status_of(bill, today) == "upcoming"


def status_of(bill: Bill, today: date) -> str:
    if bill.next_due < today:
        return "overdue"
    if bill.next_due <= today + timedelta(days=bill.remind_days_before):
        return "due_soon"
    return "upcoming"


def paid_recently(bill: Bill, today: date) -> bool:
    return bill.last_paid_on is not None and today - timedelta(days=PAID_RECENTLY_DAYS) <= bill.last_paid_on <= today


def monthly_paise(bill: Bill) -> int:
    return round((bill.amount_paise or 0) / CYCLE_MONTHS[BillFrequency(bill.frequency)])


def bill_out(bill: Bill, today: date) -> dict:
    return {
        "id": bill.id,
        "name": bill.name,
        "category": bill.category,
        "provider": bill.provider,
        "amount_paise": bill.amount_paise,
        "frequency": bill.frequency,
        "next_due": bill.next_due,
        "days_left": (bill.next_due - today).days,
        "status": status_of(bill, today),
        "paid_recently": paid_recently(bill, today),
        "remind_days_before": bill.remind_days_before,
        "home_member_id": bill.home_member_id,
        "payer_id": bill.payer_id,
        "last_paid_on": bill.last_paid_on,
        "last_paid_paise": bill.last_paid_paise,
        "paid_for_cycle": paid_for_cycle(bill, today),
        "can_undo": bill.paid_expense_id is not None and bill.prev_due is not None,
        "reminder_id": bill.reminder_id,
        "pay_app": bill.pay_app,
        "pay_url": bill.pay_url,
        "active": bill.active,
    }


def summary(bills: list[Bill], today: date) -> dict:
    return {
        "bills": [bill_out(b, today) for b in bills],
        "month_total_paise": sum(monthly_paise(b) for b in bills),
        "due_soon_count": sum(status_of(b, today) != "upcoming" for b in bills),
    }


def reminder_fields(bill: Bill) -> dict:
    return {
        "title": f"{bill.name} due" if bill.name.lower().endswith("bill") else f"{bill.name} bill due",
        "for_member_id": bill.home_member_id,
        "reminded_member_id": bill.payer_id,
        "amount_paise": bill.amount_paise,
        "active": bill.active,
        "schedule": {
            "type": "lead",
            "due": bill.next_due.isoformat(),
            "offsets_days": sorted({bill.remind_days_before, 0}, reverse=True),
            "time": REMINDER_TIME,
        },
    }


def check_people(session: Session, bill: Bill) -> None:
    if bill.payer_id is None:
        raise ReminderRuleError("choose who pays this bill")
    payer = session.get(Member, bill.payer_id)
    home = session.get(Member, bill.home_member_id)
    if payer is None or home is None or payer.family_id != bill.family_id or home.family_id != bill.family_id:
        raise ReminderRuleError("members must belong to the family")
    if payer.role not in ADULT_ROLES:
        raise ReminderRuleError("the payer must be an adult")


def attach_reminder(session: Session, bill: Bill) -> Reminder:
    check_people(session, bill)
    reminder = Reminder(
        family_id=bill.family_id,
        kind=ReminderKind.BILL,
        channel=Channel.NOTIFICATION,
        done_rule=DoneRule.TAP,
        **reminder_fields(bill),
    )
    validate_reminder(session, reminder)
    session.add(reminder)
    session.flush()
    bill.reminder_id = reminder.id
    return reminder


def create_bill(session: Session, bill: Bill, now: datetime) -> None:
    bill.due_day = bill.next_due.day
    session.add(bill)
    session.flush()
    manage.reschedule(session, attach_reminder(session, bill), now)


def sync_reminder(session: Session, bill: Bill, now: datetime) -> None:
    check_people(session, bill)
    reminder = session.get(Reminder, bill.reminder_id) if bill.reminder_id else None
    if reminder is None:
        manage.reschedule(session, attach_reminder(session, bill), now)
        return
    manage.update(session, reminder, reminder_fields(bill), now)


def archive_bill(session: Session, bill: Bill, now: datetime) -> None:
    bill.archived = True
    bill.active = False
    reminder = session.get(Reminder, bill.reminder_id) if bill.reminder_id else None
    if reminder is not None:
        manage.archive(session, reminder, now)


def _resolve_events(session: Session, bill: Bill, now: datetime) -> None:
    events = session.scalars(
        select(ReminderEvent).where(
            ReminderEvent.reminder_id == bill.reminder_id,
            ReminderEvent.scheduled_for <= now,
            ReminderEvent.status.in_((EventStatus.PENDING, EventStatus.PLANNED, EventStatus.DELIVERED)),
        )
    )
    for event in events:
        event.status = EventStatus.DONE
        event.resolved_at = now


def payment_note(name: str) -> str:
    return name if name.lower().endswith("bill") else f"{name} bill"


def mark_paid(session: Session, bill: Bill, member_id: int, amount_paise: int, paid_on: date, now: datetime) -> Expense:
    expense = Expense(
        family_id=bill.family_id,
        member_id=member_id,
        amount_paise=amount_paise,
        category="bills",
        note=payment_note(bill.name),
        at=now,
        shared=True,
    )
    session.add(expense)
    session.flush()
    bill.prev_due = bill.next_due
    bill.prev_paid_on = bill.last_paid_on
    bill.prev_paid_paise = bill.last_paid_paise
    bill.paid_expense_id = expense.id
    bill.last_paid_on = paid_on
    bill.last_paid_paise = amount_paise
    day = bill.due_day or bill.next_due.day
    due = advance(bill.next_due, bill.frequency, day)
    while due <= paid_on:
        due = advance(due, bill.frequency, day)
    _resolve_events(session, bill, now)
    bill.next_due = due
    sync_reminder(session, bill, now)
    session.flush()
    return expense


def forget_payment(bill: Bill) -> None:
    bill.prev_due = None
    bill.prev_paid_on = None
    bill.prev_paid_paise = None
    bill.paid_expense_id = None


def undo_paid(session: Session, bill: Bill, now: datetime) -> None:
    expense = session.get(Expense, bill.paid_expense_id) if bill.paid_expense_id else None
    if expense is not None:
        session.delete(expense)
    bill.next_due = bill.prev_due
    bill.last_paid_on = bill.prev_paid_on
    bill.last_paid_paise = bill.prev_paid_paise
    forget_payment(bill)
    session.flush()
    sync_reminder(session, bill, now)


def reassign_payer(session: Session, family_id: int, member_id: int, now: datetime) -> list[Bill]:
    moved = list(session.scalars(select(Bill).where(Bill.family_id == family_id, Bill.payer_id == member_id, Bill.archived.is_(False))))
    if not moved:
        return []
    caregiver = session.scalar(
        select(Member.id).where(Member.family_id == family_id, Member.role == Role.ME, Member.id != member_id).order_by(Member.id).limit(1)
    )
    for bill in moved:
        bill.payer_id = caregiver
        if caregiver is None:
            bill.reminder_id = None
        else:
            sync_reminder(session, bill, now)
    session.flush()
    if caregiver is not None:
        names = ", ".join(b.name for b in moved)
        notify(session, family_id, caregiver, f"You now pay these bills: {names}. They were paid by someone who left the family.", now)
    return moved


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    home, priya, rahul = demo.members["amma"], demo.members["priya"], demo.members["rahul"]
    rows = [
        ("Electricity", "electricity", "Electricity board", 185_000, BillFrequency.EVERY_2_MONTHS, 3, priya),
        ("Water", "water", "Metro water", 32_000, BillFrequency.QUARTERLY, 24, priya),
        ("Cooking gas", "gas", "Gas agency", 90_500, BillFrequency.MONTHLY, 9, priya),
        ("Internet", "internet", "ACT Fibernet", 69_900, BillFrequency.MONTHLY, 1, rahul),
        ("Property tax", "property_tax", "Corporation", 420_000, BillFrequency.YEARLY, 60, priya),
    ]
    for name, category, provider, amount, frequency, days, payer in rows:
        bill = Bill(
            family_id=demo.family.id,
            home_member_id=home.id,
            payer_id=payer.id,
            name=name,
            category=category,
            provider=provider,
            amount_paise=amount,
            frequency=frequency,
            next_due=demo.today + timedelta(days=days),
        )
        session.add(bill)
        session.flush()
        attach_reminder(session, bill)


def register() -> None:
    register_seeder(seed_demo)
