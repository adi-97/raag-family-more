import base64

from fastapi import Response

IMAGES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


def from_data_url(text: str) -> bytes:
    return base64.b64decode(text.partition("base64,")[2] or text, validate=True)


def image_kind(data: bytes) -> str | None:
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return next((kind for signature, kind in IMAGES.items() if data.startswith(signature)), None)


def stored_file(data: bytes, content_type: str, max_age: int = 86400) -> Response:
    return Response(data, media_type=content_type, headers={"Cache-Control": f"private, max-age={max_age}"})
