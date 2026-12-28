from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_session
from app.languages import Language, written_in
from app.models import Need
from app.services.translation import translate

router = APIRouter(tags=["needs"])
LIMIT = 30


def _translations(needs: list[tuple[int, str]], target: str) -> dict[int, str]:
    out = {}
    for need_id, text in needs:
        source = written_in(text, Language.ENGLISH.value)
        if source == target:
            continue
        found = translate(text, source, target).text
        if found:
            out[need_id] = found
    return out


@router.get("/v1/families/{family_id}/needs/in/{language}")
async def needs_in(family_id: int, language: Language, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    rows = session.execute(
        select(Need.id, Need.text).where(Need.family_id == family_id).order_by(Need.created_at.desc()).limit(LIMIT)
    ).all()
    found = await run_in_threadpool(_translations, [(r.id, r.text) for r in rows], language.value)
    return {"language": language.value, "texts": {str(k): v for k, v in found.items()}}
