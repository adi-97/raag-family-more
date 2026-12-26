import re
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.models import AccountRole, Call
from app.services import users

FAMILY_PATH = re.compile(r"^/v1/families/(\d+)(?:/|$)")
SIM_CALL_PATH = re.compile(r"^/v1/sim/calls/(\d+)/")
SIM_LIST_PATH = "/v1/sim/calls"
LEAVE_PATH = re.compile(r"^/v1/families/\d+/users/\d+$")
VOICE_PATH = re.compile(
    r"^/v1/(link/[^/]+|families/\d+/members/\d+|families/\d+/setup|families/\d+|sim/calls/\d+)(?:/call/\d+|/documents/\d+)?/(hear|speak|chat|assist|intake|reply|read|checkin|postcards|documents|explain|stories|help)$"
)
MAX_KEYS = 10_000
AUTH_PATHS = {"/v1/auth/login", "/v1/auth/register"}
READS = {"GET", "HEAD", "OPTIONS"}
DEMO_ONLY = {"/v1/sarvam/recent"}
PER_MINUTE = 30
PER_DAY = 1500
MINUTE, DAY = 60.0, 86400.0


def _bearer(request: Request) -> str:
    kind, _, raw = request.headers.get("authorization", "").partition(" ")
    return raw.strip() if kind.lower() == "bearer" else ""


def _family_of(app: FastAPI, request: Request) -> int | None:
    path = request.url.path
    family = FAMILY_PATH.match(path)
    if family:
        return int(family.group(1))
    if path == SIM_LIST_PATH:
        raw = request.query_params.get("family_id", "")
        return int(raw) if raw.isdigit() else None
    call = SIM_CALL_PATH.match(path)
    if call:
        with app.state.factory() as session:
            return session.scalar(select(Call.family_id).where(Call.id == int(call.group(1))))
    return None


def _verdict(app: FastAPI, family_id: int, raw: str, method: str, path: str) -> tuple[int, str] | None:
    with app.state.factory() as session:
        if not users.is_claimed(session, family_id):
            return None
        resolved = users.resolve_session(session, raw, app.state.clock.now()) if raw else None
        if resolved is None:
            return 401, "authentication required"
        membership = users.membership_for(session, family_id, resolved[0].id)
        session.commit()
    if membership is None:
        return 403, "not a member of this family"
    if membership.role == AccountRole.VIEWER and method not in READS and not (method == "DELETE" and LEAVE_PATH.match(path)):
        return 403, "viewers can only look"
    return None


class Budget:
    def __init__(self):
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def spend(self, key: str, now: float) -> bool:
        seen = self.calls[key]
        while seen and now - seen[0] > DAY:
            seen.popleft()
        if len(self.calls) > MAX_KEYS:
            self.prune(now)
        recent = sum(1 for at in reversed(seen) if now - at <= MINUTE)
        if recent >= PER_MINUTE or len(seen) >= PER_DAY:
            return False
        seen.append(now)
        return True

    def prune(self, now: float) -> None:
        for key in [k for k, seen in self.calls.items() if not seen or now - seen[-1] > MINUTE]:
            del self.calls[key]


def install(app: FastAPI, demo: bool) -> None:
    budget = Budget()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if path in DEMO_ONLY and not demo:
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        voice = VOICE_PATH.match(path)
        key = voice.group(1) if voice else f"auth:{request.client.host if request.client else ''}" if path in AUTH_PATHS else None
        if key and request.method == "POST" and not budget.spend(key, time.monotonic()):
            return JSONResponse({"detail": "rate_limited"}, status_code=429)
        family_id = await run_in_threadpool(_family_of, app, request)
        if family_id is not None:
            denied = await run_in_threadpool(_verdict, app, family_id, _bearer(request), request.method, path)
            if denied:
                return JSONResponse({"detail": denied[1]}, status_code=denied[0])
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
