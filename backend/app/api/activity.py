from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session
from app.services import activity

router = APIRouter(tags=["activity"])


@router.get("/v1/families/{family_id}/activity")
def family_activity(
    family_id: int,
    limit: int = Query(default=activity.LIMIT, ge=1, le=100),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    return activity.feed(session, family_id, now, limit)
