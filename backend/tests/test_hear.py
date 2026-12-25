import struct

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import hearing
from app.services.hearing import NullTranscriber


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


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}", run_worker=False)
    with TestClient(app) as c:
        yield c
    hearing.set_transcriber(NullTranscriber())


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
    assert r.json() == {"text": "பிரியாவை கூப்பிடு", "language": "ta-IN"}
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
