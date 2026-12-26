from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_session
from app.services import rota

router = APIRouter(prefix="/v1/families", tags=["rota"])


class RotaIn(BaseModel):
    area: str
    member_id: int | None = None


@router.get("/{family_id}/rota")
def get_rota(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    return rota.listed(session, family_id)


@router.put("/{family_id}/rota")
def put_rota(family_id: int, body: RotaIn, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    try:
        rota.assign(session, family_id, body.area, body.member_id)
    except rota.RotaError as error:
        raise HTTPException(422, str(error))
    session.commit()
    return rota.listed(session, family_id)
