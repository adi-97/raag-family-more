from collections import OrderedDict
from typing import Protocol

MAX_AUDIO_BYTES = 900_000
WAV_HEADER = 44
BYTES_PER_SECOND = 32_000
MAX_SECONDS = 25
MAX_SPEAK_CHARS = 500
SPOKEN_CACHE = 64


class Transcriber(Protocol):
    def transcribe(self, audio: bytes, language: str) -> str | None: ...


class NullTranscriber:
    def transcribe(self, audio: bytes, language: str) -> str | None:
        return None


class Speaker(Protocol):
    def speak(self, text: str, language: str) -> bytes | None: ...


class NullSpeaker:
    def speak(self, text: str, language: str) -> bytes | None:
        return None


_transcriber: Transcriber = NullTranscriber()
_speaker: Speaker = NullSpeaker()
_spoken: OrderedDict[tuple[str, str], bytes] = OrderedDict()


def get_transcriber() -> Transcriber:
    return _transcriber


def set_transcriber(transcriber: Transcriber) -> None:
    global _transcriber
    _transcriber = transcriber


def get_speaker() -> Speaker:
    return _speaker


def set_speaker(speaker: Speaker) -> None:
    global _speaker
    _speaker = speaker
    _spoken.clear()


def spoken(text: str, language: str) -> bytes | None:
    key = (text, language)
    if key in _spoken:
        _spoken.move_to_end(key)
        return _spoken[key]
    audio = _speaker.speak(text, language)
    if audio:
        _spoken[key] = audio
        if len(_spoken) > SPOKEN_CACHE:
            _spoken.popitem(last=False)
    return audio


def is_wav(audio: bytes) -> bool:
    return len(audio) > WAV_HEADER and audio[:4] == b"RIFF" and audio[8:12] == b"WAVE"


def seconds_of(audio: bytes) -> float:
    return (len(audio) - WAV_HEADER) / BYTES_PER_SECOND
