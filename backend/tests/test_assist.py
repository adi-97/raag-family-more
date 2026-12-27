import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent, intake
from app.services.agent import NullPlanner, ToolCall
from tests.test_agent import FakePlanner


@pytest.fixture
def env(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    intake.set_extractor(intake.NullExtractor())
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
        ask = lambda name, text, screen="today": client.post(
            f"/v1/families/{fam}/members/{members[name]['id']}/assist", json={"text": text, "screen": screen, "language": "en-IN"}
        )
        yield ask, fam, members
    agent.set_planner(NullPlanner())


def test_help_answers_come_from_the_model(env):
    ask, _, _ = env
    planner = FakePlanner(ToolCall("answer", {"text": "Open Reminders and press Add reminder."}))
    agent.set_planner(planner)
    body = ask("Priya", "how do I add a reminder?", "bills").json()
    assert body["reply"] == "Open Reminders and press Add reminder."
    system, text, tools = planner.seen[0]
    assert "bills screen" in system and {t["function"]["name"] for t in tools} == {"answer", "open_screen", "record_update"}
    assert "work_slip" in body


def test_open_screen_only_goes_to_a_real_screen(env):
    ask, _, _ = env
    agent.set_planner(FakePlanner(ToolCall("open_screen", {"screen": "medicines", "reply": "Opening medicines."})))
    assert ask("Priya", "show Amma's medicines").json()["open"] == "medicines"
    agent.set_planner(FakePlanner(ToolCall("open_screen", {"screen": "settings/admin", "reply": "Opening."})))
    assert ask("Priya", "open the admin panel").json().get("open") != "settings/admin"


def test_an_update_is_saved_through_intake(env):
    ask, _, _ = env
    agent.set_planner(FakePlanner(ToolCall("record_update", {"her_words": "spent 240 on Amma's tablets"})))
    body = ask("Priya", "I spent 240 on Amma's tablets").json()
    assert body["open"] == "activity"
    assert any(d["kind"] == "expense" and d["verdict"] != "dropped" for d in body["decisions"])


def test_updates_are_saved_without_the_model(env):
    ask, _, _ = env
    body = ask("Priya", "I spent 175 on milk").json()
    assert any(d["kind"] == "expense" for d in body["decisions"])


def test_children_cannot_use_the_helper(env):
    ask, _, _ = env
    assert ask("Arjun", "hello").status_code == 422


def test_the_helper_knows_every_tab_the_app_has():
    import re
    from pathlib import Path
    from app.services.assist import SCREENS
    web = Path(__file__).resolve().parents[2] / "web" / "js" / "family"
    ids = {m.group(1) for f in web.glob("*.js") for m in re.finditer(r'^  id: "(\w+)",', f.read_text(encoding="utf-8"), re.M)}
    assert ids == set(SCREENS)
