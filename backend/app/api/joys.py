from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.api.link import elder_for_token
from app.services import joys

router = APIRouter(tags=["joys"])


class GameWinIn(BaseModel):
    game: Literal["tictactoe", "sudoku", "crossword", "garden"]


@router.post("/v1/link/{token}/games/won", status_code=204)
def game_won(token: str, body: GameWinIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    joys.log_game(session, elder_for_token(session, token), body.game, now)
    session.commit()
