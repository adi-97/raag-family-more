from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family
from app.timeutil import ist_iso
from app.api.link import elder_for_token
from app.languages import Language
from app.model_log import work_slip
from app.models import Postcard, Story
from app.services import closeness as service

router = APIRouter(tags=["closeness"])


class ConversationIn(BaseModel):
    elder_id: int
    with_member_id: int
    kind: Literal["call", "video"]


class PostcardIn(BaseModel):
    from_member_id: int
    to_member_id: int
    text: str = Field(min_length=1, max_length=2000)
    recorded_by_id: int | None = None


class MilestoneIn(BaseModel):
    from_member_id: int
    to_member_id: int
    about_child_id: int
    text: str = Field(min_length=1, max_length=2000)


class CallIn(BaseModel):
    member_id: int


class ChatIn(BaseModel):
    text: str = Field(max_length=500)
    language: Language | None = None


def _refuse(error: service.ClosenessError) -> HTTPException:
    return HTTPException(422, str(error))


def _owned(session: Session, model, family_id: int, row_id: int):
    row = session.get(model, row_id)
    if row is None or row.family_id != family_id:
        raise HTTPException(404, "not found")
    return row


@router.post("/v1/families/{family_id}/conversations", status_code=201)
def add_conversation(family_id: int, body: ConversationIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    elder = member_in_family(session, family_id, body.elder_id)
    other = member_in_family(session, family_id, body.with_member_id)
    try:
        conversation = service.log_conversation(session, elder, other, body.kind, now)
    except service.ClosenessError as error:
        raise _refuse(error) from error
    session.commit()
    return {
        "id": conversation.id,
        "elder_id": elder.id,
        "with_member_id": other.id,
        "kind": conversation.kind,
        "at_ist": ist_iso(conversation.at),
    }


@router.post("/v1/families/{family_id}/postcards", status_code=201)
def add_postcard(family_id: int, body: PostcardIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    sender = member_in_family(session, family_id, body.from_member_id)
    recipient = member_in_family(session, family_id, body.to_member_id)
    recorder = member_in_family(session, family_id, body.recorded_by_id) if body.recorded_by_id else None
    try:
        card = service.send_postcard(session, sender, recipient, body.text, now, recorder)
    except service.ClosenessError as error:
        raise _refuse(error) from error
    session.commit()
    return service.postcard_out(card, service.names_of(session, family_id))


@router.post("/v1/families/{family_id}/milestones", status_code=201)
def add_milestone(family_id: int, body: MilestoneIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    sender = member_in_family(session, family_id, body.from_member_id)
    recipient = member_in_family(session, family_id, body.to_member_id)
    child = member_in_family(session, family_id, body.about_child_id)
    try:
        card = service.send_milestone(session, sender, recipient, child, body.text, now)
    except service.ClosenessError as error:
        raise _refuse(error) from error
    session.commit()
    return service.postcard_out(card, service.names_of(session, family_id))


@router.get("/v1/families/{family_id}/postcards")
def list_postcards(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    names = service.names_of(session, family_id)
    cards = session.scalars(select(Postcard).where(Postcard.family_id == family_id).order_by(Postcard.created_at.desc(), Postcard.id.desc()))
    return [service.postcard_out(c, names) for c in cards]


@router.get("/v1/families/{family_id}/stories")
def list_stories(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    names = service.names_of(session, family_id)
    stories = session.scalars(select(Story).where(Story.family_id == family_id).order_by(Story.created_at.desc(), Story.id.desc()))
    return [service.story_out(s, names) for s in stories]


@router.post("/v1/families/{family_id}/stories/{story_id}/played")
def story_played(family_id: int, story_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    story = _owned(session, Story, family_id, story_id)
    story.played_at = story.played_at or now
    session.commit()
    return service.story_out(story, service.names_of(session, family_id))


@router.get("/v1/link/{token}/contacts")
def link_contacts(token: str, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    return [service.contact_out(m) for m in service.contacts_of(session, elder)]


@router.post("/v1/link/{token}/call")
def link_call(token: str, body: CallIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    member = member_in_family(session, elder.family_id, body.member_id)
    try:
        result = service.start_call(session, elder, member, now)
    except service.ClosenessError as error:
        raise _refuse(error) from error
    session.commit()
    return result


@router.post("/v1/link/{token}/chat")
def link_chat(token: str, body: ChatIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    with work_slip() as slip:
        reply = service.chat_reply(session, elder, body.text, now, body.language)
    session.commit()
    return {**reply, "work_slip": slip}


@router.get("/v1/link/{token}/postcards")
def link_postcards(token: str, session: Session = Depends(get_session)):
    elder = elder_for_token(session, token)
    names = service.names_of(session, elder.family_id)
    return [service.postcard_out(c, names) for c in service.postcards_for(session, elder.id)]


@router.post("/v1/link/{token}/postcards/{postcard_id}/heard")
def link_postcard_heard(token: str, postcard_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    elder = elder_for_token(session, token)
    card = session.get(Postcard, postcard_id)
    if card is None or card.to_member_id != elder.id:
        raise HTTPException(404, "message not found")
    service.mark_heard(card, now)
    session.commit()
    return service.postcard_out(card, service.names_of(session, elder.family_id))
