from datetime import timedelta

from app import jobs, worker
from app.models import Call, CallStatus, Job, JobStatus
from app.providers import SimulatorProvider

from .conftest import ist

NOW = ist(2026, 12, 26, 10, 0)


class CountingProvider(SimulatorProvider):
    def __init__(self, fail_after_dial: bool = False):
        self.dials = 0
        self.fail_after_dial = fail_after_dial

    def start_call(self, call, member):
        self.dials += 1
        if self.fail_after_dial:
            raise RuntimeError("line dropped after dialling")
        return super().start_call(call, member)


def queued_call(session, family):
    call = Call(family_id=family["family"].id, member_id=family["amma"].id, purpose="reminders", scheduled_for=NOW, status=CallStatus.QUEUED, trace_id="t-call")
    session.add(call)
    session.flush()
    job = jobs.enqueue(session, "place_call", {"call_id": call.id}, NOW, trace_id="t-call", dedupe_key=f"call:{call.id}", family_id=family["family"].id)
    session.commit()
    return call, job


def test_enqueue_without_dedupe_makes_separate_jobs(session):
    a = jobs.enqueue(session, "notify", {}, NOW, trace_id="a")
    b = jobs.enqueue(session, "notify", {}, NOW, trace_id="b")
    assert a.id != b.id


def test_enqueue_with_same_dedupe_key_returns_the_first_job(session):
    a = jobs.enqueue(session, "notify", {"n": 1}, NOW, trace_id="a", dedupe_key="k")
    b = jobs.enqueue(session, "notify", {"n": 2}, NOW, trace_id="b", dedupe_key="k")
    assert a.id == b.id
    assert session.query(Job).count() == 1


def test_claim_takes_oldest_due_job_and_skips_future_ones(session):
    later = jobs.enqueue(session, "notify", {}, NOW + timedelta(minutes=5), trace_id="later")
    first = jobs.enqueue(session, "notify", {}, NOW - timedelta(minutes=2), trace_id="first")
    jobs.enqueue(session, "notify", {}, NOW - timedelta(minutes=1), trace_id="second")
    session.commit()
    job = jobs.claim(session, "w1", NOW)
    assert job.id == first.id
    assert job.status == JobStatus.RUNNING and job.attempts == 1 and job.locked_by == "w1"
    claimed = {jobs.claim(session, "w1", NOW).id}
    assert later.id not in claimed
    assert jobs.claim(session, "w1", NOW) is None


def test_a_running_job_is_not_claimed_twice_until_its_lease_expires(session):
    jobs.enqueue(session, "notify", {}, NOW, trace_id="x")
    session.commit()
    job = jobs.claim(session, "w1", NOW, lease=timedelta(minutes=2))
    assert jobs.claim(session, "w2", NOW + timedelta(minutes=1)) is None
    again = jobs.claim(session, "w2", NOW + timedelta(minutes=3))
    assert again.id == job.id and again.locked_by == "w2" and again.attempts == 2


def test_fail_requeues_with_growing_backoff_then_gives_up(session):
    jobs.enqueue(session, "notify", {}, NOW, trace_id="x", max_attempts=3)
    session.commit()
    waits = []
    at = NOW
    for _ in range(3):
        job = jobs.claim(session, "w1", at)
        jobs.fail(session, job, "boom", at)
        if job.status == JobStatus.QUEUED:
            waits.append(job.run_at - at)
            at = job.run_at
    assert waits == [timedelta(seconds=30), timedelta(seconds=60)]
    assert job.status == JobStatus.FAILED and job.locked_by is None


def test_fail_keeps_only_the_first_2000_characters_of_the_error(session):
    jobs.enqueue(session, "notify", {}, NOW, trace_id="x")
    session.commit()
    job = jobs.claim(session, "w1", NOW)
    jobs.fail(session, job, "e" * 5000, NOW)
    assert len(job.last_error) == 2000


def test_backoff_never_exceeds_fifteen_minutes(session):
    jobs.enqueue(session, "notify", {}, NOW, trace_id="x", max_attempts=50)
    session.commit()
    job = jobs.claim(session, "w1", NOW)
    job.attempts = 20
    jobs.fail(session, job, "boom", NOW)
    assert job.run_at - NOW == timedelta(seconds=900)


def test_worker_keeps_going_after_one_job_fails(session, monkeypatch):
    seen = []
    monkeypatch.setitem(worker.JOB_HANDLERS, "explode", lambda s, j, n, p: (_ for _ in ()).throw(ValueError("bad")))
    monkeypatch.setitem(worker.JOB_HANDLERS, "record", lambda s, j, n, p: seen.append(j.id))
    bad = jobs.enqueue(session, "explode", {}, NOW - timedelta(seconds=2), trace_id="bad")
    good = jobs.enqueue(session, "record", {}, NOW - timedelta(seconds=1), trace_id="good")
    session.commit()
    assert worker.run_jobs(session, NOW, SimulatorProvider(), "w1") == 2
    assert seen == [good.id]
    session.refresh(bad)
    assert bad.status == JobStatus.QUEUED and "bad" in bad.last_error


def test_unknown_job_kind_is_failed_not_dropped(session):
    job = jobs.enqueue(session, "no_such_kind", {}, NOW, trace_id="x", max_attempts=1)
    session.commit()
    worker.run_jobs(session, NOW, SimulatorProvider(), "w1")
    session.refresh(job)
    assert job.status == JobStatus.FAILED and "unknown job kind" in job.last_error


def test_place_call_dials_once_and_marks_the_call_in_progress(session, family):
    call, _ = queued_call(session, family)
    provider = CountingProvider()
    worker.run_jobs(session, NOW, provider, "w1")
    session.refresh(call)
    assert provider.dials == 1
    assert call.status == CallStatus.IN_PROGRESS and call.provider_attempt_id.startswith("sim-")


def test_place_call_skips_a_call_that_is_no_longer_queued(session, family):
    call, _ = queued_call(session, family)
    call.status = CallStatus.CANCELLED
    session.commit()
    provider = CountingProvider()
    worker.run_jobs(session, NOW, provider, "w1")
    assert provider.dials == 0


def test_a_call_that_failed_after_dialling_is_never_redialled(session, family):
    call, job = queued_call(session, family)
    provider = CountingProvider(fail_after_dial=True)
    worker.run_jobs(session, NOW, provider, "w1")
    session.refresh(job)
    worker.run_jobs(session, job.run_at + timedelta(seconds=1), provider, "w1")
    assert provider.dials == 1
