from typing import Protocol

MAX_AUDIO_BYTES = 900_000
WAV_HEADER = 44
BYTES_PER_SECOND = 32_000
MAX_SECONDS = 25


class Transcriber(Protocol):
    def transcribe(self, audio: bytes, language: str) -> str | None: ...


class NullTranscriber:
    def transcribe(self, audio: bytes, language: str) -> str | None:
        return None


_transcriber: Transcriber = NullTranscriber()


def get_transcriber() -> Transcriber:
    return _transcriber


def set_transcriber(transcriber: Transcriber) -> None:
    global _transcriber
    _transcriber = transcriber


def is_wav(audio: bytes) -> bool:
    return len(audio) > WAV_HEADER and audio[:4] == b"RIFF" and audio[8:12] == b"WAVE"


def seconds_of(audio: bytes) -> float:
    return (len(audio) - WAV_HEADER) / BYTES_PER_SECOND
