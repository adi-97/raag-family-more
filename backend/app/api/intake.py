from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session
from app.api.link import elder_for_token
from app.languages import Language
from app.models import CaptureVerdict
from app.services import intake as service

router = APIRouter(tags=["intake"])


class IntakeIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Language | None = None
    source: str = Field(default="elder_voice", min_length=1, max_length=24)
    trace_id: str | None = Field(default=None, max_length=32)


@router.post("/v1/link/{token}/intake", status_code=201)
def elder_intake(
    token: str,
    body: IntakeIn,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    elder = elder_for_token(session, token)
    try:
        result = service.orchestrate(
            session,
            elder,
            body.text,
            now,
            language=body.language,
            source=body.source,
            trace_id=body.trace_id,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    session.commit()
    return result


@router.get("/v1/families/{family_id}/intake")
def list_intake(
    family_id: int,
    verdict: CaptureVerdict | None = None,
    elder_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    return service.family_ledger(session, family_id, limit=limit, verdict=verdict, elder_id=elder_id)
