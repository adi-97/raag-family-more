import importlib

from fastapi import APIRouter

FEATURE_MODULES = [
    "app.calls.reminder_calls",
    "app.services.safety",
    "app.services.check_in",
    "app.services.consent",
    "app.services.orders",
    "app.services.closeness",
    "app.services.away",
    "app.services.video",
    "app.services.joys",
    "app.services.favourites",
    "app.services.intake",
    "app.services.agent",
    "app.services.app_links",
    "app.services.kids",
    "app.services.kids_corner",
    "app.services.medical",
    "app.services.bills",
    "app.services.prefs",
    "app.services.refills",
    "app.services.todos",
    "app.services.greetings",
    "app.services.rota",
    "app.services.summary",
    "app.services.resources",
    "app.services.app_call",
    "app.services.play",
    "app.services.documents",
    "app.services.questions",
    "app.services.pets",
    "app.services.public_demo",
    "app.services.push",
    "app.services.budgets",
]

ROUTER_MODULES = [
    "app.api.care",
    "app.api.budgets",
    "app.api.orders",
    "app.api.closeness",
    "app.api.medical",
    "app.api.bills",
    "app.api.calendar",
    "app.api.photos",
    "app.api.voice",
    "app.api.app_links",
    "app.api.joys",
    "app.api.hear",
    "app.api.favourites",
    "app.api.today",
    "app.api.users",
    "app.api.intake",
    "app.api.activity",
    "app.api.kids",
    "app.api.rota",
    "app.api.greetings",
    "app.api.ring",
    "app.api.setup_talk",
    "app.api.play",
    "app.api.documents",
    "app.api.questions",
    "app.api.elder_page",
    "app.api.pets",
    "app.api.push",
    "app.api.video",
    "app.api.greet",
    "app.api.due_now",
    "app.api.sign_in_ids",
    "app.api.need_text",
]

_loaded: list = []


def load() -> None:
    if _loaded:
        return
    for name in FEATURE_MODULES:
        module = importlib.import_module(name)
        module.register()
        _loaded.append(module)


def routers() -> list[APIRouter]:
    load()
    return [importlib.import_module(name).router for name in ROUTER_MODULES]
