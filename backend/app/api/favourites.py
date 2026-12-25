from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session
from app.api.link import elder_for_token
from app.languages import Language
from app.services import favourites as svc
from app.services import news

router = APIRouter(tags=["favourites"])


class FavouriteIn(BaseModel):
    elder_id: int
    kind: str = Field(default="song", max_length=16)
    title: str = Field(min_length=1, max_length=120)
    url: str | None = Field(default=None, max_length=400)


class MoveIn(BaseModel):
    position: int = Field(ge=0)


def _guard(fn):
    try:
        return fn()
    except svc.FavouriteNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except svc.FavouriteError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/v1/families/{family_id}/favourites", status_code=201)
def add_favourite(family_id: int, body: FavouriteIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    row = _guard(lambda: svc.add(session, family_id, body.elder_id, body.kind, body.title, body.url, now))
    session.commit()
    return svc.favourite_out(row)


@router.post("/v1/families/{family_id}/favourites/{favourite_id}/move", status_code=204)
def move_favourite(family_id: int, favourite_id: int, body: MoveIn, session: Session = Depends(get_session)):
    _guard(lambda: svc.move(session, family_id, favourite_id, body.position))
    session.commit()


@router.delete("/v1/families/{family_id}/favourites/{favourite_id}", status_code=204)
def delete_favourite(family_id: int, favourite_id: int, session: Session = Depends(get_session)):
    _guard(lambda: svc.remove(session, family_id, favourite_id))
    session.commit()


@router.get("/v1/link/{token}/favourites")
def elder_favourites(token: str, session: Session = Depends(get_session)):
    return svc.list_for(session, elder_for_token(session, token))


@router.get("/v1/link/{token}/news")
async def elder_news(token: str, language: Language | None = None, session: Session = Depends(get_session)):
    code = (language or Language(elder_for_token(session, token).language)).value
    return await run_in_threadpool(news.news_out, code)


@router.post("/v1/link/{token}/favourites/{favourite_id}/played", status_code=204)
def favourite_played(token: str, favourite_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    _guard(lambda: svc.played(session, elder, favourite_id, now))
    session.commit()
