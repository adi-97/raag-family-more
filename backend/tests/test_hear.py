import struct

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import hearing
from app.services.hearing import NullSpeaker, NullTranscriber


def wav(seconds: float) -> bytes:
    data = b"\x00\x00" * int(16000 * seconds)
    header = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16) + b"data" + struct.pack("<I", len(data))
    return header + data


class FakeTranscriber:
    def __init__(self, text=None, error=False):
        self.text, self.error, self.seen = text, error, []

    def transcribe(self, audio, language):
        self.seen.append((len(audio), language))
        if self.error:
            raise TimeoutError
        return self.text


class FakeSpeaker:
    def __init__(self, error=False):
        self.error, self.seen = error, []

    def speak(self, text, language):
        self.seen.append((text, language))
        if self.error:
            raise TimeoutError
        return wav(1)


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c
    hearing.set_transcriber(NullTranscriber())
    hearing.set_speaker(NullSpeaker())


@pytest.fixture
def token(client):
    client.post("/v1/clock", json={"at": "2026-12-25T10:00:00+05:30"})
    fam = client.post("/v1/demo/seed").json()["id"]
    members = client.get(f"/v1/families/{fam}/dashboard").json()["members"]
    return next(m["link_token"] for m in members if m["role"] == "elder")


def hear(client, token, body, language=None):
    query = f"?language={language}" if language else ""
    return client.post(f"/v1/link/{token}/hear{query}", content=body, headers={"content-type": "audio/wav"})


def test_hear_returns_the_transcript_in_her_language(client, token):
    fake = FakeTranscriber("  பிரியாவை கூப்பிடு ")
    hearing.set_transcriber(fake)
    r = hear(client, token, wav(2))
    assert r.status_code == 200
    assert r.json() == {"text": "பிரியாவை கூப்பிடு", "language": "ta-IN", "work_slip": []}
    assert fake.seen == [(len(wav(2)), "ta-IN")]
    assert hear(client, token, wav(1), "en-IN").json()["language"] == "en-IN"


def test_hear_rejects_bad_audio_and_unknown_links(client, token):
    hearing.set_transcriber(FakeTranscriber("hi"))
    assert hear(client, token, b"not audio").status_code == 422
    assert hear(client, token, wav(26)).status_code == 422
    assert hear(client, token, wav(1), "xx-IN").status_code == 422
    assert hear(client, "nope", wav(1)).status_code == 404


def test_hear_reports_silence_and_provider_errors(client, token):
    hearing.set_transcriber(FakeTranscriber("   "))
    r = hear(client, token, wav(1))
    assert r.status_code == 422 and r.json()["detail"] == "not_heard"
    hearing.set_transcriber(FakeTranscriber(error=True))
    r = hear(client, token, wav(1))
    assert r.status_code == 503 and r.json()["detail"] == "provider_unavailable"


def speak(client, token, text, language=None):
    return client.post(f"/v1/link/{token}/speak", json={"text": text, "language": language})


def test_speak_reads_aloud_in_her_language_and_reuses_repeated_lines(client, token):
    fake = FakeSpeaker()
    hearing.set_speaker(fake)
    r = speak(client, token, " வணக்கம் அம்மா ")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and r.content == wav(1)
    speak(client, token, "வணக்கம் அம்மா")
    speak(client, token, "Namaste", "hi-IN")
    assert fake.seen == [("வணக்கம் அம்மா", "ta-IN"), ("Namaste", "hi-IN")]


def test_speak_refuses_bad_input_and_reports_provider_errors(client, token):
    hearing.set_speaker(FakeSpeaker())
    assert speak(client, token, "   ").status_code == 422
    assert speak(client, token, "x" * 501).status_code == 422
    assert speak(client, token, "hi", "xx-IN").status_code == 422
    assert speak(client, "nope", "hi").status_code == 404
    hearing.set_speaker(FakeSpeaker(error=True))
    assert speak(client, token, "hi").json()["detail"] == "provider_unavailable"
    hearing.set_speaker(NullSpeaker())
    assert speak(client, token, "hi").status_code == 503


def test_every_sarvam_call_is_timed_on_the_work_slip():
    from app.model_log import for_family, recent, reset_family, watched, work_slip

    scope = for_family(7)
    try:
        with work_slip() as slip:
            with watched("saaras:v4", "transcribe"):
                pass
    finally:
        reset_family(scope)
    assert slip[0]["model"] == "saaras:v4" and slip[0]["ok"] and slip[0]["ms"] >= 0
    assert recent(7)[0]["op"] == "transcribe"
    assert all(r["op"] != "transcribe" for r in recent(8))


def test_failed_sarvam_calls_go_to_the_log(tmp_path, monkeypatch):
    import json

    from app import model_log

    monkeypatch.setattr(model_log, "LOG_FILE", tmp_path / "sarvam.log")
    try:
        with model_log.watched("bulbul:v4-flash", "speak", text="வணக்கம்"):
            raise RuntimeError("speaker not allowed")
    except RuntimeError:
        pass
    entry = json.loads((tmp_path / "sarvam.log").read_text(encoding="utf-8"))
    assert entry["outcome"] == "error" and "speaker not allowed" in entry["error"] and entry["text"] == {"chars": 7} and "வணக்கம்" not in json.dumps(entry, ensure_ascii=False)


def test_the_log_keeps_her_words_only_when_asked(tmp_path, monkeypatch):
    import json

    from app import model_log

    monkeypatch.setattr(model_log, "LOG_FILE", tmp_path / "sarvam.log")
    monkeypatch.setenv("SARVAM_LOG_TEXT", "1")
    model_log.record("sarvam-105b", "chat", "ok", said="my sugar is 250")
    assert json.loads((tmp_path / "sarvam.log").read_text(encoding="utf-8"))["said"] == "my sugar is 250"
