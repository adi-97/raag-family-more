from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_now, get_session
from app.model_log import work_slip
from app.models import Family, Member, MemberStatus, Role
from app.services import setup_talk
from app.timeutil import ist_date

router = APIRouter(prefix="/v1/families", tags=["talk to set up"])


class ReadIn(BaseModel):
    text: str = Field(min_length=3, max_length=setup_talk.MAX_TEXT)


@router.post("/{family_id}/setup/read")
async def read(family_id: int, body: ReadIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    if session.get(Family, family_id) is None:
        raise HTTPException(404, "family not found")
    elder = session.scalar(
        select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER, Member.status == MemberStatus.ACTIVE).order_by(Member.id).limit(1)
    )
    known = {"name": elder.name, "language": elder.language, "phone": elder.phone} if elder else None
    with work_slip() as slip:
        result = await run_in_threadpool(setup_talk.draft, body.text, ist_date(now), known)
    return {**result, "work_slip": slip}
