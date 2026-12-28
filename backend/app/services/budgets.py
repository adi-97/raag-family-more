from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.models import AlertLevel, Budget, Member, Role
from app.notifications import rupees
from app.scheduler import register_periodic
from app.services.intake import EXPENSE_CATEGORIES
from app.services.demo import DemoFamily, register_seeder
from app.services.check_in import MAX_PAISE, current_month, month_bounds, shared_expenses

ALL = "all"
OTHER = "other"
CATEGORIES = (ALL, "medicine", "groceries", "food", "bills", "transport", OTHER)
ALIASES = {"medicines": "medicine", "grocery": "groceries", "bill": "bills"}
NEAR = 80
DEMO_BUDGETS = ((ALL, 1_500_000), ("groceries", 80_000), ("medicine", 200_000))
NEAR_TEXT = "{what} for {elder} has reached {pct}% of this month's {budget} budget ({spent} spent)."
OVER_TEXT = "{what} for {elder} is over this month's {budget} budget: {spent} spent."
WHAT = {ALL: "Spending", "medicine": "Medicine spending", "groceries": "Grocery spending", "food": "Food spending", "bills": "Bills", "transport": "Transport spending", OTHER: "Other spending"}


class BudgetError(ValueError):
    pass


def kind_of(category: str | None) -> str:
    key = (category or "").strip().lower()
    key = ALIASES.get(key, key)
    if key in CATEGORIES:
        return key
    return next((kind for kind, words in EXPENSE_CATEGORIES if any(w in key for w in words)), OTHER) if key else OTHER


def _state(spent: int, budget: int) -> str:
    if spent > budget:
        return "over"
    return "near" if spent * 100 >= budget * NEAR else "ok"


def status(session: Session, family_id: int, year: int, month: int) -> list[dict]:
    budgets = {b.category: b.monthly_paise for b in session.scalars(select(Budget).where(Budget.family_id == family_id))}
    if not budgets:
        return []
    spent = dict.fromkeys(CATEGORIES, 0)
    for expense in shared_expenses(session, family_id, *month_bounds(year, month)):
        spent[ALL] += expense.amount_paise
        kind = kind_of(expense.category)
        spent[OTHER if kind == ALL else kind] += expense.amount_paise
    return [
        {
            "category": key,
            "budget_paise": budgets[key],
            "spent_paise": spent[key],
            "left_paise": budgets[key] - spent[key],
            "percent": round(spent[key] * 100 / budgets[key]),
            "state": _state(spent[key], budgets[key]),
        }
        for key in CATEGORIES
        if key in budgets
    ]


def set_budget(session: Session, family_id: int, category: str, monthly_paise: int, now: datetime) -> Budget | None:
    key = category.strip().lower()
    if key not in CATEGORIES:
        raise BudgetError("Pick a category from the list.")
    if not 0 <= monthly_paise <= MAX_PAISE:
        raise BudgetError("Enter an amount between ₹0 and ₹1 crore.")
    row = session.scalar(select(Budget).where(Budget.family_id == family_id, Budget.category == key))
    if monthly_paise == 0:
        if row is not None:
            session.delete(row)
        return None
    if row is None:
        row = Budget(family_id=family_id, category=key, monthly_paise=monthly_paise)
        session.add(row)
    row.monthly_paise = monthly_paise
    row.updated_at = now
    session.flush()
    return row


def _elder(session: Session, family_id: int) -> Member | None:
    return session.scalar(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER).order_by(Member.id))


def warn_family(session: Session, family_id: int, now: datetime) -> None:
    year, month = current_month(now)
    elder = _elder(session, family_id)
    name = (elder.form_of_address or elder.name) if elder else "the family"
    for row in status(session, family_id, year, month):
        if row["state"] == "ok":
            continue
        over = row["state"] == "over"
        text = (OVER_TEXT if over else NEAR_TEXT).format(
            what=WHAT[row["category"]], elder=name, pct=row["percent"], budget=rupees(row["budget_paise"]), spent=rupees(row["spent_paise"])
        )
        key = f"budget:{family_id}:{row['category']}:{year:04d}-{month:02d}:{row['state']}"
        create_alert(session, family_id, elder.id if elder else None, AlertLevel.ACTION if over else AlertLevel.INFO, "budget", text, key, now)


def warn(session: Session, now: datetime) -> None:
    for family_id in set(session.scalars(select(Budget.family_id))):
        warn_family(session, family_id, now)


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    session.add_all(Budget(family_id=demo.family.id, category=c, monthly_paise=p, updated_at=now) for c, p in DEMO_BUDGETS)


def register() -> None:
    register_periodic(warn)
    register_seeder(seed_demo)
