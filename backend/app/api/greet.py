from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.api.link import elder_for_token
from app.languages import Language
from app.model_log import work_slip
from app.services import greet

router = APIRouter(tags=["greet"])


class GreetIn(BaseModel):
    language: Language | None = None


@router.post("/v1/link/{token}/greet")
def greet_her(token: str, body: GreetIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    with work_slip() as slip:
        result = greet.greet(session, elder, now, body.language or elder.language)
        session.commit()
    return {**result, "language": body.language or elder.language, "work_slip": slip}
