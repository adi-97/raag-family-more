from app.alerts import create_alert
from app.services import dashboard
from tests.conftest import ist


def build(session, fam):
    return dashboard.build(session, fam["family"].id, ist(2026, 12, 25, 10))


def test_dashboard_lists_helplines(session, family):
    data = build(session, family)
    text = str(data["resources"])
    for needle in ("14567", "1930", "cybercrime.gov.in", "sancharsaathi.gov.in", "112"):
        assert needle in text


def test_alerts_carry_matching_resource(session, family):
    for kind in ("low_mood", "scam", "emergency", "other"):
        create_alert(session, family["family"].id, family["amma"].id, "action", kind, "x", f"k:{kind}")
    by_kind = {a["kind"]: a["resource"] for a in build(session, family)["alerts"]}
    assert by_kind["low_mood"]["number"] == "14567"
    assert by_kind["scam"]["number"] == "1930"
    assert by_kind["emergency"]["number"] == "112"
    assert by_kind["other"] is None
