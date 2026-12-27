import json
import os
import re
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.api import access
from app.model_log import for_family, reset_family
from app.models import Call, Member
from app.services import public_demo, safety

FAMILY_PATH = re.compile(r"^/v1/families/([0-9]+)(?:/|$)")
SIM_CALL_PATH = re.compile(r"^/v1/sim/calls/([0-9]+)/")
ID_SEGMENT = re.compile(r"^/v1/(?:families|sim/calls)/([^/]*)")
PLAIN_ID = re.compile(r"[0-9]+")
SIM_LIST_PATH = "/v1/sim/calls"
LINK_PATH = re.compile(r"^/v1/link/([^/]+)(?:/|$)")
LINK_TALK = re.compile(r"^/v1/link/([^/]+)/(hear|speak|chat)$")
SEED_PATH = "/v1/demo/seed"
TICK_PATH = "/v1/tick"
VOICE_PATH = re.compile(
    r"^/v1/(link/[^/]+|families/\d+/members/\d+|families/\d+/setup|families/\d+|sim/calls/\d+)(?:/call/\d+|/documents/\d+)?/(hear|speak|chat|assist|intake|reply|read|checkin|postcards|documents|explain|stories|help)$"
)
MAX_KEYS = 10_000
AUTH_PATHS = {"/v1/auth/login", "/v1/auth/register"}
DEMO_ONLY = re.compile(r"^/v1/families/\d+/sarvam/recent$")
PER_TOKEN = {"chat": 20, "hear": 20, "speak": 30}
PER_IP_MINUTE = 60
PER_IP_DAY = 3000
SEEDS_PER_DAY = 3
TICKS_PER_MINUTE = 6
PER_MINUTE = 30
PER_DAY = 1500
MINUTE, DAY = 60.0, 86400.0
LOGIN_PER_MINUTE = 10
LOGIN_PER_DAY = 200
DENIED_PER_MINUTE = 30
MAX_BODY = 12 * 1024 * 1024
MAX_VOICE_BODY = 2 * 1024 * 1024
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' https://www.youtube.com https://s.ytimg.com",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: https:",
        "media-src 'self' data: blob:",
        "frame-src 'self' blob: https://www.youtube-nocookie.com https://www.youtube.com",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'self'",
    ]
)
SECURITY_HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "SAMEORIGIN", "Content-Security-Policy": CSP}


def _bearer(request: Request) -> str:
    kind, _, raw = request.headers.get("authorization", "").partition(" ")
    if kind.lower() == "bearer" and raw.strip():
        return raw.strip()
    return request.cookies.get(public_demo.COOKIE, "") if public_demo.enabled() else ""


def client_ip(request: Request) -> str:
    if os.environ.get("TRUST_PROXY", "0") == "1":
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else ""


def _scope(app: FastAPI, request: Request) -> tuple[int | None, bool]:
    path = request.url.path
    family = FAMILY_PATH.match(path)
    if family:
        return int(family.group(1)), True
    if path == SIM_LIST_PATH:
        raw = request.query_params.get("family_id", "")
        return (int(raw), True) if PLAIN_ID.fullmatch(raw) else (None, False)
    call = SIM_CALL_PATH.match(path)
    link = LINK_PATH.match(path)
    if not call and not link:
        return None, False
    with app.state.factory() as session:
        if call:
            return session.scalar(select(Call.family_id).where(Call.id == int(call.group(1)))), True
        return session.scalar(select(Member.family_id).where(Member.link_token == link.group(1))), False


def _verdict(app: FastAPI, family_id: int, raw: str, method: str, path: str) -> tuple[int, str] | None:
    with app.state.factory() as session:
        denied = access.verdict(session, family_id, raw, method, path, app.state.clock.now())
        session.commit()
    return denied


class Budget:
    def __init__(self):
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def spend(self, key: str, now: float, per_minute: int = PER_MINUTE, per_day: int = PER_DAY) -> bool:
        seen = self.calls[key]
        while seen and now - seen[0] > DAY:
            seen.popleft()
        if len(self.calls) > MAX_KEYS:
            self.prune(now)
        recent = sum(1 for at in reversed(seen) if now - at <= MINUTE)
        if recent >= per_minute or len(seen) >= per_day:
            return False
        seen.append(now)
        return True

    def prune(self, now: float) -> None:
        for key in [k for k, seen in self.calls.items() if not seen or now - seen[-1] > MINUTE]:
            del self.calls[key]


def _odd_id(request: Request) -> bool:
    segment = ID_SEGMENT.match(request.url.path)
    if segment and not PLAIN_ID.fullmatch(segment.group(1)):
        return True
    family = request.query_params.get("family_id")
    return request.url.path == SIM_LIST_PATH and family is not None and not PLAIN_ID.fullmatch(family)


def _allowed(budget: Budget, request: Request, now: float) -> bool:
    path = request.url.path
    if request.method != "POST":
        return True
    ip = client_ip(request)
    talk = LINK_TALK.match(path)
    if talk:
        token, op = talk.groups()
        return budget.spend(f"ip:{ip}", now, PER_IP_MINUTE, PER_IP_DAY) and budget.spend(f"{token}:{op}", now, PER_TOKEN[op])
    if path == SEED_PATH and public_demo.enabled():
        return budget.spend(f"seed:{ip}", now, SEEDS_PER_DAY, SEEDS_PER_DAY)
    if path == TICK_PATH and public_demo.enabled():
        return budget.spend(f"tick:{ip}", now, TICKS_PER_MINUTE)
    voice = VOICE_PATH.match(path)
    key = voice.group(1) if voice else f"auth:{ip}" if path in AUTH_PATHS else None
    return budget.spend(key, now) if key else True


def _too_big(request: Request) -> bool:
    if request.method not in ("POST", "PUT", "PATCH"):
        return False
    length = request.headers.get("content-length")
    if length is None:
        return "chunked" in request.headers.get("transfer-encoding", "").lower()
    limit = MAX_VOICE_BODY if request.url.path.endswith("/hear") else MAX_BODY
    return not length.isdigit() or int(length) > limit


async def _login_allowed(budget: Budget, request: Request, now: float) -> bool:
    if request.method != "POST" or request.url.path != "/v1/auth/login":
        return True
    try:
        email = json.loads(await request.body()).get("email", "")
    except (ValueError, AttributeError):
        return True
    if not isinstance(email, str) or not email.strip():
        return True
    return budget.spend(f"login:{email.strip().casefold()}", now, LOGIN_PER_MINUTE, LOGIN_PER_DAY)


async def _emergency(request: Request) -> bool:
    talk = LINK_TALK.match(request.url.path)
    if not talk or talk.group(2) != "chat":
        return False
    try:
        text = json.loads(await request.body()).get("text", "")
    except (ValueError, AttributeError):
        return False
    return isinstance(text, str) and "emergency" in safety.detect([text[:500]])


def install(app: FastAPI, demo: bool) -> None:
    budget = Budget()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if (DEMO_ONLY.match(path) and not demo) or _odd_id(request):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        if _too_big(request):
            return JSONResponse({"detail": "That is too large to send."}, status_code=413)
        now = time.monotonic()
        raw = _bearer(request)
        family_id, guarded = await run_in_threadpool(_scope, app, request)
        if family_id is not None and guarded:
            denied = await run_in_threadpool(_verdict, app, family_id, raw, request.method, path)
            if denied:
                if not budget.spend(f"denied:{client_ip(request)}", now, DENIED_PER_MINUTE):
                    return JSONResponse({"detail": "rate_limited"}, status_code=429)
                return JSONResponse({"detail": denied[1]}, status_code=denied[0])
        if not (_allowed(budget, request, now) and await _login_allowed(budget, request, now)) and not await _emergency(request):
            return JSONResponse({"detail": "rate_limited"}, status_code=429)
        caller = access.CALLER.set(access.Caller(raw, request.method, path, app.state.clock.now(), family_id if guarded else None))
        scope = for_family(family_id)
        try:
            response = await call_next(request)
        finally:
            access.CALLER.reset(caller)
            reset_family(scope)
        response.headers.update(SECURITY_HEADERS)
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response
