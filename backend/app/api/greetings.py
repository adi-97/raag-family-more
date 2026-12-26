from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session
from app.services import greetings

router = APIRouter(tags=["greetings"])
BASE = "/v1/families/{family_id}/occasions"


class OccasionIn(BaseModel):
    elder_id: int
    kind: str
    name: str = Field(min_length=1, max_length=80)
    on_date: date


class OccasionPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    on_date: date | None = None


class GreetingIn(BaseModel):
    from_member_id: int
    text: str = Field(min_length=1, max_length=greetings.MAX_TEXT)


def _guard(fn):
    try:
        return fn()
    except greetings.OccasionNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except greetings.GreetingError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get(BASE)
def list_occasions(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    return greetings.listed(session, family_id, now)


@router.post(BASE, status_code=201)
def add_occasion(family_id: int, body: OccasionIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    row = _guard(lambda: greetings.add(session, family_id, body.elder_id, body.kind, body.name, body.on_date, now))
    out = greetings.occasion_out(session, row, now)
    session.commit()
    return out


@router.patch(BASE + "/{occasion_id}")
def edit_occasion(family_id: int, occasion_id: int, body: OccasionPatch, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    def run():
        row = greetings.get(session, family_id, occasion_id)
        return greetings.change(session, row, body.name, body.on_date, now)

    row = _guard(run)
    out = greetings.occasion_out(session, row, now)
    session.commit()
    return out


@router.delete(BASE + "/{occasion_id}", status_code=204)
def delete_occasion(family_id: int, occasion_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    _guard(lambda: greetings.remove(session, greetings.get(session, family_id, occasion_id), now))
    session.commit()


@router.post(BASE + "/{occasion_id}/greetings", status_code=201)
def record_greeting(family_id: int, occasion_id: int, body: GreetingIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    def run():
        row = greetings.get(session, family_id, occasion_id)
        greetings.record(session, row, body.from_member_id, body.text, now)
        return row

    row = _guard(run)
    out = greetings.occasion_out(session, row, now)
    session.commit()
    return out

