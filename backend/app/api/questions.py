from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_now, get_session, refused
from app.api.kids import BASE, OWN, _kid
from app.files import stored_file
from app.models import KidQuestion, Story, StoryClip
from app.services import kids_corner as corner
from app.services import questions as service
from app.timeutil import ist_iso

router = APIRouter(tags=["kid questions"])
STORY_KINDS = ("story", "bedtime")


class QuestionIn(BaseModel):
    text: str = Field(min_length=1, max_length=service.MAX_CHARS)


def _in_child_language(story: Story, language: str) -> str | None:
    return None if story.language == language else story.translated_text


def _question_out(session: Session, question: KidQuestion, language: str) -> dict:
    story = session.get(Story, question.story_id) if question.story_id else None
    return {
        "id": question.id,
        "text": question.text,
        "status": question.status,
        "answer": story.text if story else None,
        "answer_translated": _in_child_language(story, language) if story else None,
        "story_id": question.story_id,
        "created_at_ist": ist_iso(question.created_at),
    }


@router.get(BASE + "/questions")
@router.get(OWN + "/questions")
def list_questions(kid: corner.Kid = Depends(_kid), session: Session = Depends(get_session)):
    if kid.elder is not None:
        service.release_stale(session, kid.elder.id)
        session.commit()
    language = kid.child.language
    return {
        "starters": service.starters_for(language),
        "questions": [_question_out(session, q, language) for q in service.questions_of(session, kid.child.id)],
    }


@router.post(BASE + "/questions", status_code=201)
@router.post(OWN + "/questions", status_code=201)
def ask_question(body: QuestionIn, kid: corner.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    with refused(session, corner.KidError):
        question = service.ask(session, kid.child, body.text, now)
    out = _question_out(session, question, kid.child.language)
    session.commit()
    return out


@router.delete(BASE + "/questions/{question_id}", status_code=204)
@router.delete(OWN + "/questions/{question_id}", status_code=204)
def delete_question(question_id: int, kid: corner.Kid = Depends(_kid), session: Session = Depends(get_session)):
    with refused(session, corner.KidError):
        service.remove(session, kid, question_id)
    session.commit()
    return Response(status_code=204)


def _visible(session: Session, kid: corner.Kid, story_id: int) -> Story:
    story = session.get(Story, story_id)
    hidden = kid.elder is None or story is None or story.elder_id != kid.elder.id or story.kind not in STORY_KINDS
    if hidden or story.for_child_id not in (None, kid.child.id):
        raise HTTPException(404, "story not found")
    return story


@router.get(BASE + "/stories")
@router.get(OWN + "/stories")
def kid_stories(kid: corner.Kid = Depends(_kid), session: Session = Depends(get_session)):
    if kid.elder is None:
        return []
    rows = session.scalars(
        select(Story)
        .where(Story.elder_id == kid.elder.id, Story.kind.in_(STORY_KINDS), or_(Story.for_child_id == kid.child.id, Story.for_child_id.is_(None)))
        .order_by(Story.created_at.desc(), Story.id.desc())
    )
    return [_story_card(session, story, kid.child.language) for story in rows]


def _story_card(session: Session, story: Story, language: str) -> dict:
    clip = session.get(StoryClip, story.id)
    return {
        "id": story.id,
        "question": story.question,
        "text": story.text,
        "translated_text": _in_child_language(story, language),
        "has_audio": clip is not None,
        "seconds": clip.seconds if clip else None,
        "played": story.played_at is not None,
        "created_at_ist": ist_iso(story.created_at),
    }


@router.get(BASE + "/stories/{story_id}/audio")
@router.get(OWN + "/stories/{story_id}/audio")
def kid_story_audio(story_id: int, kid: corner.Kid = Depends(_kid), session: Session = Depends(get_session)):
    story = _visible(session, kid, story_id)
    clip = session.get(StoryClip, story.id)
    if clip is None:
        raise HTTPException(404, "no recording")
    return stored_file(clip.data, clip.content_type)


@router.post(BASE + "/stories/{story_id}/played")
@router.post(OWN + "/stories/{story_id}/played")
def kid_story_played(story_id: int, kid: corner.Kid = Depends(_kid), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    story = _visible(session, kid, story_id)
    story.played_at = story.played_at or now
    session.commit()
    return {"played": True}
