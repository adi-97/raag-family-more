from contextlib import contextmanager
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import family_or_404, get_now, get_session, member_in_family, owned_or_404
from app.languages import Language
from app.models import ADULT_ROLES, Approval, Member, Need, NeedStatus, Role, Shop
from app.schemas import trimmed
from app.services import orders
from app.services import needs
from app.services.needs import create_need

router = APIRouter(prefix="/v1/families", tags=["orders"])


class ShopIn(BaseModel):
    elder_id: int
    name: trimmed(120)
    phone: str = Field(min_length=3, max_length=32)
    language: Language
    categories: list[str] = Field(min_length=1)
    cash_on_delivery: bool = True
    consented: bool = False


class NeedIn(BaseModel):
    member_id: int
    text: trimmed(500)
    category: str | None = Field(default=None, max_length=40)
    suggested_action: str | None = Field(default=None, max_length=40)


class ClaimIn(BaseModel):
    member_id: int


class NeedStatusIn(BaseModel):
    status: NeedStatus
    member_id: int | None = None


class ItemIn(BaseModel):
    name: trimmed(80)
    qty: int = Field(ge=1, le=50)


class OrderIn(BaseModel):
    elder_id: int
    shop_id: int
    items: list[ItemIn] = Field(min_length=1)
    price_limit_paise: int = Field(gt=0)
    need_id: int | None = None
    elder_confirmed: bool = False


class DecisionIn(BaseModel):
    member_id: int


@contextmanager
def guarded():
    try:
        yield
    except orders.OrderError as exc:
        raise HTTPException(exc.status, exc.detail) from exc


def _elder(session: Session, family_id: int, member_id: int) -> Member:
    member = member_in_family(session, family_id, member_id)
    if member.role != Role.ELDER:
        raise HTTPException(422, "this needs an elder")
    return member


def _owned(session: Session, model, family_id: int, row_id: int | None, label: str):
    return owned_or_404(session, model, row_id, family_id, f"{label} not found")


def _adult(session: Session, family_id: int, member_id: int) -> Member:
    member = member_in_family(session, family_id, member_id)
    if member.role not in ADULT_ROLES:
        raise HTTPException(403, "only a family adult can do this")
    return member


def _load_approval(session: Session, family_id: int, approval_id: int, now: datetime) -> Approval:
    orders.expire_due(session, now)
    session.commit()
    return _owned(session, Approval, family_id, approval_id, "approval")


@router.post("/{family_id}/shops", status_code=201)
def add_shop(family_id: int, body: ShopIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    elder = _elder(session, family_id, body.elder_id)
    shop = Shop(family_id=family_id, created_at=now, **{**body.model_dump(), "elder_id": elder.id})
    session.add(shop)
    session.commit()
    return orders.shop_out(shop)


@router.get("/{family_id}/shops")
def list_shops(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    return [orders.shop_out(s) for s in session.scalars(select(Shop).where(Shop.family_id == family_id).order_by(Shop.id))]


@router.get("/{family_id}/needs")
def list_needs(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    return orders.family_needs(session, family_id)


@router.post("/{family_id}/needs", status_code=201)
def add_need(family_id: int, body: NeedIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    elder = _elder(session, family_id, body.member_id)
    need = create_need(session, elder, body.text, now, body.category, body.suggested_action)
    session.commit()
    return orders.need_out(need, {elder.id: elder.name})


@router.post("/{family_id}/needs/{need_id}/claim")
def claim_need(family_id: int, need_id: int, body: ClaimIn, session: Session = Depends(get_session)):
    need = _owned(session, Need, family_id, need_id, "need")
    helper = _adult(session, family_id, body.member_id)
    if need.claimed_by_id not in (None, helper.id):
        raise HTTPException(409, "someone else is already handling this")
    need.claimed_by_id = helper.id
    session.commit()
    return {"id": need.id, "claimed_by_id": need.claimed_by_id}


@router.post("/{family_id}/needs/{need_id}/status")
def set_need_status(family_id: int, need_id: int, body: NeedStatusIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    need = _owned(session, Need, family_id, need_id, "need")
    by = member_in_family(session, family_id, body.member_id) if body.member_id is not None else None
    needs.set_status(session, need, body.status, now, by.id if by else None)
    session.commit()
    return {"id": need.id, "status": need.status, "resolved_at_ist": orders.need_out(need, {})["resolved_at_ist"]}


@router.get("/{family_id}/orders")
def list_orders(family_id: int, session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    return orders.family_orders(session, family_id)


@router.post("/{family_id}/orders", status_code=201)
def add_order(family_id: int, body: OrderIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    elder = _elder(session, family_id, body.elder_id)
    shop = _owned(session, Shop, family_id, body.shop_id, "shop")
    need = _owned(session, Need, family_id, body.need_id, "need") if body.need_id is not None else None
    with guarded():
        order = orders.create_order(
            session, elder, shop, [i.model_dump() for i in body.items], body.price_limit_paise, need, body.elder_confirmed, now
        )
    session.commit()
    return orders.order_out(session, order)


@router.post("/{family_id}/approvals/{approval_id}/approve")
def approve(family_id: int, approval_id: int, body: DecisionIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    approval = _load_approval(session, family_id, approval_id, now)
    member = member_in_family(session, family_id, body.member_id)
    with guarded():
        order = orders.approve(session, approval, member, now)
    session.commit()
    return orders.order_out(session, order)


@router.post("/{family_id}/approvals/{approval_id}/reject")
def reject(family_id: int, approval_id: int, body: DecisionIn, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    approval = _load_approval(session, family_id, approval_id, now)
    member = member_in_family(session, family_id, body.member_id)
    with guarded():
        order = orders.reject(session, approval, member, now)
    session.commit()
    return orders.order_out(session, order)
