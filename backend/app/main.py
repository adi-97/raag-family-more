import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DataError

from app import features, sarvam
from app.api import families, guard, link, sim, system
from app.db import init_db, make_engine, make_session_factory
from app.providers import RoutingProvider
from app.worker import Clock, start_background

WEB_DIR = Path(__file__).resolve().parents[2] / "web"
ROUTERS = [system.router, families.router, link.router]
DEMO_ROUTERS = [system.demo_router, sim.router]


CACHE_RULES = (("/fonts/", "public, max-age=31536000, immutable"), ("/img/", "public, max-age=86400"))


class RevalidatedStatic(StaticFiles):
    def file_response(self, full_path, *args, **kwargs):
        response = super().file_response(full_path, *args, **kwargs)
        where = str(full_path).replace("\\", "/")
        response.headers["Cache-Control"] = next((rule for part, rule in CACHE_RULES if part in where), "no-cache")
        return response


def _page(name: str) -> FileResponse:
    return FileResponse(WEB_DIR / name, headers={"Cache-Control": "no-cache"})


def _mount_web(app: FastAPI) -> None:
    if not WEB_DIR.exists():
        return
    app.mount("/static", RevalidatedStatic(directory=WEB_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return _page("index.html")

    @app.get("/elder", include_in_schema=False)
    def elder_page():
        return _page("elder.html")

    @app.get("/link/{token}", include_in_schema=False)
    def link_page(token: str):
        return _page("elder.html")

    @app.get("/login", include_in_schema=False)
    @app.get("/login/{who}", include_in_schema=False)
    def login_page(who: str | None = None):
        return _page("login.html")

    @app.get("/kid/{token}", include_in_schema=False)
    def kid_page(token: str):
        return _page("kid.html")

    @app.get("/sw.js", include_in_schema=False)
    def service_worker():
        return FileResponse(WEB_DIR / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @app.get("/games", include_in_schema=False)
    def games_page():
        return _page("games.html")

    @app.get("/family", include_in_schema=False)
    @app.get("/family/{section}", include_in_schema=False)
    def family_app(section: str | None = None):
        return _page("family.html")


def create_app(database_url: str | None = None, run_worker: bool | None = None) -> FastAPI:
    features.load()
    sarvam.configure()
    db_engine = make_engine(database_url)
    init_db(db_engine)
    factory = make_session_factory(db_engine)
    clock, provider = Clock(), RoutingProvider()
    if run_worker is None:
        run_worker = os.environ.get("RUN_WORKER", "1") == "1"
    demo_mode = os.environ.get("DEMO_MODE", "0") == "1"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = start_background(factory, clock, provider) if run_worker else None
        yield
        if stop:
            stop.set()

    docs = {} if demo_mode else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title="Family care backend", lifespan=lifespan, **docs)
    app.state.factory, app.state.clock, app.state.provider = factory, clock, provider
    app.state.demo = demo_mode
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    guard.install(app, demo_mode)

    @app.middleware("http")
    async def refuse_oversized_numbers(request, call_next):
        try:
            return await call_next(request)
        except (OverflowError, DataError):
            return JSONResponse({"detail": "that number is too large"}, status_code=422)

    for router in [*ROUTERS, *(DEMO_ROUTERS if demo_mode else []), *features.routers()]:
        app.include_router(router)
    _mount_web(app)
    return app
