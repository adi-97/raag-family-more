import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import translation, weather


class Fake:
    def translate(self, text, source, target):
        return f"[{target}] {text}"


@pytest.fixture
def home(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        members = c.get(f"/v1/families/{fam}/dashboard").json()["members"]
        elder = next(m for m in members if m["role"] == "elder")
        me = next(m for m in members if m["role"] == "me")
        token = elder["link_token"]
        yield c, fam, elder, me, token


def test_demo_amma_has_a_to_do_list(home):
    c, fam, elder, me, token = home
    rows = c.get(f"/v1/link/{token}/todos").json()
    assert len(rows) == 3 and not any(r["done"] for r in rows)
    assert len(c.get(f"/v1/families/{fam}/dashboard").json()["todos"]) == 3


def test_she_adds_ticks_and_the_tick_lasts_the_day(home):
    c, fam, elder, me, token = home
    row = c.post(f"/v1/link/{token}/todos", json={"text": "  buy   flowers "}).json()
    assert row["text"] == "buy flowers"
    assert c.post(f"/v1/link/{token}/todos/{row['id']}/done", json={"done": True}).json()["done"]
    assert any(r["id"] == row["id"] and r["done"] for r in c.get(f"/v1/link/{token}/todos").json())
    c.post("/v1/clock", json={"at": "2026-12-26T08:00:00+05:30"})
    assert all(r["id"] != row["id"] for r in c.get(f"/v1/link/{token}/todos").json())


def test_family_item_is_translated_for_her(home, monkeypatch):
    c, fam, elder, me, token = home
    monkeypatch.setattr(translation, "_translator", Fake())
    row = c.post(f"/v1/families/{fam}/members/{elder['id']}/todos", json={"text": "Doctor at 5", "added_by_id": me["id"]}).json()
    assert row["text"] == "[ta-IN] Doctor at 5" and row["original_text"] == "Doctor at 5"


def test_only_the_grandparent_has_a_list_and_others_cannot_tick_hers(home):
    c, fam, elder, me, token = home
    assert c.post(f"/v1/families/{fam}/members/{me['id']}/todos", json={"text": "x"}).status_code == 422
    other = c.post(f"/v1/families/{fam}/members/{elder['id']}/todos", json={"text": "y"}).json()
    assert c.delete(f"/v1/link/{token}/todos/{other['id']}").status_code == 204
    assert c.delete(f"/v1/link/{token}/todos/{other['id']}").status_code == 404


def test_weather_is_summarised_in_code():
    body = {
        "current": {"temperature_2m": 31.6, "weather_code": 61},
        "daily": {"temperature_2m_max": [36.2], "temperature_2m_min": [26.4], "precipitation_probability_max": [70]},
    }
    out = weather.summarise(body, "Chennai")
    assert (out["kind"], out["icon"], out["now_c"], out["high_c"], out["low_c"]) == ("rain", "🌧️", 32, 36, 26)
    assert out["umbrella"] and out["hot"]
    assert weather.kind_of(0) == ("clear", "☀️") and weather.kind_of(1234) == ("cloudy", "☁️")


def test_weather_uses_her_city_and_is_off_in_tests(home, monkeypatch):
    c, fam, elder, me, token = home
    asked = []
    monkeypatch.setenv("WEATHER_FEED", "1")
    monkeypatch.setattr(weather, "_download", lambda city: asked.append(city) or {"place": city})
    weather._cache.clear()
    assert c.get(f"/v1/link/{token}/weather").json()["weather"] == {"place": "Chennai"}
    c.put(f"/v1/families/{fam}/settings", json={"elders": {str(elder["id"]): {"city": "Madurai"}}})
    assert c.get(f"/v1/families/{fam}/members/{elder['id']}/weather").json()["weather"] == {"place": "Madurai"}
    assert asked == ["Chennai", "Madurai"]


def test_family_item_in_english_is_translated_even_if_the_sender_usually_speaks_tamil(home, monkeypatch):
    c, fam, elder, me, token = home
    monkeypatch.setattr(translation, "_translator", Fake())
    c.patch(f"/v1/families/{fam}/members/{me['id']}", json={"language": "ta-IN"})
    row = c.post(f"/v1/families/{fam}/members/{elder['id']}/todos", json={"text": "Doctor at 5", "added_by_id": me["id"]}).json()
    assert row["text"] == "[ta-IN] Doctor at 5"
    same = c.post(f"/v1/families/{fam}/members/{elder['id']}/todos", json={"text": "பால் வாங்க", "added_by_id": me["id"]}).json()
    assert same["text"] == "பால் வாங்க"


def test_written_in_reads_the_script():
    from app.languages import written_in
    assert written_in("Doctor at 5", "ta-IN") == "en-IN"
    assert written_in("பால் வாங்க 2", "en-IN") == "ta-IN"
    assert written_in("दूध लाना", "mr-IN") == "mr-IN"
    assert written_in("दूध लाना", "en-IN") == "hi-IN"
    assert written_in("1234 ?!", "kn-IN") == "kn-IN"


def test_a_leaked_schema_from_translate_is_unwrapped():
    from app.sarvam import unwrap_translation
    leak = "{'description': 'The translation assuming the subject is female.', 'title': 'Female', 'type': 'string', 'enum': ['ଏକ ଭଏସ୍ ମେସେଜ୍ ପଠାନ୍ତୁ']}"
    assert unwrap_translation(leak) == "ଏକ ଭଏସ୍ ମେସେଜ୍ ପଠାନ୍ତୁ"
    assert unwrap_translation("plain") == "plain" and unwrap_translation("{junk") is None
