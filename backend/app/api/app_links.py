from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_session
from app.models import AppLink
from app.services import app_links as svc

router = APIRouter(prefix="/v1/families", tags=["apps"])


class LinkIn(BaseModel):
    purpose: str = Field(max_length=24)
    app_key: str | None = Field(None, max_length=24)
    label: str | None = Field(None, min_length=1, max_length=60)
    url: str | None = Field(None, max_length=400, pattern=r"^https://[^\s<>\"]+$")


class MoveIn(BaseModel):
    position: int = Field(ge=0, le=50)


def _link(session: Session, family_id: int, link_id: int) -> AppLink:
    row = session.get(AppLink, link_id)
    if row is None or row.family_id != family_id:
        raise HTTPException(404, "app not found")
    return row


def _section(session: Session, family_id: int) -> dict:
    out = svc.view(session, family_id, svc.ensure_defaults(session, family_id))
    session.commit()
    return out


@router.get("/{family_id}/apps")
def list_apps(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    return _section(session, family_id)


@router.post("/{family_id}/apps", status_code=201)
def add_app(family_id: int, body: LinkIn, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    try:
        svc.add(session, family_id, body.purpose, body.app_key, body.label, body.url)
    except svc.AppLinkError as error:
        raise HTTPException(422, str(error)) from error
    return _section(session, family_id)


@router.post("/{family_id}/apps/{link_id}/move")
def move_app(family_id: int, link_id: int, body: MoveIn, session: Session = Depends(get_session)):
    svc.move(session, family_id, _link(session, family_id, link_id), body.position)
    return _section(session, family_id)


@router.delete("/{family_id}/apps/{link_id}")
def remove_app(family_id: int, link_id: int, session: Session = Depends(get_session)):
    svc.remove(session, family_id, _link(session, family_id, link_id))
    return _section(session, family_id)
