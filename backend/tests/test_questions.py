import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import scheduler
from app.calls.registry import CallResult
from app.calls.service import new_call, record_call_result
from app.main import create_app
from app.models import Call, CallStatus, KidQuestion, ParentConsent, Story
from app.services import app_call, kids_corner, questions
from tests.conftest import add_reminder, ist
from tests.test_safety import CHECK_IN, run_call


@pytest.fixture
def home(session, family):
    session.add(ParentConsent(child_id=family["arjun"].id, parent_id=family["priya"].id))
    session.commit()
    return family


def add_question(session, home, text="What games did you play?"):
    question = questions.ask(session, home["arjun"], text, ist(2026, 12, 25, 9))
    session.commit()
    return question


def check_in(session, home):
    add_reminder(session, home, **CHECK_IN)
    scheduler.tick(session, ist(2026, 12, 25, 18, 30))
    return session.scalar(select(Call).where(Call.status == CallStatus.QUEUED))


def test_ask_limits_and_validation(session, home):
    now = ist(2026, 12, 25, 9)
    for text in ("", "   ", "x" * 201):
        with pytest.raises(kids_corner.KidError) as error:
            questions.ask(session, home["arjun"], text, now)
        assert error.value.status == 422
    for i in range(3):
        questions.ask(session, home["arjun"], f"question {i}", now)
    with pytest.raises(kids_corner.KidError) as error:
        questions.ask(session, home["arjun"], "one too many", now)
    assert error.value.status == 409


def test_script_hook_adds_exactly_one_item_and_marks_asked(session, home):
    first = add_question(session, home, "First one")
    add_question(session, home, "Second one")
    call = check_in(session, home)
    asked = [i for i in call.script["items"] if i.get("kind") == "kid_question"]
    assert len(asked) == 1 and asked[0]["prompt"] == "Arjun wants to know: First one"
    assert asked[0]["key"] == questions.key_of(first) and asked[0]["expects_answer"] is True
    session.refresh(first)
    assert first.status == "asked" and first.asked_call_id == call.id
    steps = [s for s in app_call.steps(call.script) if s["kind"] == "reply"]
    assert any(s["key"] == questions.key_of(first) for s in steps)


def test_other_calls_get_no_question(session, home):
    question = add_question(session, home)
    call = new_call(session, home["amma"], "reminders", ist(2026, 12, 25, 10))
    script = {"items": [{"event_id": 1, "kind": "medicine", "prompt": "Pill?", "expects_answer": True}]}
    questions.add_question_item(session, call, script)
    assert len(script["items"]) == 1
    session.refresh(question)
    assert question.status == "waiting"


def test_answer_is_saved_as_a_story_for_the_child(session, home):
    question = add_question(session, home)
    call = check_in(session, home)
    run_call(session, call, ist(2026, 12, 25, 18, 40), replies={questions.key_of(question): "We played marbles."})
    session.refresh(question)
    story = session.get(Story, question.story_id)
    assert question.status == "answered" and question.answered_at is not None
    assert (story.text, story.for_child_id, story.question, story.kind, story.call_id) == ("We played marbles.", home["arjun"].id, question.text, "story", call.id)


def test_empty_reply_retries_once_then_skips(session, home):
    question = add_question(session, home)
    call = check_in(session, home)
    run_call(session, call, ist(2026, 12, 25, 18, 40), replies={questions.key_of(question): "  "})
    session.refresh(question)
    assert question.status == "waiting" and question.tries == 1
    second = new_call(session, home["amma"], "reminders", ist(2026, 12, 26, 18, 30))
    script = {"items": [{"kind": "check_in", "event_id": 1, "prompt": "x"}]}
    questions.add_question_item(session, second, script)
    assert question.status == "asked"
    run_call(session, second, ist(2026, 12, 26, 18, 40))
    session.refresh(question)
    assert question.status == "skipped" and question.tries == 2


def test_unanswered_call_puts_the_question_back(session, home):
    question = add_question(session, home)
    call = check_in(session, home)
    session.refresh(question)
    assert question.status == "asked"
    call.status = CallStatus.IN_PROGRESS
    session.commit()
    record_call_result(session, call.id, CallResult(outcome="no_answer"), ist(2026, 12, 25, 18, 40))
    questions.release_stale(session, home["amma"].id)
    session.refresh(question)
    assert question.status == "waiting" and question.tries == 0


def test_remove_only_while_waiting(session, home):
    waiting = add_question(session, home)
    kid = kids_corner.kid_of(session, home["family"].id, home["arjun"].id)
    questions.remove(session, kid, waiting.id)
    assert session.get(KidQuestion, waiting.id) is None
    asked = add_question(session, home)
    asked.status = "asked"
    with pytest.raises(kids_corner.KidError) as error:
        questions.remove(session, kid, asked.id)
    assert error.value.status == 409


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def demo(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = {m["name"]: m for m in client.get(f"/v1/families/{fam}/dashboard").json()["members"]}
    return fam, members


def base(fam, members, name):
    return f"/v1/families/{fam}/kids/{members[name]['id']}/questions"


def test_demo_seed_has_an_answered_and_a_waiting_question(client, demo):
    fam, members = demo
    listed = client.get(base(fam, members, "Arjun")).json()
    assert len(listed["starters"]) == 8
    by_status = {q["status"]: q for q in listed["questions"]}
    assert by_status["answered"]["answer"] and by_status["answered"]["story_id"] and "waiting" in by_status
    assert client.get(base(fam, members, "Kavya")).json()["questions"] == []


def test_ask_list_and_delete_through_the_api(client, demo):
    fam, members = demo
    url = base(fam, members, "Kavya")
    made = client.post(url, json={"text": "Did you have a pet?"})
    assert made.status_code == 201 and made.json()["status"] == "waiting"
    assert client.post(url, json={"text": ""}).status_code == 422
    assert client.delete(f"{url}/{made.json()['id']}").status_code == 204
    assert client.get(url).json()["questions"] == []


def test_a_sibling_cannot_see_or_delete_the_question(client, demo):
    fam, members = demo
    mine = client.post(base(fam, members, "Kavya"), json={"text": "Did you have a pet?"}).json()
    assert client.delete(f"{base(fam, members, 'Meera')}/{mine['id']}").status_code == 404
    assert client.get(base(fam, members, "Meera")).json()["questions"] == []


def test_answered_question_cannot_be_deleted(client, demo):
    fam, members = demo
    answered = next(q for q in client.get(base(fam, members, "Arjun")).json()["questions"] if q["status"] == "answered")
    assert client.delete(f"{base(fam, members, 'Arjun')}/{answered['id']}").status_code == 409


def test_family_activity_shows_the_question(client, demo):
    fam, _ = demo
    texts = [i["text"] for i in client.get(f"/v1/families/{fam}/activity").json()]
    assert any("asked" in t and "games" in t for t in texts)
    assert any("answered Arjun" in t for t in texts)


def test_deleting_the_family_purges_questions(client, demo, tmp_path):
    fam, _ = demo
    assert client.delete(f"/v1/families/{fam}").status_code == 204
    from sqlalchemy import create_engine, text

    with create_engine(f"sqlite:///{tmp_path / 'test.db'}").connect() as conn:
        assert conn.execute(text("select count(*) from kid_questions")).scalar() == 0
