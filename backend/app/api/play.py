from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session, refused
from app.api.kids import BASE, OWN, _kid
from app.api.link import elder_for_token
from app.services import kids_corner
from app.services import play as service

router = APIRouter(tags=["play"])


class MoveIn(BaseModel):
    cell: int = Field(ge=0, le=8)


def _run(session: Session, action):
    with refused(session, service.PlayError):
        result = action()
    session.commit()
    return result


def _elder(kid: kids_corner.Kid):
    if kid.elder is None:
        raise HTTPException(404, "no grandparent in this family")
    return kid.elder


@router.get(BASE + "/play")
@router.get(OWN + "/play")
def kid_play(kid: kids_corner.Kid = Depends(_kid), session: Session = Depends(get_session)):
    game = service.latest_for_kid(session, kid.child, _elder(kid))
    return {"game": service.out(session, game, "kid") if game else None}


@router.post(BASE + "/play", status_code=201)
@router.post(OWN + "/play", status_code=201)
def kid_play_start(kid: kids_corner.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    game = _run(session, lambda: service.start(session, kid.child, _elder(kid), now))
    return {"game": service.out(session, game, "kid")}


@router.post(BASE + "/play/move")
@router.post(OWN + "/play/move")
def kid_play_move(body: MoveIn, kid: kids_corner.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    def act():
        game = service.latest_for_kid(session, kid.child, _elder(kid))
        if game is None:
            raise service.PlayError(404, "game not found")
        return service.move(session, game, "kid", body.cell, now)

    return {"game": service.out(session, _run(session, act), "kid")}


@router.get("/v1/link/{token}/play")
def elder_play(token: str, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    return {"games": [service.out(session, g, "elder") for g in service.games_for_elder(session, elder)]}


@router.post("/v1/link/{token}/play/{game_id}/move")
def elder_play_move(token: str, game_id: int, body: MoveIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)

    def act():
        game = service.get_for_side(session, game_id, "elder", elder)
        return service.move(session, game, "elder", body.cell, now)

    return {"game": service.out(session, _run(session, act), "elder")}
