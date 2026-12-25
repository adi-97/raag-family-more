from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import family_or_404, get_now, get_session, member_in_family
from app.api.link import elder_for_token
from app.services import prefs, todos
from app.services.weather import weather

router = APIRouter(tags=["today"])


class TodoIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    added_by_id: int | None = None


class DoneIn(BaseModel):
    done: bool = True


def _guard(fn):
    try:
        return fn()
    except todos.TodoNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except todos.TodoError as exc:
        raise HTTPException(422, str(exc)) from exc


async def _weather_for(session: Session, elder) -> dict:
    return {"weather": await run_in_threadpool(weather, prefs.city(session, elder))}


@router.get("/v1/link/{token}/weather")
async def elder_weather(token: str, session: Session = Depends(get_session)):
    return await _weather_for(session, elder_for_token(session, token))


@router.get("/v1/link/{token}/todos")
def elder_todos(token: str, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    return todos.listed(session, elder.family_id, now, elder.id)


@router.post("/v1/link/{token}/todos", status_code=201)
def elder_add_todo(token: str, body: TodoIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    row = _guard(lambda: todos.add(session, elder, body.text, now))
    session.commit()
    return todos.todo_out(row)


@router.post("/v1/link/{token}/todos/{todo_id}/done")
def elder_mark_todo(token: str, todo_id: int, body: DoneIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    row = _guard(lambda: todos.mark(session, elder.family_id, todo_id, body.done, now, elder.id))
    session.commit()
    return todos.todo_out(row)


@router.delete("/v1/link/{token}/todos/{todo_id}", status_code=204)
def elder_remove_todo(token: str, todo_id: int, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    _guard(lambda: todos.remove(session, elder.family_id, todo_id, elder.id))
    session.commit()


@router.get("/v1/families/{family_id}/members/{member_id}/weather")
async def member_weather(family_id: int, member_id: int, session: Session = Depends(get_session)):
    return await _weather_for(session, member_in_family(session, family_id, member_id))


@router.get("/v1/families/{family_id}/members/{member_id}/todos")
def member_todos(family_id: int, member_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member_in_family(session, family_id, member_id)
    return todos.listed(session, family_id, now, member_id)


@router.post("/v1/families/{family_id}/members/{member_id}/todos", status_code=201)
def member_add_todo(family_id: int, member_id: int, body: TodoIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = member_in_family(session, family_id, member_id)
    by = member_in_family(session, family_id, body.added_by_id) if body.added_by_id else None
    row = _guard(lambda: todos.add(session, elder, body.text, now, by))
    session.commit()
    return todos.todo_out(row)


@router.post("/v1/families/{family_id}/todos/{todo_id}/done")
def family_mark_todo(family_id: int, todo_id: int, body: DoneIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    row = _guard(lambda: todos.mark(session, family_id, todo_id, body.done, now))
    session.commit()
    return todos.todo_out(row)


@router.delete("/v1/families/{family_id}/todos/{todo_id}", status_code=204)
def family_remove_todo(family_id: int, todo_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    _guard(lambda: todos.remove(session, family_id, todo_id))
    session.commit()
