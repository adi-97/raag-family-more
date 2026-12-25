from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import hearing, translation
from app.services.hearing import NullSpeaker, NullTranscriber
from app.services.translation import NullTranslator
from tests.test_hear import FakeSpeaker, FakeTranscriber, wav


class FakeTranslator:
    def translate(self, text, source, target):
        return f"[{target}] {text}"


@pytest.fixture
def live(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        c.post("/v1/clock", json={"at": "2026-12-25T08:55:00+05:30"})
        fam = c.post("/v1/demo/seed").json()["id"]
        c.post("/v1/tick")
        c.post("/v1/clock", json={"at": "2026-12-25T09:00:00+05:30"})
        c.post("/v1/tick")
        call = c.get(f"/v1/sim/calls?family_id={fam}").json()[0]
        yield c, fam, call
    hearing.set_speaker(NullSpeaker())
    hearing.set_transcriber(NullTranscriber())
    translation.set_translator(NullTranslator())


def test_a_call_line_is_spoken_in_her_language(live):
    c, _, call = live
    speaker = FakeSpeaker()
    hearing.set_speaker(speaker)
    translation.set_translator(FakeTranslator())
    r = c.post(f"/v1/sim/calls/{call['id']}/speak", json={"text": "Have you taken the BP tablet?"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    assert unquote(r.headers["x-said"]) == f"[{call['script']['language']}] Have you taken the BP tablet?"
    assert speaker.seen[-1][1] == call["script"]["language"]


def test_her_spoken_reply_is_heard_in_her_language(live):
    c, _, call = live
    hearing.set_transcriber(FakeTranscriber("சரி, எடுத்துட்டேன்"))
    r = c.post(f"/v1/sim/calls/{call['id']}/hear", content=wav(1.0))
    assert r.json()["text"] == "சரி, எடுத்துட்டேன்" and r.json()["language"] == call["script"]["language"]


def test_a_spoken_check_in_goes_through_intake_linked_to_the_call(live):
    c, fam, call = live
    r = c.post(f"/v1/sim/calls/{call['id']}/checkin", json={"text": "BP 138/88 today"}).json()
    assert any(d["kind"] == "reading" and d["verdict"].startswith("saved") for d in r["decisions"])


def test_voice_needs_a_live_call(live):
    c, _, call = live
    c.post(f"/v1/sim/calls/{call['id']}/no_answer")
    assert c.post(f"/v1/sim/calls/{call['id']}/speak", json={"text": "hello"}).status_code == 409
