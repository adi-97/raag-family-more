import logging
import os
import threading
import time as systime
import uuid
from datetime import datetime, timedelta
from typing import Callable

from sqlalchemy.orm import Session, sessionmaker

from app import features, jobs, scheduler
from app.models import Call, CallStatus, Job, Member, ReminderEvent
from app.notifications import deliver_event
from app.providers import CallProvider, RoutingProvider
from app.timeutil import utcnow

log = logging.getLogger("worker")

JobHandler = Callable[[Session, Job, datetime, CallProvider], None]


class Clock:
    def __init__(self) -> None:
        self.offset = timedelta(0)
        self.lock = threading.Lock()

    def now(self) -> datetime:
        with self.lock:
            return utcnow() + self.offset

    def set(self, at: datetime) -> None:
        with self.lock:
            self.offset = at - utcnow()

    def reset(self) -> None:
        with self.lock:
            self.offset = timedelta(0)


def place_call(session: Session, job: Job, now: datetime, provider: CallProvider) -> None:
    call = session.get(Call, job.payload["call_id"])
    if call is None or call.status != CallStatus.QUEUED:
        return
    member = session.get(Member, call.member_id)
    chosen = provider.pick(session, call, member) if hasattr(provider, "pick") else provider
    call.provider = chosen.name
    call.status = CallStatus.UNKNOWN
    session.commit()
    call.provider_attempt_id = chosen.start_call(call, member)
    call.status = CallStatus.IN_PROGRESS
    session.flush()


def notify(session: Session, job: Job, now: datetime, provider: CallProvider) -> None:
    event = session.get(ReminderEvent, job.payload["event_id"])
    if event is not None:
        deliver_event(session, event, job.payload["member_id"], job.payload["channel"], now)


JOB_HANDLERS: dict[str, JobHandler] = {"place_call": place_call, "notify": notify}


def register_job(kind: str, handler: JobHandler) -> JobHandler:
    JOB_HANDLERS[kind] = handler
    return handler


def run_jobs(session: Session, now: datetime, provider: CallProvider, worker_id: str, limit: int = 50) -> int:
    done = 0
    while done < limit:
        job = jobs.claim(session, worker_id, now)
        if job is None:
            break
        try:
            handler = JOB_HANDLERS.get(job.kind)
            if handler is None:
                raise ValueError(f"unknown job kind {job.kind}")
            handler(session, job, now, provider)
            jobs.complete(session, job)
        except Exception as exc:
            session.rollback()
            log.exception("job %s failed trace_id=%s", job.id, job.trace_id)
            jobs.fail(session, session.get(Job, job.id), repr(exc), now)
        done += 1
    return done


def run_once(session_factory: sessionmaker, clock: Clock, provider: CallProvider, worker_id: str) -> dict:
    now = clock.now()
    with session_factory() as session:
        counts = scheduler.tick(session, now)
        counts["jobs"] = run_jobs(session, now, provider, worker_id)
    return counts


def start_background(session_factory: sessionmaker, clock: Clock, provider: CallProvider, interval: float = 5.0):
    stop = threading.Event()
    worker_id = f"worker-{uuid.uuid4().hex[:8]}"

    def loop() -> None:
        while not stop.is_set():
            try:
                run_once(session_factory, clock, provider, worker_id)
            except Exception:
                log.exception("worker tick failed")
            stop.wait(interval)

    threading.Thread(target=loop, name="worker", daemon=True).start()
    return stop


def main() -> None:
    from app.db import init_db, make_engine, make_session_factory

    logging.basicConfig(level=logging.INFO)
    features.load()
    db_engine = make_engine()
    init_db(db_engine)
    factory = make_session_factory(db_engine)
    clock, provider = Clock(), RoutingProvider()
    worker_id = f"worker-{uuid.uuid4().hex[:8]}"
    interval = float(os.environ.get("WORKER_INTERVAL", "5"))
    while True:
        log.info("tick %s", run_once(factory, clock, provider, worker_id))
        systime.sleep(interval)


if __name__ == "__main__":
    main()
