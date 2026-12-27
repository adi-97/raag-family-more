from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.api.link import elder_for_token
from app.languages import Language
from app.model_log import work_slip
from app.services import due_now

router = APIRouter(prefix="/v1/link/{token}/due", tags=["due now"])


class SayIn(BaseModel):
    language: Language | None = None


@router.get("")
def due_list(token: str, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    return [due_now.event_out(session, e) for e in due_now.due(session, elder, now)]


@router.post("/{event_id}/say")
def say_reminder(token: str, event_id: int, body: SayIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    language = body.language or elder.language
    with work_slip() as slip:
        text = due_now.remind(session, elder, event_id, now, language)
        if text is None:
            raise HTTPException(404, "nothing due with that id")
        session.commit()
    return {"text": text, "language": language, "work_slip": slip}
