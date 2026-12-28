from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session
from app.api.params import MONTH_PATTERN, month_or_422
from app.services import budgets

router = APIRouter(prefix="/v1/families", tags=["budgets"])


class BudgetIn(BaseModel):
    monthly_paise: int = Field(ge=0)


@router.get("/{family_id}/budgets")
def list_budgets(
    family_id: int,
    month: str | None = Query(default=None, pattern=MONTH_PATTERN),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    year, number = month_or_422(month, now)
    return {"month": f"{year:04d}-{number:02d}", "categories": list(budgets.CATEGORIES), "items": budgets.status(session, family_id, year, number)}


@router.put("/{family_id}/budgets/{category}")
def put_budget(family_id: int, category: str, body: BudgetIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    try:
        row = budgets.set_budget(session, family_id, category, body.monthly_paise, now)
        budgets.warn_family(session, family_id, now)
    except budgets.BudgetError as err:
        raise HTTPException(422, str(err)) from err
    session.commit()
    return {"category": category.strip().lower(), "monthly_paise": row.monthly_paise if row else 0}
