import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import todos, weather


@pytest.fixture
def home(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'edges.db'}", run_worker=False)
    with TestClient(app) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
        elder = next(m for m in members if m["role"] == "elder")
        me = next(m for m in members if m["role"] == "me")
        yield c, fam, elder, me, elder["link_token"]


def test_blank_to_do_is_refused(home):
    c, fam, elder, me, token = home
    assert c.post(f"/v1/link/{token}/todos", json={"text": "   "}).status_code == 422
    assert c.post(f"/v1/link/{token}/todos", json={"text": ""}).status_code == 422


def test_secrets_are_masked_before_a_to_do_is_saved(home):
    c, fam, elder, me, token = home
    row = c.post(f"/v1/link/{token}/todos", json={"text": "OTP is 482913 tell bank"}).json()
    assert "482913" not in row["text"] and "482913" not in row["original_text"]


def test_open_list_is_capped(home):
    c, fam, elder, me, token = home
    open_now = len(c.get(f"/v1/link/{token}/todos").json())
    for i in range(todos.MAX_OPEN - open_now):
        assert c.post(f"/v1/link/{token}/todos", json={"text": f"item {i}"}).status_code == 201
    assert c.post(f"/v1/link/{token}/todos", json={"text": "one too many"}).status_code == 422


def test_unticking_brings_an_item_back(home):
    c, fam, elder, me, token = home
    row = c.post(f"/v1/link/{token}/todos", json={"text": "water plants"}).json()
    c.post(f"/v1/link/{token}/todos/{row['id']}/done", json={"done": True})
    back = c.post(f"/v1/families/{fam}/todos/{row['id']}/done", json={"done": False}).json()
    assert back["done"] is False and back["done_at"] is None


def test_another_familys_to_do_cannot_be_touched(home):
    c, fam, elder, me, token = home
    row = c.post(f"/v1/link/{token}/todos", json={"text": "mine"}).json()
    other = c.post("/v1/demo/seed").json()["id"]
    assert other != fam
    assert c.post(f"/v1/families/{other}/todos/{row['id']}/done", json={"done": True}).status_code == 404
    assert c.delete(f"/v1/families/{other}/todos/{row['id']}").status_code == 404
    assert c.get(f"/v1/link/{token}/todos").json()[-1]["done"] is False


def test_added_by_must_be_in_the_same_family(home):
    c, fam, elder, me, token = home
    other = c.post("/v1/demo/seed").json()["id"]
    stranger = next(m for m in c.get(f"/v1/families/{other}/dashboard").json()["members"] if m["role"] == "me")
    r = c.post(f"/v1/families/{fam}/members/{elder['id']}/todos", json={"text": "x", "added_by_id": stranger["id"]})
    assert r.status_code == 404


def test_bad_link_token_is_404(home):
    c, *_ = home
    assert c.get("/v1/link/not-a-token/todos").status_code == 404
    assert c.get("/v1/link/not-a-token/weather").status_code == 404


BODY = {
    "current": {"temperature_2m": 29.4, "weather_code": 3},
    "daily": {"temperature_2m_max": [33.2], "temperature_2m_min": [25.1], "precipitation_probability_max": [10]},
}


@pytest.fixture
def online(monkeypatch):
    monkeypatch.setenv("WEATHER_FEED", "1")
    monkeypatch.setattr(weather, "_places", {})
    monkeypatch.setattr(weather, "_cache", {})
    calls = []

    def fake_get(url):
        calls.append(url)
        if "geocoding" in url:
            return {"results": [{"latitude": 13.08, "longitude": 80.27, "name": "Chennai"}]} if "Chennai" in url else {}
        return BODY

    monkeypatch.setattr(weather, "_get", fake_get)
    return calls


def test_weather_is_cached_between_requests(online):
    first = weather.weather("Chennai")
    second = weather.weather("chennai")
    assert first == second and first["kind"] == "cloudy" and first["umbrella"] is False
    assert len([u for u in online if "forecast" in u]) == 1


def test_unknown_town_gives_no_weather_and_is_not_looked_up_again(online):
    assert weather.weather("Nowhereville") is None
    assert weather.weather("Nowhereville") is None
    assert len([u for u in online if "geocoding" in u]) == 1


def test_outage_serves_the_last_good_weather(online, monkeypatch):
    good = weather.weather("Chennai")
    monkeypatch.setattr(weather, "FRESH_SECONDS", -1)
    monkeypatch.setattr(weather, "_get", lambda url: (_ for _ in ()).throw(OSError("offline")))
    assert weather.weather("Chennai") == good


def test_missing_forecast_numbers_do_not_crash(online, monkeypatch):
    broken = {"current": {"temperature_2m": None, "weather_code": 3}, "daily": {"temperature_2m_max": [None], "temperature_2m_min": [None]}}
    monkeypatch.setattr(weather, "_get", lambda url: {"results": [{"latitude": 1, "longitude": 2, "name": "Chennai"}]} if "geocoding" in url else broken)
    assert weather.weather("Chennai") is None


def test_blank_town_and_switched_off_feed_give_nothing(online, monkeypatch):
    assert weather.weather("   ") is None
    monkeypatch.setenv("WEATHER_FEED", "0")
    assert weather.weather("Chennai") is None
    assert online == []
