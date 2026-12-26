from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.service import address_of
from app.models import Member, PlayGame

EMPTY = "."
MARK = {"kid": "X", "elder": "O"}
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))
FINISHED_SHOWN = 3


class PlayError(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def winner_of(board: str) -> str | None:
    for a, b, c in LINES:
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return board[a]
    return None


def start(session: Session, kid: Member, elder: Member, now: datetime) -> PlayGame:
    active = session.scalar(
        select(PlayGame).where(PlayGame.kid_id == kid.id, PlayGame.elder_id == elder.id, PlayGame.status == "playing").order_by(PlayGame.id.desc())
    )
    if active is not None:
        return active
    game = PlayGame(family_id=kid.family_id, kid_id=kid.id, elder_id=elder.id, created_at=now, updated_at=now)
    session.add(game)
    session.flush()
    return game


def move(session: Session, game: PlayGame, who: str, cell: int, now: datetime) -> PlayGame:
    locked = session.scalar(select(PlayGame).where(PlayGame.id == game.id).with_for_update())
    if locked is None or not 0 <= cell <= 8:
        raise PlayError(422, "pick a square from 0 to 8")
    if locked.status != "playing":
        raise PlayError(409, "this game is over")
    if locked.turn != who:
        raise PlayError(409, "it is not your turn")
    if locked.board[cell] != EMPTY:
        raise PlayError(409, "that square is taken")
    board = locked.board[:cell] + MARK[who] + locked.board[cell + 1 :]
    locked.board = board
    if winner_of(board):
        locked.status = f"won_{who}"
    elif EMPTY not in board:
        locked.status = "draw"
    else:
        locked.turn = "elder" if who == "kid" else "kid"
    locked.updated_at = now
    session.flush()
    return locked


def latest_for_kid(session: Session, kid: Member, elder: Member) -> PlayGame | None:
    return session.scalar(
        select(PlayGame).where(PlayGame.kid_id == kid.id, PlayGame.elder_id == elder.id).order_by(PlayGame.created_at.desc(), PlayGame.id.desc())
    )


def games_for_elder(session: Session, elder: Member) -> list[PlayGame]:
    rows = session.scalars(select(PlayGame).where(PlayGame.elder_id == elder.id).order_by(PlayGame.created_at.desc(), PlayGame.id.desc()))
    seen: set[int] = set()
    latest = []
    for game in rows:
        if game.kid_id in seen:
            continue
        seen.add(game.kid_id)
        latest.append(game)
    return latest[:FINISHED_SHOWN]


def out(session: Session, game: PlayGame, side: str) -> dict:
    other = session.get(Member, game.kid_id if side == "elder" else game.elder_id)
    return {
        "id": game.id,
        "board": game.board,
        "turn": game.turn,
        "status": game.status,
        "you": side,
        "your_turn": game.status == "playing" and game.turn == side,
        "opponent": address_of(other) if other else "",
    }


def get_for_side(session: Session, game_id: int, side: str, member: Member) -> PlayGame:
    game = session.get(PlayGame, game_id)
    if game is None or (game.kid_id if side == "kid" else game.elder_id) != member.id:
        raise PlayError(404, "game not found")
    return game


def register() -> None:
    return None
