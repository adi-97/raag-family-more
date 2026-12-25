import base64
import binascii
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session, member_in_family, member_out
from app.models import MemberPhoto
from app.timeutil import ist_date

router = APIRouter(prefix="/v1/families", tags=["photos"])

MAX_BYTES = 400_000
SIGNATURES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


class PhotoIn(BaseModel):
    image: str = Field(min_length=16, max_length=MAX_BYTES * 2)


def _decode(image: str) -> tuple[bytes, str]:
    try:
        data = base64.b64decode(image.partition("base64,")[2] or image, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(422, "the photo could not be read") from exc
    if len(data) > MAX_BYTES:
        raise HTTPException(422, "the photo is too large")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return data, "image/webp"
    for signature, kind in SIGNATURES.items():
        if data.startswith(signature):
            return data, kind
    raise HTTPException(422, "use a JPEG, PNG or WebP photo")


@router.put("/{family_id}/members/{member_id}/photo")
def put_photo(family_id: int, member_id: int, body: PhotoIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member = member_in_family(session, family_id, member_id)
    data, kind = _decode(body.image)
    photo = session.get(MemberPhoto, member.id) or MemberPhoto(member_id=member.id)
    photo.data, photo.content_type, photo.updated_at = data, kind, now
    member.photo_at = now
    session.add(photo)
    session.commit()
    return member_out(member, ist_date(now))


@router.get("/{family_id}/members/{member_id}/photo")
def get_photo(family_id: int, member_id: int, session: Session = Depends(get_session)):
    member = member_in_family(session, family_id, member_id)
    photo = session.get(MemberPhoto, member.id)
    if photo is None:
        raise HTTPException(404, "no photo")
    return Response(photo.data, media_type=photo.content_type, headers={"Cache-Control": "private, max-age=604800"})


@router.delete("/{family_id}/members/{member_id}/photo", status_code=204)
def delete_photo(family_id: int, member_id: int, session: Session = Depends(get_session)):
    member = member_in_family(session, family_id, member_id)
    photo = session.get(MemberPhoto, member.id)
    if photo is not None:
        session.delete(photo)
    member.photo_at = None
    session.commit()
