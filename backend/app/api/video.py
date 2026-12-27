from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session, member_in_family, owned_or_404
from app.models import Alert
from app.services import video

router = APIRouter(prefix="/v1/families", tags=["video"])


class VideoReplyIn(BaseModel):
    member_id: int
    at: str | None = Field(default=None, pattern=r"^\d{1,2}:\d{2}$")


@router.post("/{family_id}/alerts/{alert_id}/video-reply")
def video_reply(family_id: int, alert_id: int, body: VideoReplyIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    alert = owned_or_404(session, Alert, alert_id, family_id, "alert not found")
    member = member_in_family(session, family_id, body.member_id)
    try:
        card = video.answer(session, alert, member, body.at, now)
    except video.VideoError as exc:
        raise HTTPException(422, str(exc)) from exc
    session.commit()
    return {"postcard_id": card.id, "text": card.translated_text}
