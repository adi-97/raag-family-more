from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.languages import written_in
from app.models import Member, Role, Todo
from app.services.dashboard import register_section
from app.services.demo import DemoFamily, register_seeder
from app.services.safety import mask_secrets
from app.services.translation import translate
from app.timeutil import IST, ist_date, ist_iso

MAX_OPEN = 30


class TodoError(Exception):
    pass


class TodoNotFound(TodoError):
    pass


def todo_out(row: Todo) -> dict:
    return {
        "id": row.id,
        "member_id": row.member_id,
        "text": row.her_text or row.text,
        "original_text": row.text,
        "added_by_id": row.added_by_id,
        "done": row.done_at is not None,
        "done_at": ist_iso(row.done_at),
        "created_at": ist_iso(row.created_at),
    }


def _today_start(now: datetime) -> datetime:
    return datetime.combine(ist_date(now), datetime.min.time(), IST)


def listed(session: Session, family_id: int, now: datetime, member_id: int | None = None) -> list[dict]:
    query = select(Todo).where(Todo.family_id == family_id, or_(Todo.done_at.is_(None), Todo.done_at >= _today_start(now)))
    if member_id is not None:
        query = query.where(Todo.member_id == member_id)
    rows = session.scalars(query.order_by(Todo.done_at.is_not(None), Todo.created_at)).all()
    return [todo_out(r) for r in rows]


def add(session: Session, member: Member, text: str, now: datetime, added_by: Member | None = None) -> Todo:
    text = " ".join(mask_secrets(text).split())
    if not text:
        raise TodoError("say what to do")
    if member.role != Role.ELDER:
        raise TodoError("to-do lists are for the grandparent")
    open_count = session.query(Todo).filter(Todo.member_id == member.id, Todo.done_at.is_(None)).count()
    if open_count >= MAX_OPEN:
        raise TodoError(f"at most {MAX_OPEN} open items")
    text = text[:200]
    her_text = translate(text, written_in(text, added_by.language), member.language).text if added_by else None
    row = Todo(family_id=member.family_id, member_id=member.id, added_by_id=added_by.id if added_by else None, text=text, her_text=her_text, created_at=now)
    session.add(row)
    session.flush()
    return row


def _row(session: Session, family_id: int, todo_id: int, member_id: int | None = None) -> Todo:
    row = session.get(Todo, todo_id)
    if row is None or row.family_id != family_id or (member_id is not None and row.member_id != member_id):
        raise TodoNotFound("to-do not found")
    return row


def mark(session: Session, family_id: int, todo_id: int, done: bool, now: datetime, member_id: int | None = None) -> Todo:
    row = _row(session, family_id, todo_id, member_id)
    row.done_at = now if done else None
    session.flush()
    return row


def remove(session: Session, family_id: int, todo_id: int, member_id: int | None = None) -> None:
    session.delete(_row(session, family_id, todo_id, member_id))
    session.flush()


DEMO = (("priya", "Call Lakshmi aunty about the temple visit"), (None, "காய்கறி வாங்க வேண்டும்"), (None, "துளசிக்கு தண்ணீர் ஊற்ற வேண்டும்"))


def seed_demo(session: Session, demo: DemoFamily, now: datetime) -> None:
    amma = demo.members["amma"]
    for who, text in DEMO:
        add(session, amma, text, now, demo.members[who] if who else None)


def register() -> None:
    register_seeder(seed_demo)
    register_section("todos", lambda session, family_id, now: listed(session, family_id, now))
