import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent
from app.services.agent import NullPlanner, ToolCall
from tests.test_agent import FakePlanner


@pytest.fixture
def env(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
        yield client, fam, members
    agent.set_planner(NullPlanner())


def test_defaults_come_from_the_json_file(env):
    client, fam, _ = env
    body = client.get(f"/v1/families/{fam}/settings").json()
    assert body["assistant_name"] == "Sneham"
    assert body["themes"] == {"family": "castle", "elder": "calm", "kids": "space"}
    assert "Meemaw" in body["nickname_suggestions"]
    assert client.get(f"/v1/families/{fam}/dashboard").json()["settings"] == body


def test_a_family_can_rename_everything(env):
    client, fam, members = env
    elder = members["Kamala"]
    body = client.put(
        f"/v1/families/{fam}/settings",
        json={"assistant_name": "  Kanmani ", "hub_title": "Iyer family", "themes": {"elder": "sunrise"}, "elders": {str(elder["id"]): {"grandkids_call": "Meemaw"}}},
    ).json()
    assert (body["assistant_name"], body["hub_title"], body["themes"]["elder"], body["themes"]["family"]) == ("Kanmani", "Iyer family", "sunrise", "castle")
    link = client.get(f"/v1/link/{elder['link_token']}").json()
    assert link["assistant"] == "Kanmani" and link["themes"]["elder"] == "sunrise"
    kid = client.get(f"/v1/families/{fam}/kids/{members['Arjun']['id']}").json()
    assert kid["grandparent"]["word"] == "Meemaw"


def test_bad_settings_are_refused(env):
    client, fam, members = env
    assert client.put(f"/v1/families/{fam}/settings", json={"themes": {"family": "disco"}}).status_code == 422
    assert client.put(f"/v1/families/{fam}/settings", json={"assistant_name": "x" * 40}).status_code == 422
    assert client.put(f"/v1/families/{fam}/settings", json={"elders": {str(members["Priya"]["id"]): {"grandkids_call": "Meemaw"}}}).status_code == 422


def test_the_assistant_uses_the_family_names(env):
    client, fam, members = env
    client.put(f"/v1/families/{fam}/settings", json={"assistant_name": "Kanmani"})
    client.patch(f"/v1/families/{fam}/members/{members['Kamala']['id']}", json={"form_of_address": "Meemaw"})
    planner = FakePlanner(ToolCall("answer", {"text": "Open Medical records."}))
    agent.set_planner(planner)
    client.post(f"/v1/families/{fam}/members/{members['Priya']['id']}/assist", json={"text": "where are her medicines?", "language": "en-IN"})
    system, _, tools = planner.seen[0]
    assert "You are Kanmani" in system and "Meemaw's health profile" in system and "Amma" not in system
    assert "Meemaw's care" in next(t["function"]["description"] for t in tools if t["function"]["name"] == "record_update")
    token = members["Kamala"]["link_token"]
    client.post(f"/v1/link/{token}/chat", json={"text": "hello", "language": "en-IN"})
    assert "You are Kanmani" in planner.seen[-1][0]
