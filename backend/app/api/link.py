from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session
from app.models import Clip, Member, MemberStatus, Role
from app.services import greetings, prefs

router = APIRouter(prefix="/v1/link", tags=["elder link"])


def elder_for_token(session: Session, token: str) -> Member:
    elder = session.scalar(select(Member).where(Member.link_token == token, Member.role == Role.ELDER))
    if elder is None or elder.status == MemberStatus.DECEASED:
        raise HTTPException(404, "link not found")
    return elder


@router.get("/{token}")
def link_data(token: str, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    family = session.scalars(select(Member).where(Member.family_id == elder.family_id)).all()
    names = {m.id: m.name for m in family}
    clips = session.scalars(select(Clip).where(Clip.family_id == elder.family_id).order_by(Clip.created_at.desc()))
    return {
        "name": prefs.elder_word(elder),
        "language": elder.language,
        "assistant": prefs.assistant_name(session, elder.family_id),
        "themes": prefs.merged(session, elder.family_id)["themes"],
        "contacts": [
            {"id": m.id, "name": m.name, "phone": m.phone, "role": m.role, "relation": m.relation, "photo_url": f"/v1/link/{token}/photo/{m.id}?v={int(m.photo_at.timestamp())}" if m.photo_at else None}
            for m in family
            if m.id != elder.id and m.role != Role.CHILD and m.phone
        ],
        "greetings": greetings.todays(session, elder, now),
        "messages": [{"id": c.id, "from": names.get(c.recorded_by_id), "text": c.text, "has_audio": bool(c.audio_path)} for c in clips],
    }
