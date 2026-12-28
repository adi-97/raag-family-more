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
LOG_MAX_BYTES = 5 * 1024 * 1024
PRIVATE_FIELDS = {"said", "text", "args", "who"}
RECENT_SIZE = 50
_lock = threading.Lock()
_recent: deque[dict] = deque(maxlen=RECENT_SIZE)
_slip: ContextVar[list[dict] | None] = ContextVar("work_slip", default=None)
_family: ContextVar[int | None] = ContextVar("sarvam_family", default=None)
PUBLIC_DEFAULT = 300
IST = timezone(timedelta(hours=5, minutes=30))
COOL_OFF_SECONDS = 300
_budget = {"day": "", "used": 0, "paused_until": 0.0, "told": ""}
_shared = {"count": None}


class SarvamPaused(RuntimeError):
    pass


def daily_cap() -> int | None:
    try:
        return int(os.environ["SARVAM_DAILY_CAP"])
    except (KeyError, ValueError):
        return None


def public_demo() -> bool:
    return os.environ.get("PUBLIC_DEMO", "0") == "1"


def public_cap() -> int | None:
    if not public_demo():
        return None
    try:
        return int(os.environ.get("PUBLIC_DEMO_SARVAM_PER_DAY", PUBLIC_DEFAULT))
    except ValueError:
        return PUBLIC_DEFAULT


def for_family(family_id: int | None):
    return _family.set(family_id)


def reset_family(token) -> None:
    _family.reset(token)


def rate_limited(error: BaseException) -> bool:
    return getattr(error, "status_code", None) == 429 or "429" in str(error)[:200]


def budget() -> dict:
    with _lock:
        _roll_day()
        return {
            "day": _budget["day"],
            "used": _budget["used"],
            "cap": daily_cap(),
            "public_cap": public_cap(),
            "cooling_off_seconds": max(0, round(_budget["paused_until"] - time.time())),
        }


def reset_budget() -> None:
    with _lock:
        _budget.update(day="", used=0, paused_until=0.0, told="")


def _roll_day() -> None:
    day = datetime.now(IST).date().isoformat()
    if _budget["day"] != day:
        _budget.update(day=day, used=0, told="")


def share_count(count) -> None:
    _shared["count"] = count


def _caps() -> list[tuple[int, str]]:
    return [(cap, reason) for cap, reason in ((daily_cap(), "daily_cap"), (public_cap(), "demo_budget")) if cap is not None]


def _over_cap(day: str) -> str | None:
    caps, count = _caps(), _shared["count"]
    if caps and count is not None:
        try:
            used = count(day)
        except Exception:
            used = None
        if used is not None:
            with _lock:
                _budget["used"] = used
            return next((reason for cap, reason in caps if used > cap), None)
    with _lock:
        reason = next((reason for cap, reason in caps if _budget["used"] >= cap), None)
        if reason is None:
            _budget["used"] += 1
        return reason


def _admit(model: str, op: str) -> None:
    with _lock:
        _roll_day()
        day, paused = _budget["day"], time.time() < _budget["paused_until"]
    reason = "cooling_off" if paused else _over_cap(day)
    with _lock:
        if reason is None:
            _budget["told"] = ""
            return
        tell = _budget["told"] != reason
        _budget["told"] = reason
    _note(model, op, 0, False)
    if tell:
        record(model, op, reason, cap=daily_cap(), public_cap=public_cap())
    raise SarvamPaused(reason)


def _cool_off() -> None:
    with _lock:
        _budget["paused_until"] = time.time() + COOL_OFF_SECONDS


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _field(key: str, value):
    if key in PRIVATE_FIELDS and os.environ.get("SARVAM_LOG_TEXT", "0") != "1":
        return {"chars": len(value) if isinstance(value, str) else len(json.dumps(value, default=str))}
    return value[:TEXT_LIMIT] if isinstance(value, str) else value


def record(model: str, op: str, outcome: str, **fields) -> None:
    entry = {"at": _now(), "model": model, "op": op, "outcome": outcome}
    entry.update({k: _field(k, v) for k, v in fields.items() if v is not None})
    line = json.dumps(entry, ensure_ascii=False, default=str)
    if str(LOG_FILE) == "-":
        print(line, flush=True)
        return
    with _lock:
        try:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            if LOG_FILE.exists() and LOG_FILE.stat().st_size > LOG_MAX_BYTES:
                LOG_FILE.replace(LOG_FILE.with_suffix(".old.log"))
            with LOG_FILE.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            print(line, flush=True)


def _note(model: str, op: str, ms: int, ok: bool) -> None:
    step = {"model": model, "op": op, "ms": ms, "ok": ok}
    slip = _slip.get()
    if slip is not None:
        slip.append(step)
    with _lock:
        _recent.appendleft({"at": _now(), "family_id": _family.get(), **step})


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


def recent(family_id: int) -> list[dict]:
    with _lock:
        return [{k: v for k, v in r.items() if k != "family_id"} for r in _recent if r["family_id"] == family_id]
