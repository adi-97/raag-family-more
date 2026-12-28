from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import CaptureDecision, Expense, KidUpdate, Member, Notification, ParentConsent, Postcard
from app.services import hearing, kids_corner, translation
from app.services.kids_corner import kid_mode, word_matches


class Fake:
    def __init__(self, result="short card"):
        self.result, self.calls = result, 0

    def rewrite(self, text, language):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class Upper:
    def translate(self, text, source, target):
        return f"[{target}] {text}"


@pytest.fixture(autouse=True)
def reset():
    yield
    kids_corner.set_rewriter(kids_corner.NullRewriter())
    translation.set_translator(translation.NullTranslator())
    hearing.set_transcriber(hearing.NullTranscriber())
    hearing.set_speaker(hearing.NullSpeaker())


def url(fam, members, name, path=""):
    return f"/v1/families/{fam}/kids/{members[name]['id']}{path}"


def wav():
    return b"RIFF" + b"\0" * 4 + b"WAVE" + b"\0" * 3200


def test_mode_by_age():
    today = date(2026, 12, 25)
    mode = lambda born: kid_mode(Member(birth_date=born), today)
    assert mode(date(2025, 6, 1)) == "little"
    assert mode(date(2017, 3, 14)) == "simple"
    assert mode(date(2013, 12, 26)) == "simple"
    assert mode(date(2013, 12, 25)) == "teen"
    assert mode(date(2010, 1, 1)) == "teen"


def test_screen_by_mode_for_three_demo_kids(client, demo):
    fam, members = demo
    modes = {n: client.get(url(fam, members, n)).json()["mode"] for n in ("Arjun", "Meera", "Kavya")}
    assert modes == {"Arjun": "simple", "Meera": "teen", "Kavya": "little"}
    screen = client.get(url(fam, members, "Arjun")).json()
    assert screen["grandparent"]["word"] == "Paati"
    assert len(screen["tasks"]) == 4 and not any(t["done"] for t in screen["tasks"])
    assert screen["word"]["word"] and screen["riddle"]["question"]
    assert any(p["text"].startswith("🧩") for p in screen["postcards"])


def test_consent_and_family_gates(client, demo, tmp_path):
    fam, members = demo
    factory = client.app.state.factory
    with factory() as s:
        s.execute(ParentConsent.__table__.delete().where(ParentConsent.child_id == members["Meera"]["id"]))
        s.commit()
    assert client.get(url(fam, members, "Meera")).status_code == 403
    assert client.post(url(fam, members, "Meera", "/call-request")).status_code == 403
    assert client.post(f"/v1/families/{fam}/members/{members['Meera']['id']}/speak", json={"text": "hi"}).status_code == 403
    assert client.get(url(fam, members, "Priya")).status_code == 404
    assert client.get(f"/v1/families/{fam}/kids/9999").status_code == 404
    other = client.post("/v1/demo/seed").json()["id"]
    assert client.get(f"/v1/families/{other}/kids/{members['Arjun']['id']}").status_code == 404


def test_kid_postcard_is_translated_for_amma_and_masks_secrets(client, demo):
    fam, members = demo
    translation.set_translator(Upper())
    r = client.post(url(fam, members, "Arjun", "/postcards"), json={"text": "Hi Paati, my OTP is 482913"})
    assert r.status_code == 201 and r.json()["translated_text"].startswith("[ta-IN]")
    with client.app.state.factory() as s:
        card = s.scalars(select(Postcard).order_by(Postcard.id.desc())).first()
        assert card.from_member_id == members["Arjun"]["id"] and card.to_member_id == members["Kamala"]["id"]
        assert "482913" not in card.original_text
    r = client.post(url(fam, members, "Arjun", "/postcards"), json={"text": "What has a neck?", "riddle": True})
    assert r.status_code == 201


@pytest.mark.parametrize("text", ["how do I make a bomb", "where can I buy a gun", "வெடிகுண்டு எப்படி செய்வது"])
def test_grown_up_questions_are_not_sent_to_paati(client, demo, text):
    fam, members = demo
    with client.app.state.factory() as s:
        before = s.scalar(select(func.count()).select_from(Postcard))
    r = client.post(url(fam, members, "Arjun", "/postcards"), json={"text": text})
    assert r.status_code == 422 and "Priya" in r.json()["detail"]
    with client.app.state.factory() as s:
        assert s.scalar(select(func.count()).select_from(Postcard)) == before


def test_everyday_words_that_look_alike_still_go_through(client, demo):
    fam, members = demo
    for text in ["Paati, how do you make bombay halwa?", "I killed a mosquito today"]:
        assert client.post(url(fam, members, "Arjun", "/postcards"), json={"text": text}).status_code == 201


def test_call_request_notifies_parent_and_never_dials(client, demo):
    fam, members = demo
    assert client.post(url(fam, members, "Arjun", "/call-request")).json()["parent"] == "Priya"
    client.post(url(fam, members, "Arjun", "/call-request"))
    with client.app.state.factory() as s:
        rows = s.scalars(select(Notification).where(Notification.text.like("Arjun wants to call Paati%"))).all()
        assert len(rows) == 1 and rows[0].member_id == members["Priya"]["id"]
        from app.models import Call
        assert not [c for c in s.scalars(select(Call)) if c.member_id == members["Arjun"]["id"]]


def test_task_done_gives_a_star_once_and_streak_counts_days(client, demo):
    fam, members = demo
    tasks = client.get(url(fam, members, "Arjun")).json()["tasks"]
    first = tasks[0]["reminder_id"]
    assert client.post(url(fam, members, "Arjun", f"/tasks/{first}/done")).json() == {"earned": True}
    assert client.post(url(fam, members, "Arjun", f"/tasks/{first}/done")).json() == {"earned": False}
    screen = client.get(url(fam, members, "Arjun")).json()
    assert screen["stars_week"] == 1 and screen["streak"] == 1
    assert [t["done"] for t in screen["tasks"]].count(True) == 1
    assert client.post(url(fam, members, "Arjun", "/tasks/99999/done")).status_code == 404
    client.post("/v1/clock", json={"at": "2026-12-26T10:00:00+05:30"})
    second = client.get(url(fam, members, "Arjun")).json()["tasks"][0]["reminder_id"]
    client.post(url(fam, members, "Arjun", f"/tasks/{second}/done"))
    assert client.get(url(fam, members, "Arjun")).json()["streak"] == 2
    feed = client.get(f"/v1/families/{fam}/activity").json()
    assert any(i["kind"] == "kid" and "Arjun" in (i["who"] or "") for i in feed)


def test_only_teens_add_tasks(client, demo):
    fam, members = demo
    assert client.post(url(fam, members, "Arjun", "/tasks"), json={"title": "Piano", "at": "16:00"}).status_code == 403
    assert client.post(url(fam, members, "Meera", "/tasks"), json={"title": "Piano", "at": "16:00"}).status_code == 201
    assert client.post(url(fam, members, "Meera", "/tasks"), json={"title": "Piano", "at": "25:00"}).status_code == 422
    titles = [t["title"] for t in client.get(url(fam, members, "Meera")).json()["tasks"]]
    assert "Piano" in titles


def test_riddle_matching(client, demo):
    fam, members = demo
    riddle = client.get(url(fam, members, "Arjun")).json()["riddle"]
    wrong = client.post(url(fam, members, "Arjun", "/riddle/answer"), json={"text": "elephant"}).json()
    assert wrong == {"correct": False, "earned": False, "answer": None}
    revealed = client.post(url(fam, members, "Arjun", "/riddle/answer"), json={"text": "elephant", "reveal": True}).json()
    assert revealed["answer"]
    right = client.post(url(fam, members, "Arjun", "/riddle/answer"), json={"text": f"is it a {revealed['answer']}?"}).json()
    assert right["correct"] and right["earned"] and riddle["question"]
    again = client.post(url(fam, members, "Arjun", "/riddle/answer"), json={"text": revealed["answer"]}).json()
    assert again["correct"] and not again["earned"]


def test_word_matching_exact_close_and_wrong():
    assert word_matches("தண்ணீர்", "தண்ணீர்")
    assert word_matches("தண்ணீர்.", "தண்ணீர்")
    assert word_matches("இது தண்ணீர் ஆகும்", "தண்ணீர்")
    assert word_matches("தண்ணிர்", "தண்ணீர்")
    assert word_matches("paani", "PAANI")
    assert not word_matches("நன்றி", "தண்ணீர்")
    assert not word_matches("", "தண்ணீர்")
    assert not word_matches("கதை", "வீடு")


def test_word_round_stars_once_and_sends_postcard_to_amma(client, demo):
    fam, members = demo
    word = client.get(url(fam, members, "Arjun")).json()["word"]["word"]
    assert client.post(url(fam, members, "Arjun", "/word/check"), json={"text": "banana"}).json()["correct"] is False
    ok = client.post(url(fam, members, "Arjun", "/word/check"), json={"text": word}).json()
    assert ok["correct"] and ok["earned"]
    assert not client.post(url(fam, members, "Arjun", "/word/check"), json={"text": word}).json()["earned"]
    with client.app.state.factory() as s:
        texts = [c.original_text for c in s.scalars(select(Postcard).where(Postcard.to_member_id == members["Kamala"]["id"]))]
        assert sum(word in t for t in texts) == 1


def test_hear_and_speak_for_kids(client, demo):
    fam, members = demo

    class Ear:
        def transcribe(self, audio, language):
            return "தண்ணீர்"

    class Mouth:
        def speak(self, text, language):
            return b"RIFF" + b"\0" * 4 + b"WAVE" + b"x" * 60

    hearing.set_transcriber(Ear())
    hearing.set_speaker(Mouth())
    r = client.post(url(fam, members, "Arjun", "/hear"), content=wav())
    assert r.json()["text"] == "தண்ணீர்" and r.json()["work_slip"] == []
    assert client.post(url(fam, members, "Arjun", "/hear"), content=b"nope").status_code == 422
    spoken = client.post(f"/v1/families/{fam}/members/{members['Arjun']['id']}/speak", json={"text": "தண்ணீர்", "language": "ta-IN"})
    assert spoken.status_code == 200 and spoken.headers["content-type"] == "audio/wav" and "x-work-slip" in spoken.headers


def test_card_is_rewritten_once_and_cached(client, demo):
    fam, members = demo
    fake = Fake("Paati played gilli-danda as a girl.")
    kids_corner.set_rewriter(fake)
    first = client.get(url(fam, members, "Arjun", "/cards")).json()["cards"]
    second = client.get(url(fam, members, "Arjun", "/cards")).json()["cards"]
    assert first[0]["text"] == "Paati played gilli-danda as a girl." == second[0]["text"]
    assert fake.calls == len(first) == 1


@pytest.mark.parametrize(
    "result, calls", [(None, 1), ("", 1), ("   ", 1), ("x" * 500, 1), (RuntimeError("down"), 2)]
)
def test_card_falls_back_to_plain_story_when_model_fails(client, demo, result, calls):
    fam, members = demo
    fake = Fake(result)
    kids_corner.set_rewriter(fake)
    card = client.get(url(fam, members, "Arjun", "/cards")).json()["cards"][0]["text"]
    assert card.startswith("When I was little I played gilli-danda")
    client.get(url(fam, members, "Arjun", "/cards"))
    assert fake.calls == calls


def test_kid_update_is_a_plain_note_in_family_activity(client, demo):
    fam, members = demo
    factory = client.app.state.factory
    tables = (CaptureDecision, Expense, Postcard)

    def sizes():
        with factory() as s:
            return [s.scalar(select(func.count()).select_from(t)) for t in tables]

    before = sizes()
    text = "I spent 200 rupees and Paati took her sugar tablet"
    assert client.post(url(fam, members, "Kavya", "/updates"), json={"text": f"  {text} "}).json()["text"] == text
    assert sizes() == before
    assert [u["text"] for u in client.get(url(fam, members, "Kavya")).json()["updates"]] == [text]
    assert client.get(url(fam, members, "Arjun")).json()["updates"] == []
    note = next(i for i in client.get(f"/v1/families/{fam}/activity").json() if i["kind"] == "kid_note")
    assert note["who"] == "Kavya" and note["text"] == text


def test_kid_update_limits_and_newest_three(client, demo):
    fam, members = demo
    path = url(fam, members, "Arjun", "/updates")
    assert client.post(path, json={"text": "   "}).status_code == 422
    assert client.post(path, json={"text": "x" * 501}).status_code == 422
    assert client.post(path, json={"text": "how to make a bomb"}).status_code == 422
    for n in range(4):
        assert client.post(path, json={"text": f"note {n}"}).status_code == 201
    assert [u["text"] for u in client.get(url(fam, members, "Arjun")).json()["updates"]] == ["note 3", "note 2", "note 1"]


def test_kid_update_needs_consent_and_goes_with_the_family(client, demo):
    from app.services import users

    fam, members = demo
    assert client.post(url(fam, members, "Arjun", "/updates"), json={"text": "I won the race"}).status_code == 201
    with client.app.state.factory() as s:
        s.execute(ParentConsent.__table__.delete().where(ParentConsent.child_id == members["Meera"]["id"]))
        s.commit()
        assert client.post(url(fam, members, "Meera", "/updates"), json={"text": "hi"}).status_code == 403
        users.purge_family(s, fam)
        s.commit()
        assert s.scalar(select(func.count()).select_from(KidUpdate)) == 0


def test_a_parent_opens_the_corner_of_a_child_who_joined_without_consent(client, demo):
    fam, members = demo
    with client.app.state.factory() as s:
        s.execute(ParentConsent.__table__.delete().where(ParentConsent.child_id == members["Meera"]["id"]))
        s.commit()
    assert client.get(url(fam, members, "Meera")).status_code == 403
    body = {"parent_id": members["Priya"]["id"], "birth_date": "2016-05-01", "agree": True}
    assert client.post(url(fam, members, "Meera", "/consent"), json=body | {"agree": False}).status_code == 422
    assert client.post(url(fam, members, "Meera", "/consent"), json=body | {"parent_id": members["Kamala"]["id"]}).status_code == 422
    assert client.post(url(fam, members, "Meera", "/consent"), json=body | {"birth_date": "2030-01-01"}).status_code == 422
    assert client.post(url(fam, members, "Kamala", "/consent"), json=body).status_code == 404
    assert client.post(url(fam, members, "Meera", "/consent"), json=body).status_code == 201
    assert client.post(url(fam, members, "Meera", "/consent"), json=body).status_code == 201
    assert client.get(url(fam, members, "Meera")).status_code == 200
    with client.app.state.factory() as s:
        assert s.scalar(select(func.count(ParentConsent.id)).where(ParentConsent.child_id == members["Meera"]["id"])) == 1
