from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family
from app.files import from_data_url
from app.models import MedicalDocument, Role
from app.services import documents

router = APIRouter(prefix="/v1/families/{family_id}/documents", tags=["documents"])


class DocumentIn(BaseModel):
    member_id: int
    kind: str = Field(max_length=24)
    filename: str = Field(default="document", max_length=200)
    file: str = Field(min_length=16, max_length=documents.MAX_BYTES * 2)


def _document(session: Session, family_id: int, document_id: int) -> MedicalDocument:
    doc = session.get(MedicalDocument, document_id)
    if doc is None or doc.family_id != family_id:
        raise HTTPException(404, "document not found")
    return doc


@router.get("")
def list_documents(family_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    out = documents.listed(session, family_id, now)
    session.commit()
    return out


@router.post("", status_code=201)
def add_document(family_id: int, body: DocumentIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    member = member_in_family(session, family_id, body.member_id)
    if member.role == Role.CHILD:
        raise HTTPException(422, "documents are kept for adults and elders")
    try:
        doc = documents.upload(session, member, body.kind, body.filename, from_data_url(body.file), now)
    except ValueError as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, documents.DocumentError) else "the file could not be read") from exc
    session.commit()
    return documents.doc_out(session, doc)


@router.get("/{document_id}/file")
def document_file(family_id: int, document_id: int, session: Session = Depends(get_session)):
    doc = _document(session, family_id, document_id)
    if not doc.data:
        raise HTTPException(404, "no file kept for this document")
    return Response(doc.data, media_type=doc.content_type, headers={"Cache-Control": "private, no-store"})


@router.post("/{document_id}/explain", status_code=201)
def explain_document(family_id: int, document_id: int, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    doc = _document(session, family_id, document_id)
    try:
        card = documents.explain(session, doc, now)
    except documents.DocumentError as exc:
        raise HTTPException(409, str(exc)) from exc
    session.commit()
    return {"postcard_id": card.id, "text": card.original_text, "translated": card.translated_text}


@router.delete("/{document_id}", status_code=204)
def delete_document(family_id: int, document_id: int, session: Session = Depends(get_session)):
    session.delete(_document(session, family_id, document_id))
    session.commit()
