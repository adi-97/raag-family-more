import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent, intake
from app.services.agent import NullPlanner, ToolCall


class FakePlanner:
    def __init__(self, call=None):
        self.call, self.seen = call, []

    def plan(self, system, text, tools):
        self.seen.append(tools)
        return self.call


class FakeExtractor:
    def __init__(self, result):
        self.result = result

    def extract(self, system, text, tools):
        return self.result


@pytest.fixture
def env(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as client:
        client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
        fam = client.post("/v1/demo/seed").json()["id"]
        members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
        token = next(m["link_token"] for m in members.values() if m["role"] == "elder")
        chat = lambda text: client.post(f"/v1/link/{token}/chat", json={"text": text, "language": "ta-IN"}).json()
        yield client, fam, members, chat
    agent.set_planner(NullPlanner())
    intake.set_extractor(intake.NullExtractor())


def names(tools):
    return {t["function"]["name"]: t for t in tools}


def test_she_can_message_someone_who_has_no_phone_and_hears_why_a_call_cannot_go(env):
    client, fam, members, chat = env
    priya = members["Priya"]["id"]
    assert client.patch(f"/v1/families/{fam}/members/{priya}", json={"phone": None}).status_code == 200
    planner = FakePlanner(ToolCall("tell_family", {"member_id": priya, "message": "காய்கறி வாங்கிட்டு வா", "reply": "சொல்லிட்டேன்", "her_words": "காய்கறி வாங்கிட்டு வர சொல்லு"}))
    agent.set_planner(planner)
    r = chat("Priya கிட்ட காய்கறி வாங்கிட்டு வர சொல்லு")
    assert r["told"]["member_id"] == priya
    tools = names(planner.seen[-1])
    assert priya in tools["tell_family"]["function"]["parameters"]["properties"]["member_id"]["enum"]
    agent.set_planner(FakePlanner(ToolCall("call_family", {"member_id": priya, "her_words": "Priya-க்கு போன் பண்ணு"})))
    r = chat("Priya-க்கு போன் பண்ணு")
    assert "action" not in r and r["no_phone"] == priya and "போன் நம்பர்" in r["reply"]


def test_a_request_to_the_family_is_not_hidden_on_the_models_guess(env):
    client, fam, members, chat = env
    need = intake.Proposal("need", {"text": "bring vegetables tomorrow"})
    intake.set_extractor(FakeExtractor(intake.ExtractionResult([need], {"need"})))
    chat("என் மகன் கிட்ட நாளைக்கு காய்கறி வாங்கிட்டு வர சொல்லு")
    held = lambda: [e for e in client.get(f"/v1/families/{fam}/activity").json() if e["kind"] == "intake" and "held back" in e["text"]]
    assert not held()
    intake.set_extractor(FakeExtractor(intake.ExtractionResult([need], {"need"})))
    chat("யார் கிட்டயும் சொல்லாதீங்க, எனக்கு காய்கறி வேணும்")
    assert held()


def test_saying_what_she_spent_is_not_a_budget_question(env):
    client, fam, members, chat = env
    agent.set_planner(FakePlanner(ToolCall("money_left", {"category": "groceries", "her_words": "60 ரூபாய் செலவு பண்ணேன்"})))
    assert "budget" not in chat("இன்னைக்கு பால் வாங்க 60 ரூபாய் செலவு பண்ணேன்")


def test_a_budget_question_finds_the_only_budget_and_milk_counts_as_groceries(env):
    client, fam, members, chat = env
    for category in ("all", "medicine"):
        client.put(f"/v1/families/{fam}/budgets/{category}", json={"monthly_paise": 0})
    client.post(f"/v1/families/{fam}/expenses", json={"member_id": members["Priya"]["id"], "amount_paise": 3_000, "category": "milk"})
    planner = FakePlanner(ToolCall("money_left", {"category": "food", "her_words": "எவ்வளவு மீதி"}))
    agent.set_planner(planner)
    r = chat("இந்த மாசம் எவ்வளவு மீதி இருக்கு?")
    assert r["budget"]["category"] == "groceries"
    assert "₹750" in r["reply"]
    assert names(planner.seen[-1])["money_left"]["function"]["parameters"]["properties"]["category"]["enum"] == ["groceries"]


def test_ask_sneham_replies_carry_no_hidden_characters(env):
    client, fam, members, _ = env
    agent.set_planner(FakePlanner(ToolCall("answer", {"text": "Go to \x1eUsers & access\x1e now."})))
    reply = client.post(f"/v1/families/{fam}/members/{members['Priya']['id']}/assist", json={"text": "how?", "screen": "today", "language": "en-IN"}).json()["reply"]
    assert reply == "Go to Users & access now."


def test_bill_insights_speak_the_screen_language_and_titles_say_bill_once(env):
    client, fam, members, _ = env
    items = client.get(f"/v1/families/{fam}/bills/insights?language=ta-IN").json()["items"]
    assert items and all(not i["spoken"].isascii() for i in items)
    home = members["Kamala"]["id"] if "Kamala" in members else next(m["id"] for m in members.values() if m["role"] == "elder")
    client.post(f"/v1/families/{fam}/bills", json={"name": "Water bill", "kind": "water", "next_due": "2027-01-05", "home_member_id": home, "payer_id": members["Priya"]["id"]})
    titles = [r["title"] for r in client.get(f"/v1/families/{fam}/reminders").json()]
    assert "Water bill due" in titles and "Water bill bill due" not in titles


def test_she_can_open_youtube_or_whatsapp(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("open_app", {"app": "youtube", "her_words": "யூடியூப் திற"})))
    r = chat("யூடியூப் திற")
    assert r["link"] == {"url": "https://www.youtube.com/", "label": "YouTube"} and "YouTube" in r["reply"]
    agent.set_planner(FakePlanner(ToolCall("open_app", {"app": "netflix", "her_words": "திற"})))
    assert "link" not in chat("நெட்ஃபிளிக்ஸ் திற")


def test_a_phone_call_request_never_becomes_a_video_call(env):
    _, _, members, chat = env
    agent.set_planner(FakePlanner(ToolCall("ask_video_call", {"her_words": "போன் பண்ணு"})))
    assert "video" not in chat("என் மகனுக்கு போன் பண்ணு")
    agent.set_planner(FakePlanner(ToolCall("ask_video_call", {"her_words": "வீடியோல பாக்கணும்"})))
    assert chat("பேத்தியை வீடியோல பாக்கணும்")["video"]


def test_giving_up_on_a_riddle_hears_the_answer(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("start_activity", {"kind": "riddle"})))
    chat("ஒரு விடுகதை சொல்லு")
    agent.set_planner(FakePlanner(ToolCall("continue_activity", {})))
    r = chat("தெரியலையே, நீயே சொல்லு")
    assert "இன்னொரு முறை" not in r["reply"]


def test_a_named_singer_is_searched_not_swapped_for_a_generic_playlist(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("start_activity", {"kind": "song", "detail": "MS Subbulakshmi Suprabhatam"})))
    r = chat("எம்.எஸ். சுப்புலட்சுமி சுப்ரபாதம் கேக்கணும்")
    assert "Subbulakshmi" in r["link"]["url"]


def test_pain_ends_an_open_activity_and_tells_the_family(env):
    client, fam, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("start_activity", {"kind": "story"})))
    chat("நான் ஒரு கதை பதிவு செய்யணும்")
    r = chat("ஆமா ரொம்ப வலிக்குது")
    assert not (r.get("joy") or {}).get("open")
    assert any(a["kind"] in ("concern", "emergency") for a in client.get(f"/v1/families/{fam}/dashboard").json()["alerts"])


def test_a_bp_reading_she_says_is_saved_even_when_the_model_misses_it(env):
    client, fam, members, chat = env
    intake.set_extractor(FakeExtractor(intake.ExtractionResult([], set())))
    chat("இப்போ என் BP 150/95 இருக்கு")
    elder = next(m for m in members.values() if m["role"] == "elder")
    rows = client.get(f"/v1/families/{fam}/health?member_id={elder['id']}").json()["readings"]
    assert any(r.get("systolic") == 150 and r.get("diastolic") == 95 for r in rows)


def test_the_companion_knows_the_time():
    from datetime import datetime, timezone

    assert "It is now" in agent._clock(datetime(2026, 12, 28, 7, 0, tzinfo=timezone.utc))
    import inspect

    assert "_clock(now)" in inspect.getsource(agent.companion_prompt)


def test_a_message_for_family_never_opens_an_app(env):
    _, _, _, chat = env
    said = "என் மகன் கிட்ட நாளைக்கு காய்கறி வாங்கிட்டு வர சொல்லு"
    agent.set_planner(FakePlanner(ToolCall("open_app", {"app": "whatsapp", "her_words": said})))
    r = chat(said)
    assert "link" not in r
    agent.set_planner(FakePlanner(ToolCall("open_app", {"app": "whatsapp", "her_words": "வாட்ஸ்அப் திறந்து குடு"})))
    assert chat("வாட்ஸ்அப் திறந்து குடு")["app"] == "whatsapp"


def test_asking_for_an_old_song_plays_music_not_a_memory_game(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("start_activity", {"kind": "memory"})))
    r = chat("எனக்கு ஒரு பழைய பாட்டு போடு")
    assert "youtube" in r["link"]["url"]


def test_an_expense_said_twice_is_acknowledged_not_met_with_who_to_call(env):
    _, _, _, chat = env
    said = "இன்னைக்கு காய்கறி வாங்க 120 ரூபாய் செலவு பண்ணேன்"
    chat(said)
    r = chat(said)
    assert "choices" not in r and "குறித்துக்கொண்டேன்" in r["reply"]


def test_with_no_one_to_offer_she_is_asked_to_say_it_again(env):
    client, fam, members, chat = env
    for m in members.values():
        if m["role"] != "elder" and m.get("phone"):
            client.patch(f"/v1/families/{fam}/members/{m['id']}", json={"phone": None})
    r = chat("ம்ம்")
    assert "choices" not in r or r["choices"]


def test_an_old_emergency_is_kept_out_of_the_companions_memory():
    from types import SimpleNamespace as T

    from app.services import closeness
    from app.services.lines import line

    turns = [
        T(speaker=closeness.HER, text="எனக்கு நெஞ்சு வலிக்குது"),
        T(speaker=closeness.RAAG, text=line("emergency", "ta")),
        T(speaker=closeness.HER, text="வணக்கம்"),
        T(speaker=closeness.RAAG, text="வணக்கம்மா"),
    ]
    assert [t.text for t in agent.calm_turns(turns)] == ["வணக்கம்", "வணக்கம்மா"]


def test_the_companion_is_told_todays_weather_when_the_screen_has_it(monkeypatch):
    import time

    from app.services import weather

    monkeypatch.setattr(weather, "_cache", {
        "chennai": (time.monotonic(), {"place": "Chennai", "kind": "partly", "now_c": 30, "high_c": 31, "low_c": 25, "rain_chance": 70}),
        "madurai": (time.monotonic(), {"place": "Madurai"}),
    })
    assert "70% chance of rain" in weather.spoken("Chennai")
    assert weather.spoken("Madurai") == "" and weather.spoken("Salem") == ""


def test_she_can_say_she_paid_a_bill_and_it_is_marked_paid(env):
    client, fam, _, chat = env
    planner = FakePlanner(ToolCall("bill_paid", {"bill_id": 1, "her_words": "கரண்ட் பில் கட்டிட்டேன்"}))
    agent.set_planner(planner)
    r = chat("கரண்ட் பில் கட்டிட்டேன்")
    assert r["bill_paid"] == {"bill_id": 1, "amount_paise": 185_000}
    assert "Electricity" in r["reply"]
    assert 1 in names(planner.seen[-1])["bill_paid"]["function"]["parameters"]["properties"]["bill_id"]["enum"]
    r = chat("கரண்ட் பில் கட்டிட்டேன்")
    assert "bill_paid" not in r


def test_asking_about_a_bill_never_marks_it_paid(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("bill_paid", {"bill_id": 1, "her_words": "கரண்ட் பில் எவ்வளவு"})))
    assert "bill_paid" not in chat("கரண்ட் பில் எவ்வளவு கட்டணும்?")


def test_a_rejected_tool_still_gets_her_song_not_who_to_call(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("emergency", {"her_words": "நெஞ்சு வலி"})))
    r = chat("எனக்கு ஒரு பழைய பாட்டு போடு")
    assert "choices" not in r and "youtube" in r["link"]["url"]


def test_a_rejected_tool_falls_back_to_a_companion_reply(env, monkeypatch):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("emergency", {"her_words": "நெஞ்சு வலி"})))
    monkeypatch.setattr(agent, "warm_reply", lambda *a, **k: "சரிங்க, சொல்லுங்க.")
    r = chat("இன்னைக்கு வானம் அழகா இருக்கு")
    assert r["reply"] == "சரிங்க, சொல்லுங்க." and "choices" not in r


class SwitchingPlanner:
    def __init__(self, *calls):
        self.calls = list(calls)

    def plan(self, system, text, tools):
        return self.calls.pop(0) if self.calls else None


def test_a_message_for_family_is_sent_even_if_the_model_first_offers_a_riddle(env):
    _, _, members, chat = env
    priya = members["Priya"]["id"]
    said = "Priya கிட்ட நாளைக்கு காய்கறி வாங்கிட்டு வர சொல்லு"
    agent.set_planner(SwitchingPlanner(
        ToolCall("start_activity", {"kind": "riddle"}),
        ToolCall("tell_family", {"member_id": priya, "message": "நாளைக்கு காய்கறி வாங்கிட்டு வா", "reply": "சொல்லிட்டேன்", "her_words": "காய்கறி வாங்கிட்டு வர சொல்லு"}),
    ))
    r = chat(said)
    assert r["told"]["member_id"] == priya and not r.get("joy")


def test_she_still_gets_a_riddle_or_a_game_when_she_asks(env):
    _, _, _, chat = env
    agent.set_planner(FakePlanner(ToolCall("start_activity", {"kind": "riddle"})))
    assert chat("எனக்கு ஒரு விடுகதை சொல்லு")["joy"]["activity"] == "riddle"
    agent.set_planner(FakePlanner(ToolCall("start_activity", {"kind": "game"})))
    assert "/games" in chat("சுடோகு விளையாடணும்")["link"]["url"]


def test_a_reading_the_model_garbles_is_taken_from_her_words(env):
    client, fam, members, chat = env
    intake.set_extractor(FakeExtractor(intake.ExtractionResult([intake.Proposal("reading", {"kind": "blood_pressure", "value": "150/95"})], set())))
    chat("இப்போ என் BP 150/95 இருக்கு")
    elder = next(m for m in members.values() if m["role"] == "elder")
    rows = client.get(f"/v1/families/{fam}/health?member_id={elder['id']}").json()["readings"]
    assert any(r.get("systolic") == 150 and r.get("diastolic") == 95 for r in rows)
