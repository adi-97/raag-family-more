import json
import os
import threading
import time
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOG_FILE = Path(os.environ.get("SARVAM_LOG", Path(__file__).resolve().parent.parent / "data" / "sarvam.log"))
TEXT_LIMIT = 160
RECENT_SIZE = 50
_lock = threading.Lock()
_recent: deque[dict] = deque(maxlen=RECENT_SIZE)
_slip: ContextVar[list[dict] | None] = ContextVar("work_slip", default=None)
IST = timezone(timedelta(hours=5, minutes=30))
COOL_OFF_SECONDS = 300
_budget = {"day": "", "used": 0, "paused_until": 0.0, "told": ""}


class SarvamPaused(RuntimeError):
    pass


def daily_cap() -> int | None:
    try:
        return int(os.environ["SARVAM_DAILY_CAP"])
    except (KeyError, ValueError):
        return None


def rate_limited(error: BaseException) -> bool:
    return getattr(error, "status_code", None) == 429 or "429" in str(error)[:200]


def budget() -> dict:
    with _lock:
        _roll_day()
        return {
            "day": _budget["day"],
            "used": _budget["used"],
            "cap": daily_cap(),
            "cooling_off_seconds": max(0, round(_budget["paused_until"] - time.time())),
        }


def reset_budget() -> None:
    with _lock:
        _budget.update(day="", used=0, paused_until=0.0, told="")


def _roll_day() -> None:
    day = datetime.now(IST).date().isoformat()
    if _budget["day"] != day:
        _budget.update(day=day, used=0, told="")


def _admit(model: str, op: str) -> None:
    with _lock:
        _roll_day()
        if time.time() < _budget["paused_until"]:
            reason = "cooling_off"
        elif (cap := daily_cap()) is not None and _budget["used"] >= cap:
            reason = "daily_cap"
        else:
            _budget["used"] += 1
            _budget["told"] = ""
            return
        tell = _budget["told"] != reason
        _budget["told"] = reason
    _note(model, op, 0, False)
    if tell:
        record(model, op, reason, cap=daily_cap())
    raise SarvamPaused(reason)


def _cool_off() -> None:
    with _lock:
        _budget["paused_until"] = time.time() + COOL_OFF_SECONDS


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record(model: str, op: str, outcome: str, **fields) -> None:
    entry = {"at": _now(), "model": model, "op": op, "outcome": outcome}
    entry.update({k: (v[:TEXT_LIMIT] if isinstance(v, str) else v) for k, v in fields.items() if v is not None})
    line = json.dumps(entry, ensure_ascii=False, default=str)
    with _lock:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def _note(model: str, op: str, ms: int, ok: bool) -> None:
    step = {"model": model, "op": op, "ms": ms, "ok": ok}
    slip = _slip.get()
    if slip is not None:
        slip.append(step)
    with _lock:
        _recent.appendleft({"at": _now(), **step})


@contextmanager
def watched(model: str, op: str, **fields):
    _admit(model, op)
    start = time.perf_counter()
    try:
        yield
    except Exception as error:
        ms = round((time.perf_counter() - start) * 1000)
        _note(model, op, ms, False)
        limited = rate_limited(error)
        if limited:
            _cool_off()
        record(model, op, "rate_limited" if limited else "error", ms=ms, error=f"{type(error).__name__}: {error}", **fields)
        raise
    _note(model, op, round((time.perf_counter() - start) * 1000), True)


@contextmanager
def work_slip():
    steps: list[dict] = []
    token = _slip.set(steps)
    try:
        yield steps
    finally:
        _slip.reset(token)


def recent() -> list[dict]:
    with _lock:
        return list(_recent)
