import pytest

from app.services import agent
from app.services.agent import NullCompanion, NullPlanner, ToolCall
from tests.test_agent import FakePlanner, client, home  # noqa: F401


class FakeCompanion:
    def __init__(self, answer="அம்மா, உங்க மனசு புரியுது. இன்னைக்கு என்ன சாப்பிட்டீங்க?", error=False):
        self.answer, self.error, self.seen = answer, error, []

    def talk(self, system, messages):
        self.seen.append((system, messages))
        if self.error:
            raise TimeoutError
        return self.answer


@pytest.fixture
def companion():
    fake = FakeCompanion()
    agent.set_companion(fake)
    yield fake
    agent.set_companion(NullCompanion())
    agent.set_planner(NullPlanner())


def test_a_chatty_turn_is_answered_by_the_companion_with_the_whole_conversation(home, companion):
    say, _ = home
    agent.set_planner(FakePlanner(ToolCall("reply", {"text": "சரி அம்மா."})))
    say("வணக்கம்")
    r = say("எனக்கு இன்னைக்கு தனிமையா இருக்கு")
    assert r["reply"] == companion.answer
    system, messages = companion.seen[-1]
    assert "Priya" in system and "never offer to" in system
    assert [m["role"] for m in messages] == ["user", "assistant", "user"]
    assert messages[0]["content"] == "வணக்கம்" and messages[-1]["content"] == "எனக்கு இன்னைக்கு தனிமையா இருக்கு"


def test_the_planner_text_stays_when_the_companion_is_away(home, companion):
    say, _ = home
    companion.error = True
    agent.set_planner(FakePlanner(ToolCall("reply", {"text": "சரி அம்மா."})))
    assert say("எப்படி இருக்கீங்க")["reply"] == "சரி அம்மா."


def test_calls_are_decided_by_the_planner_not_the_companion(home, companion):
    say, ids = home
    agent.set_planner(FakePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "Priya-வை கூப்பிடு"})))
    assert say("Priya-வை கூப்பிடு")["action"]["call"] == ids["Priya"]
    assert all("phoning" in system for system, _ in companion.seen)


def test_tool_markup_from_the_companion_is_cut_off(home, companion):
    say, _ = home
    companion.answer = "நல்லா இருக்கீங்களா அம்மா? <tool_call>{\"x\":1}"
    agent.set_planner(FakePlanner(ToolCall("reply", {"text": "சரி."})))
    assert say("ஹலோ")["reply"] == "நல்லா இருக்கீங்களா அம்மா?"


def test_a_question_during_an_activity_is_answered_not_saved_as_her_answer(home, companion):
    say, _ = home
    agent.set_planner(FakePlanner(ToolCall("start_memory", {})))
    say("பழைய நினைவு கேளு")
    agent.set_planner(FakePlanner(ToolCall("continue_activity", {})))
    r = say("எனக்கு இட்லி போதுமா?")
    assert r["reply"] == companion.answer and "joy" not in r


def test_a_long_break_starts_a_fresh_conversation(client, home, companion):
    say, _ = home
    agent.set_planner(FakePlanner(ToolCall("reply", {"text": "சரி."})))
    say("சித்திரை திருவிழா கூட்டம்")
    client.post("/v1/clock", json={"at": "2026-12-25T11:00:00+05:30"})
    say("Hello மா")
    assert [m["content"] for m in companion.seen[-1][1]] == ["Hello மா"]


def test_long_companion_replies_end_on_a_whole_sentence(home, companion):
    say, _ = home
    companion.answer = ("அம்மா, நல்லா இருக்கீங்களா? " * 60) + "இது பாதி"
    agent.set_planner(FakePlanner(ToolCall("reply", {"text": "சரி."})))
    reply = say("ஹலோ")["reply"]
    assert reply.endswith("?") and len(reply) <= agent.TALK_LIMIT


def test_sarvam_says_what_the_app_is_doing_in_its_own_words(home, companion):
    say, ids = home
    companion.answer = "சரி அம்மா, இப்போ பிரியாவுக்கு போன் போடறேன்."
    agent.set_planner(FakePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "Priya-வை கூப்பிடு"})))
    r = say("Priya-வை கூப்பிடு")
    assert r["action"]["call"] == ids["Priya"] and r["reply"] == companion.answer
    assert "phoning Priya" in companion.seen[-1][0]


def test_the_plain_line_stays_when_sarvam_cannot_word_it(home, companion):
    say, ids = home
    companion.error = True
    agent.set_planner(FakePlanner(ToolCall("call_family", {"member_id": ids["Priya"], "her_words": "Priya-வை கூப்பிடு"})))
    assert say("Priya-வை கூப்பிடு")["reply"] == "Priya-ஐ அழைக்கிறேன்…"


def test_a_reply_that_calls_her_akka_is_refused():
    from app.services import agent
    assert agent.addresses_wrongly("சரிங்க அத்தீஸ்வாரி அக்கா, நான் சொல்றேன்.")
    assert not agent.addresses_wrongly("சரிங்க அம்மாச்சி, நான் சொல்றேன்.")
    assert "nothing else" in agent.address_rule("Ammachi", "Tamil")
