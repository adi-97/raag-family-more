from datetime import datetime
from typing import Callable

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.calls.service import dispatch_due_calls
from app.reminders.engine import dispatch_due_notifications, expand, plan_touched

PeriodicTask = Callable[[Session, datetime], None]
PERIODIC: list[PeriodicTask] = []
SCHEDULER_LOCK_ID = 7_201_226


def register_periodic(task: PeriodicTask) -> PeriodicTask:
    if task not in PERIODIC:
        PERIODIC.append(task)
    return task


def _is_leader(session: Session) -> bool:
    if session.get_bind().dialect.name != "postgresql":
        return True
    return bool(session.execute(text("SELECT pg_try_advisory_xact_lock(:id)"), {"id": SCHEDULER_LOCK_ID}).scalar())


def tick(session: Session, now: datetime) -> dict:
    if not _is_leader(session):
        session.commit()
        return {"leader": False}
    plan_touched(session, expand(session, now), now)
    for task in PERIODIC:
        task(session, now)
    counts = dispatch_due_calls(session, now)
    counts["notifications"] = dispatch_due_notifications(session, now)
    session.commit()
    return counts
