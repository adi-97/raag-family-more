import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent
from app.services.agent import NullPlanner, ToolCall


class FakePlanner:
    def __init__(self, call=None):
        self.call, self.seen = call, []

    def plan(self, system, text, tools):
        self.seen.append(tools)
        return self.call


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c
    agent.set_planner(NullPlanner())


@pytest.fixture
def fam(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    return client.post("/v1/demo/seed").json()["id"]


def members(client, fam):
    return client.get(f"/v1/families/{fam}/dashboard").json()["members"]


def budget_alerts(client, fam):
    return [a for a in client.get(f"/v1/families/{fam}/dashboard").json()["alerts"] if a["kind"] == "budget"]


def by_category(client, fam):
    return {r["category"]: r for r in client.get(f"/v1/families/{fam}/budgets").json()["items"]}


def test_budgets_show_spent_and_left_for_the_month(client, fam):
    rows = by_category(client, fam)
    assert set(rows) == {"all", "groceries", "medicine"}
    groceries = rows["groceries"]
    assert groceries["budget_paise"] == 80_000
    assert groceries["spent_paise"] == 72_000
    assert groceries["left_paise"] == 8_000
    assert groceries["state"] == "near"
    assert rows["all"]["spent_paise"] >= rows["groceries"]["spent_paise"] + rows["medicine"]["spent_paise"]


def test_a_budget_is_set_changed_and_cleared(client, fam):
    assert client.put(f"/v1/families/{fam}/budgets/transport", json={"monthly_paise": 50_000}).status_code == 200
    assert by_category(client, fam)["transport"]["budget_paise"] == 50_000
    client.put(f"/v1/families/{fam}/budgets/transport", json={"monthly_paise": 0})
    assert "transport" not in by_category(client, fam)


def test_a_bad_budget_is_refused_plainly(client, fam):
    r = client.put(f"/v1/families/{fam}/budgets/holidays", json={"monthly_paise": 100})
    assert r.status_code == 422 and r.json()["detail"] == "Pick a category from the list."
    assert client.put(f"/v1/families/{fam}/budgets/food", json={"monthly_paise": -5}).status_code == 422


def test_going_over_a_budget_alerts_the_family_once(client, fam):
    amma = next(m for m in members(client, fam) if m["role"] == "elder")
    me = next(m for m in members(client, fam) if m["role"] == "me")
    for _ in range(2):
        client.post(f"/v1/families/{fam}/expenses", json={"member_id": me["id"], "amount_paise": 10_000, "category": "Groceries"})
    over = [a for a in budget_alerts(client, fam) if a["level"] == "action"]
    assert len(over) == 1
    assert "Grocery spending" in over[0]["text"] and "₹800" in over[0]["text"]
    assert over[0]["member_id"] == amma["id"]
    assert by_category(client, fam)["groceries"]["state"] == "over"


def test_medicines_spelled_either_way_count_together(client, fam):
    me = next(m for m in members(client, fam) if m["role"] == "me")
    before = by_category(client, fam)["medicine"]["spent_paise"]
    client.post(f"/v1/families/{fam}/expenses", json={"member_id": me["id"], "amount_paise": 5_000, "category": "medicines"})
    assert by_category(client, fam)["medicine"]["spent_paise"] == before + 5_000


def chat(client, fam, text):
    token = next(m["link_token"] for m in members(client, fam) if m["role"] == "elder")
    return client.post(f"/v1/link/{token}/chat", json={"text": text, "language": "ta-IN"}).json()


def test_amma_asks_sneham_what_is_left_and_code_gives_the_numbers(client, fam):
    agent.set_planner(FakePlanner(ToolCall("money_left", {"category": "groceries", "her_words": "மளிகைக்கு எவ்வளவு"})))
    r = chat(client, fam, "இந்த மாசம் மளிகைக்கு எவ்வளவு மீதி இருக்கு?")
    assert r["budget"] == {"category": "groceries", "state": "near"}
    assert "₹720" in r["reply"] and "₹80" in r["reply"] and "₹800" in r["reply"]
    assert "மளிகை" in r["reply"]


def test_money_left_needs_her_own_words(client, fam):
    agent.set_planner(FakePlanner(ToolCall("money_left", {"category": "all", "her_words": "how much money is left"})))
    assert "budget" not in chat(client, fam, "வணக்கம்")


def test_the_budget_tool_is_offered_only_when_a_budget_exists(client, fam):
    planner = FakePlanner(ToolCall("reply", {"text": "சரி"}))
    agent.set_planner(planner)
    chat(client, fam, "எவ்வளவு செலவு ஆச்சு?")
    assert "money_left" in {t["function"]["name"] for t in planner.seen[-1]}
    for category in ("all", "groceries", "medicine"):
        client.put(f"/v1/families/{fam}/budgets/{category}", json={"monthly_paise": 0})
    chat(client, fam, "எவ்வளவு செலவு ஆச்சு?")
    assert "money_left" not in {t["function"]["name"] for t in planner.seen[-1]}
