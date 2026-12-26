from app.services.dashboard import register_section

HELPLINES = [
    {"id": "elderline", "name": "Elderline", "number": "14567", "site": None, "about": "National helpline for senior citizens: loneliness, abuse, guidance"},
    {"id": "cyber", "name": "National Cybercrime Helpline", "number": "1930", "site": "cybercrime.gov.in", "about": "If money was lost to a scam, call at once and file a complaint"},
    {"id": "chakshu", "name": "Chakshu on Sanchar Saathi", "number": None, "site": "sancharsaathi.gov.in", "about": "Report suspected fraud calls and messages"},
    {"id": "emergency", "name": "Emergency", "number": "112", "site": None, "about": "Police, ambulance, fire"},
]

BY_ID = {h["id"]: h for h in HELPLINES}
ALERT_RESOURCE = {"scam": "cyber", "low_mood": "elderline", "emergency": "emergency"}


def resource_for(kind: str) -> dict | None:
    return BY_ID.get(ALERT_RESOURCE.get(kind, ""))


def section(session, family_id, now) -> list[dict]:
    return HELPLINES


def register() -> None:
    register_section("resources", section)
