import json
import os
import threading
import time
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

LOG_FILE = Path(os.environ.get("SARVAM_LOG", Path(__file__).resolve().parent.parent / "data" / "sarvam.log"))
TEXT_LIMIT = 160
RECENT_SIZE = 50
_lock = threading.Lock()
_recent: deque[dict] = deque(maxlen=RECENT_SIZE)
_slip: ContextVar[list[dict] | None] = ContextVar("work_slip", default=None)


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
    start = time.perf_counter()
    try:
        yield
    except Exception as error:
        ms = round((time.perf_counter() - start) * 1000)
        _note(model, op, ms, False)
        record(model, op, "error", ms=ms, error=f"{type(error).__name__}: {error}", **fields)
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
