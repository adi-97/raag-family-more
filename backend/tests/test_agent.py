import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent
from app.services.agent import NullPlanner, ToolCall, parse_call


class FakePlanner:
    def __init__(self, call=None, error=False):
        self.call, self.error, self.seen = call, error, []

    def plan(self, system, text, tools):
        self.seen.append((system, text, tools))
        if self.error:
            raise TimeoutError
        return self.call


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c
    agent.set_planner(NullPlanner())


@pytest.fixture
def home(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    token = next(m["link_token"] for m in members if m["role"] == "elder")
    ids = {m["name"]: m["id"] for m in members}
    say = lambda text, language="ta-IN": client.post(f"/v1/link/{token}/chat", json={"text": text, "language": language}).json()
    return say, ids


def use(call=None, error=False):
    planner = FakePlanner(call, error)
    agent.set_planner(planner)
    return planner


def test_agent_calls_the_family_member_it_picks(home):
    say, ids = home
    planner = use(ToolCall("call_family", {"member_id": ids["Priya"]}))
    r = say("என் மகளிடம் பேசணும்")
    assert r["action"]["call"] == ids["Priya"]
    assert r["action"]["tel"].startswith("tel:")
    system, text, tools = planner.seen[0]
    assert "Priya" in system and text == "என் மகளிடம் பேசணும்"
    allowed = next(t for t in tools if t["function"]["name"] == "call_family")["function"]["parameters"]["properties"]["member_id"]["enum"]
    assert ids["Arjun"] not in allowed and ids["Kavya"] not in allowed


def test_agent_cannot_call_someone_outside_her_contacts(home):
    say, ids = home
    use(ToolCall("call_family", {"member_id": ids["Arjun"]}))
    r = say("யாரையாவது கூப்பிடு")
    assert "action" not in r
    assert r["choices"]


def test_agent_starts_an_activity(home):
    say, _ = home
    use(ToolCall("start_activity", {"kind": "riddle"}))
    assert say("எனக்கு போர் அடிக்குது")["joy"] == {"activity": "riddle", "open": True}


def test_agent_reply_is_trimmed_and_unknown_tools_are_ignored(home):
    say, _ = home
    use(ToolCall("reply", {"text": "வணக்கம் அம்மா! " * 40}))
    assert len(say("எப்படி இருக்கீங்க")["reply"]) == agent.REPLY_LIMIT
    use(ToolCall("book_taxi", {}))
    assert "choices" in say("டாக்ஸி புக் பண்ணு")


def test_rules_run_before_the_agent_and_errors_fall_back(home):
    say, ids = home
    use(error=True)
    assert "choices" in say("ஏதாவது சொல்லு")
    planner = use(ToolCall("reply", {"text": "unused"}))
    assert say("call Priya", "en-IN")["action"]["call"] == ids["Priya"]
    assert say("tell me a riddle", "en-IN")["joy"]["activity"] == "riddle"
    assert planner.seen == []


@pytest.mark.parametrize("name,arguments,expected", [
    ("reply", '{"text": "hi"}', ToolCall("reply", {"text": "hi"})),
    ("reply", "not json", None),
    ("reply", "[1]", None),
    (None, "{}", None),
])
def test_parse_call(name, arguments, expected):
    assert parse_call(name, arguments) == expected
