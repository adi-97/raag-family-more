import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import agent
from app.services.agent import NullPlanner, ToolCall, parse_call


def without_slip(body):
    body.pop("work_slip", None)
    return body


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
    say = lambda text, language="ta-IN": without_slip(client.post(f"/v1/link/{token}/chat", json={"text": text, "language": language}).json())
    return say, ids


def use(call=None, error=False):
    planner = FakePlanner(call, error)
    agent.set_planner(planner)
    return planner


def test_agent_calls_the_family_member_it_picks(home):
    say, ids = home
    planner = use(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "மகளிடம் பேசணும்"}))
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


def test_the_agent_interprets_first_and_rules_cover_when_it_is_away(home):
    say, ids = home
    planner = use(ToolCall("reply", {"text": "சொல்லுங்க அம்மா."}))
    assert say("tell me a riddle", "en-IN") == {"reply": "சொல்லுங்க அம்மா."}
    assert len(planner.seen) == 1
    use(error=True)
    assert "choices" in say("ஏதாவது சொல்லு")
    assert say("call Priya", "en-IN")["action"]["call"] == ids["Priya"]
    assert say("tell me a riddle", "en-IN")["joy"]["activity"] == "riddle"


@pytest.mark.parametrize("name,arguments,expected", [
    ("reply", '{"text": "hi"}', ToolCall("reply", {"text": "hi"})),
    ("reply", "not json", None),
    ("reply", "[1]", None),
    (None, "{}", None),
])
def test_parse_call(name, arguments, expected):
    assert parse_call(name, arguments) == expected


class SequencePlanner:
    def __init__(self, *calls):
        self.calls, self.seen = list(calls), []

    def plan(self, system, text, tools):
        self.seen.append([t["function"]["name"] for t in tools])
        return self.calls.pop(0)


def test_a_call_or_message_must_quote_what_she_said(home):
    say, ids = home
    planner = SequencePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "call Priya now"}), ToolCall("reply", {"text": "மழை வரலாம், அம்மா."}))
    agent.set_planner(planner)
    r = say("இன்னைக்கு மழை வருமா?")
    assert "action" not in r and r["reply"] == "மழை வரலாம், அம்மா."
    assert "call_family" in planner.seen[0] and "call_family" not in planner.seen[1]
    agent.set_planner(SequencePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "ப்ரியாவுக்கு போன்"})))
    assert say("ப்ரியாவுக்கு போன் போடு")["action"]["call"] == ids["Priya"]


def test_she_can_ask_family_to_do_something(home):
    say, ids = home
    text = "எனக்கு சாப்பிடணும் போல இருக்கு. என் பையன் கிட்ட சொல்லு, order பண்ண சொல்லி."
    use(ToolCall("tell_family", {"member_id": ids["Rahul"], "message": "அம்மாவுக்கு சாப்பாடு order பண்ணுங்க.", "reply": "சரி அம்மா, ராகுலிடம் சொல்லிவிட்டேன்.", "her_words": "பையன் கிட்ட சொல்லு"}))
    r = say(text)
    assert r["reply"] == "உங்க செய்தியை Rahul-க்கு அனுப்பிட்டேன். சீக்கிரம் பார்ப்பாங்க." and r["told"]["member_id"] == ids["Rahul"] and r["told"]["postcard_id"]
    use(ToolCall("tell_family", {"member_id": ids["Arjun"], "message": "hi", "reply": "ok", "her_words": "பையன் கிட்ட சொல்லு"}))
    assert "told" not in say(text)


class ToolNames:
    def __init__(self, *calls):
        self.calls, self.seen = list(calls), []

    def plan(self, system, text, tools):
        self.seen.append((system, [t["function"]["name"] for t in tools]))
        return self.calls.pop(0)


def test_the_agent_decides_whether_she_is_answering_an_open_activity(home):
    say, _ = home
    planner = ToolNames(ToolCall("start_activity", {"kind": "memory"}), ToolCall("reply", {"text": "நான் நலம், அம்மா. நீங்க எப்படி இருக்கீங்க?"}))
    agent.set_planner(planner)
    assert say("ஒரு பழைய நினைவு சொல்லட்டுமா")["joy"] == {"activity": "memory", "open": True}
    r = say("எப்படி இருக்கிறம்மா?")
    assert r == {"reply": "நான் நலம், அம்மா. நீங்க எப்படி இருக்கீங்க?"}
    system, tools = planner.seen[1]
    assert "continue_activity" in tools and "start_riddle" in tools and "memory" in system
    agent.set_planner(ToolNames(ToolCall("reply", {"text": "சரி"})))
    assert say("நன்றி")["reply"] == "சரி"
    agent.set_planner(ToolNames(ToolCall("start_activity", {"kind": "memory"}), ToolCall("continue_activity", {})))
    say("ஒரு பழைய நினைவு")
    assert say("நாங்க கோலி விளையாடுவோம்")["joy"] == {"activity": "memory", "open": False}


def test_the_agent_sees_the_conversation_so_far(home):
    say, _ = home
    planner = ToolNames(ToolCall("reply", {"text": "உங்க மகள் பிரியா நலமா?"}), ToolCall("reply", {"text": "சரி, அவங்களை கூப்பிடலாமா?"}))
    agent.set_planner(planner)
    say("என் மகள் பத்தி யோசிக்கிறேன்")
    say("ஆமா")
    first, second = planner.seen[0][0], planner.seen[1][0]
    assert "conversation with her so far" not in first
    assert "என் மகள் பத்தி யோசிக்கிறேன்" in second and "உங்க மகள் பிரியா நலமா?" in second


def test_she_is_never_put_through_to_someone_she_did_not_name(home):
    say, _ = home
    planner = SequencePlanner(
        ToolCall("call_family", {"member_id": 1, "her_words": "Arjun கிட்ட பேசணும்"}),
        ToolCall("reply", {"text": "Arjun-க்கு போன் இல்லை அம்மா. Priya-வை கூப்பிடட்டுமா?"}),
    )
    agent.set_planner(planner)
    r = say("Arjun கிட்ட பேசணும்")
    assert "action" not in r and "Priya" in r["reply"]


def test_a_call_needs_her_to_ask_for_one(home):
    say, _ = home
    agent.set_planner(SequencePlanner(
        ToolCall("call_family", {"member_id": 1, "her_words": "இன்னைக்கு மழை வருமா?"}),
        ToolCall("reply", {"text": "மழை பற்றி எனக்குத் தெரியாது அம்மா."}),
    ))
    r = say("இன்னைக்கு மழை வருமா?")
    assert "action" not in r and r["reply"].startswith("மழை")
    agent.set_planner(SequencePlanner(ToolCall("call_family", {"member_id": 1, "her_words": "சரி, கூப்பிடு"})))
    assert "action" in say("சரி, கூப்பிடு")


def test_her_yes_calls_the_parent_she_was_offered_for_a_grandchild(home):
    say, ids = home
    agent.set_planner(SequencePlanner(ToolCall("reply", {"text": "Arjun-க்கு போன் இல்லை அம்மா. Priya-வை கூப்பிடட்டுமா?"})))
    say("Arjun கிட்ட பேசணும்")
    agent.set_planner(SequencePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "Arjun கிட்ட பேசணும்"})))
    r = say("சரி, கூப்பிடு")
    assert r["action"]["call"] == ids["Priya"]


def test_a_yes_without_that_offer_calls_no_one(home):
    say, ids = home
    agent.set_planner(SequencePlanner(ToolCall("reply", {"text": "Rahul-ஐ கூப்பிடட்டுமா?"})))
    say("Arjun கிட்ட பேசணும்")
    agent.set_planner(SequencePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "Arjun கிட்ட பேசணும்"})))
    assert "action" not in say("சரி")


class FakeDecider:
    def __init__(self, intent, who, sure=0.95):
        self.answers, self.seen = {"intent": (intent, sure), "who": (who, sure)}, []

    def decide(self, state, questions):
        self.seen.append((state, questions))
        return self.answers


@pytest.fixture
def decide():
    def install(intent, who, sure=0.95):
        fake = FakeDecider(intent, who, sure)
        agent.set_decider(fake)
        return fake
    yield install
    agent.set_decider(agent.NullDecider())


def test_prism_starts_a_named_call_without_the_planner(home, decide):
    say, ids = home
    planner = use(None)
    prism = decide("call_family", f"m{ids['Priya']}")
    r = say("Priya kitta pesanum")
    assert r["action"]["call"] == ids["Priya"] and planner.seen == []
    state, questions = prism.seen[0]
    assert "Priya kitta pesanum" in state and f"m{ids['Arjun']}" not in questions["who"]["criteria"]


def test_unsure_prism_falls_back_to_the_planner(home, decide):
    say, ids = home
    planner = use(ToolCall("reply", {"text": "சரி"}))
    decide("call_family", f"m{ids['Priya']}", sure=0.6)
    assert say("Priya kitta pesanum")["reply"] == "சரி" and len(planner.seen) == 1


def test_code_still_checks_what_prism_picked(home, decide):
    say, ids = home
    planner = use(ToolCall("reply", {"text": "சரி"}))
    decide("call_family", f"m{ids['Rahul']}")
    r = say("Priya kitta pesanum")
    assert "action" not in r and len(planner.seen) == 1


def test_reply_language_follows_her_script(home):
    from app.services import translation

    class Says:
        def __init__(self, code):
            self.code = code

        def identify(self, text):
            return self.code

    say, ids = home
    assert say("ভালো আছি")["language"] == "bn-IN"
    translation.set_identifier(Says("ta-IN"))
    try:
        assert "language" not in say("nalla irukken")
        translation.set_identifier(Says("en-IN"))
        assert say("I am fine today")["language"] == "en-IN"
    finally:
        translation.set_identifier(translation.NullIdentifier())
    assert "language" not in say("I am fine today")


def stories(client):
    return client.get("/v1/families/1/stories").json()


def test_she_can_ask_to_tell_a_story_and_it_is_saved_once(client, home):
    say, _ = home
    use(ToolCall("start_activity", {"kind": "story"}))
    first = say("எனக்கு ஒரு புது கதை சொல்லணும், உதவி பண்ணு")
    assert first["joy"] == {"activity": "story", "open": True}
    assert first["link"]["url"] == "#stories" and "112" not in first["reply"]
    use(ToolCall("continue_activity", {}))
    tale = "ஒரு காலத்தில் எங்கள் ஊரில் ஒரு பெரிய ஆலமரம் இருந்தது, அதன் கீழே நாங்கள் விளையாடுவோம்"
    done = say(tale)
    assert done["joy"] == {"activity": "story", "open": False}
    saved = [s for s in stories(client) if s["kind"] == "story" and s["text"] == tale]
    assert len(saved) == 1


def test_a_story_told_in_the_same_breath_is_saved_right_away(client, home):
    say, _ = home
    tale = "நான் சின்ன வயசுல எங்க பாட்டி வீட்டுல மாம்பழம் பறிக்கப் போனேன்"
    use(ToolCall("start_activity", {"kind": "story", "detail": tale}))
    assert say("ஒரு கதை சொல்றேன்: " + tale)["joy"]["open"] is False
    assert any(s["text"] == tale for s in stories(client))


def test_sarvam_names_the_song(home):
    say, _ = home
    use(ToolCall("start_activity", {"kind": "song", "detail": "Enakku nenjam undu"}))
    r = say("பாட்டு கேட்கணும் போல இருக்கு. எனக்கு நெஞ்சம் உண்டு, போட்டு காமி")
    assert "Enakku+nenjam+undu" in r["link"]["url"]


def test_asking_for_help_with_a_task_is_not_an_emergency(home):
    say, _ = home
    use(ToolCall("reply", {"text": "சரி அம்மாச்சி, சொல்லுங்க."}))
    assert "112" not in say("டீ போட கொஞ்சம் உதவி பண்ணு, சர்க்கரை எங்கே இருக்கு")["reply"]
    assert "112" in say("உதவி!")["reply"]
    assert "112" in say("நெஞ்சு வலி, உதவி பண்ணு")["reply"]


def test_sarvam_can_raise_an_emergency_from_her_words(client, home):
    say, _ = home
    use(ToolCall("emergency", {"her_words": "என் கால் சுளுக்கிடுச்சு எழுந்திருக்க முடியல"}))
    r = say("என் கால் சுளுக்கிடுச்சு எழுந்திருக்க முடியல")
    assert "112" in r["reply"]
    use(ToolCall("emergency", {"her_words": "எனக்கு ஒரு மாதிரி இருக்கு"}))
    assert "அடிபட்டிருக்கா" in say("எனக்கு ஒரு மாதிரி இருக்கு")["reply"]
    use(ToolCall("reply", {"text": "சரி."}))
    assert "112" in say("ஆமா")["reply"]
    use(ToolCall("emergency", {"her_words": "சித்திரை திருவிழா அப்போ ரொம்ப கூட்டமா இருக்கும்"}))
    assert "அடிபட்டிருக்கா" in say("சித்திரை திருவிழா அப்போ ரொம்ப கூட்டமா இருக்கும்")["reply"]
    use(ToolCall("reply", {"text": "சரி அம்மா."}))
    assert "112" not in say("இல்ல, நல்லா தான் இருக்கேன்")["reply"]
    use(ToolCall("emergency", {"her_words": "made up"}))
    assert "112" not in say("இன்னிக்கு நல்ல வெயில்")["reply"]


def test_parse_call_keeps_the_detail_sarvam_fills_in():
    assert parse_call("start_song", '{"song": "Kurai Ondrum Illai"}') == ToolCall("start_activity", {"kind": "song", "detail": "Kurai Ondrum Illai"})
    assert parse_call("start_story", '{"story": ""}') == ToolCall("start_activity", {"kind": "story"})


def test_tool_markup_leaking_into_the_reply_is_cut_off():
    said = "உங்களுக்கு ஸ்பெஷலா எதுவும் வேணுமா?"
    assert parse_call("reply", json.dumps({"text": said + "</arg_value>r>"}, ensure_ascii=False)).args["text"] == said
    assert parse_call("reply", json.dumps({"text": said + "<tool_call>reply<arg_key>text"}, ensure_ascii=False)).args["text"] == said
    assert parse_call("reply", json.dumps({"text": said + " <|tool_call_end|>"}, ensure_ascii=False)).args["text"] == said
    assert parse_call("reply", json.dumps({"text": "2 < 3, call Priya"})).args["text"] == "2 < 3, call Priya"


def test_she_is_told_the_time():
    from datetime import datetime, timezone
    from app.models import Member
    prompt = agent.system_prompt(Member(name="Amma", language="ta-IN"), [], "ta-IN", now=datetime(2026, 12, 26, 9, 30, tzinfo=timezone.utc))
    assert "3:00 PM on Saturday, 26 December 2026" in prompt


def test_a_story_is_not_saved_twice_as_a_memory(client, home):
    from app.services import intake
    from app.services.intake import Proposal, ExtractionResult
    say, _ = home
    tale = "நான் சின்ன வயசுல ஆலமரத்தடியில தோழிகளோட பல்லாங்குழி விளையாடுவேன்"

    class Extracts:
        def extract(self, system, text, tools):
            return ExtractionResult([Proposal("story", {"text": text, "kind": "memory", "her_words": text})], set(), False)

    old = intake.get_extractor()
    intake.set_extractor(Extracts())
    try:
        use(ToolCall("start_activity", {"kind": "story"}))
        say("ஒரு கதை சொல்லணும்")
        use(ToolCall("continue_activity", {}))
        say(tale)
    finally:
        intake.set_extractor(old)
    assert [s["kind"] for s in stories(client) if "பல்லாங்குழி" in s["text"]] == ["story"]
