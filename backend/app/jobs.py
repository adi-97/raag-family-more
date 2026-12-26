import uuid
from datetime import datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Job, JobStatus


def new_trace_id() -> str:
    return uuid.uuid4().hex


def enqueue(
    session: Session,
    kind: str,
    payload: dict,
    run_at: datetime,
    trace_id: str,
    dedupe_key: str | None = None,
    family_id: int | None = None,
    max_attempts: int = 5,
) -> Job:
    if dedupe_key:
        existing = session.scalar(select(Job).where(Job.dedupe_key == dedupe_key))
        if existing:
            return existing
    job = Job(
        kind=kind,
        payload=payload,
        run_at=run_at,
        trace_id=trace_id,
        dedupe_key=dedupe_key,
        family_id=family_id,
        max_attempts=max_attempts,
    )
    if not dedupe_key:
        session.add(job)
        session.flush()
        return job
    try:
        with session.begin_nested():
            session.add(job)
    except IntegrityError:
        return session.scalar(select(Job).where(Job.dedupe_key == dedupe_key))
    return job


def _claimable(now: datetime):
    return (
        Job.run_at <= now,
        or_(
            Job.status == JobStatus.QUEUED,
            (Job.status == JobStatus.RUNNING) & (Job.locked_until < now),
        ),
    )


def _claim_postgres(session: Session, worker_id: str, now: datetime, lease: timedelta) -> Job | None:
    job = session.scalars(
        select(Job).where(*_claimable(now)).order_by(Job.run_at, Job.id).limit(1).with_for_update(skip_locked=True)
    ).first()
    if job is None:
        session.commit()
        return None
    job.status = JobStatus.RUNNING
    job.locked_by = worker_id
    job.locked_until = now + lease
    job.attempts += 1
    session.commit()
    return job


def claim(session: Session, worker_id: str, now: datetime, lease: timedelta = timedelta(minutes=2)) -> Job | None:
    if session.get_bind().dialect.name == "postgresql":
        return _claim_postgres(session, worker_id, now, lease)
    candidates = session.scalars(
        select(Job.id)
        .where(
            Job.run_at <= now,
            or_(
                Job.status == JobStatus.QUEUED,
                (Job.status == JobStatus.RUNNING) & (Job.locked_until < now),
            ),
        )
        .order_by(Job.run_at, Job.id)
        .limit(10)
    ).all()
    for job_id in candidates:
        result = session.execute(
            update(Job)
            .where(
                Job.id == job_id,
                or_(
                    Job.status == JobStatus.QUEUED,
                    (Job.status == JobStatus.RUNNING) & (Job.locked_until < now),
                ),
            )
            .values(
                status=JobStatus.RUNNING,
                locked_by=worker_id,
                locked_until=now + lease,
                attempts=Job.attempts + 1,
            )
        )
        if result.rowcount == 1:
            session.commit()
            job = session.get(Job, job_id)
            session.refresh(job)
            return job
    session.commit()
    return None


def complete(session: Session, job: Job) -> None:
    job.status = JobStatus.DONE
    job.locked_by = None
    job.locked_until = None
    session.commit()


def fail(session: Session, job: Job, error: str, now: datetime) -> None:
    job.last_error = error[:2000]
    job.locked_by = None
    job.locked_until = None
    if job.attempts >= job.max_attempts:
        job.status = JobStatus.FAILED
    else:
        job.status = JobStatus.QUEUED
        job.run_at = now + timedelta(seconds=min(30 * 2 ** (job.attempts - 1), 900))
    session.commit()
