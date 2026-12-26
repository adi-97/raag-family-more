import re
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.models import AccountRole
from app.services import users

FAMILY_PATH = re.compile(r"^/v1/families/(\d+)(?:/|$)")
VOICE_PATH = re.compile(r"^/v1/(link/[^/]+|families/\d+/members/\d+|families/\d+/setup)(?:/call/\d+)?/(hear|speak|chat|assist|intake|reply|read)$")
READS = {"GET", "HEAD", "OPTIONS"}
DEMO_ONLY = {"/v1/sarvam/recent"}
PER_MINUTE = 30
PER_DAY = 1500
MINUTE, DAY = 60.0, 86400.0


def _bearer(request: Request) -> str:
    kind, _, raw = request.headers.get("authorization", "").partition(" ")
    return raw.strip() if kind.lower() == "bearer" else ""


def _verdict(app: FastAPI, family_id: int, raw: str, method: str) -> tuple[int, str] | None:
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
    if membership.role == AccountRole.VIEWER and method not in READS:
        return 403, "viewers can only look"
    return None


class Budget:
    def __init__(self):
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def spend(self, key: str, now: float) -> bool:
        seen = self.calls[key]
        while seen and now - seen[0] > DAY:
            seen.popleft()
        recent = sum(1 for at in reversed(seen) if now - at <= MINUTE)
        if recent >= PER_MINUTE or len(seen) >= PER_DAY:
            return False
        seen.append(now)
        return True


def install(app: FastAPI, demo: bool) -> None:
    budget = Budget()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if path in DEMO_ONLY and not demo:
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        voice = VOICE_PATH.match(path)
        if voice and request.method == "POST" and not budget.spend(voice.group(1), time.monotonic()):
            return JSONResponse({"detail": "rate_limited"}, status_code=429)
        family = FAMILY_PATH.match(path)
        if family:
            denied = await run_in_threadpool(_verdict, app, int(family.group(1)), _bearer(request), request.method)
            if denied:
                return JSONResponse({"detail": denied[1]}, status_code=denied[0])
        return await call_next(request)
