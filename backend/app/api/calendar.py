from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session
from app.services.calendar import coming_up, month_view
from app.services.check_in import current_month

router = APIRouter(prefix="/v1/families", tags=["calendar"])


@router.get("/{family_id}/calendar")
def calendar(
    family_id: int,
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    year, mon = (int(month[:4]), int(month[5:])) if month else current_month(now)
    return month_view(session, family_id, year, mon)


@router.get("/{family_id}/calendar/upcoming")
def upcoming(family_id: int, days: int = Query(default=60, ge=1, le=120), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    return coming_up(session, family_id, now, days)
