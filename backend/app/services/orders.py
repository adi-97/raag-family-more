import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.alerts import create_alert
from app.timeutil import ist_iso
from app.calls.registry import CallResult, register_purpose, register_tool, run_tools
from app.calls.service import address_of, caregiver, new_call
from app.models import (
    ADULT_ROLES,
    Alert,
    AlertLevel,
    Approval,
    ApprovalStatus,
    Call,
    Channel,
    FamilySettings,
    Member,
    Need,
    NeedStatus,
    Order,
    OrderState,
    Role,
    Shop,
)
from app.notifications import notify, rupees
from app.policy import blocked_reason, helper_name, window_for
from app.reminders.acks import Ack, classify
from app.reminders.call_policy import deliver_time
from app.scheduler import register_periodic
from app.services.needs import set_status as set_need_status
from app.services import dashboard, demo
from app.timeutil import ist_at, ist_date

ORDER_CONFIRM = "order_confirm"
SHOP_ORDER = "shop_order"
ORDER_UPDATE = "order_update"
DELIVERY_FOLLOWUP = "delivery_followup"

APPROVAL_TTL = timedelta(minutes=60)
FOLLOWUP_AT = time(10, 0)
ANSWER_KEY = 0
GAVE_UP_OUTCOMES = ("no_answer", "failed")

TRANSITIONS: dict[str, set[str]] = {
    OrderState.REQUESTED: {OrderState.AWAITING_FAMILY, OrderState.APPROVED, OrderState.DECLINED},
    OrderState.AWAITING_FAMILY: {OrderState.APPROVED, OrderState.DECLINED},
    OrderState.APPROVED: {OrderState.CALLING_SHOP, OrderState.FAILED},
    OrderState.CALLING_SHOP: {OrderState.PLACED, OrderState.AWAITING_FAMILY, OrderState.FAILED},
    OrderState.PLACED: {OrderState.DELIVERED, OrderState.NOT_DELIVERED},
    OrderState.DELIVERED: set(),
    OrderState.NOT_DELIVERED: set(),
    OrderState.DECLINED: set(),
    OrderState.FAILED: set(),
}

NEED_AFTER = {OrderState.DELIVERED: NeedStatus.HANDLED}
MAX_LISTED = 50


class OrderError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class Quote:
    available: bool
    price_paise: int = 0
    eta_minutes: int = 0


def move(order: Order, state: str, now: datetime) -> None:
    if state not in TRANSITIONS[order.state]:
        raise OrderError(409, f"order cannot go from {order.state} to {state}")
    order.state = state
    order.updated_at = now


def payload_hash(order: Order) -> str:
    payload = {"order_id": order.id, "shop_id": order.shop_id, "items": order.items, "price_limit_paise": order.price_limit_paise}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def items_text(items: list[dict]) -> str:
    return ", ".join(f"{i['qty']} {i['name']}" for i in items)


def swap_status(session: Session, approval_id: int, old: str, new: str, **values) -> bool:
    result = session.execute(
        update(Approval).where(Approval.id == approval_id, Approval.status == old).values(status=new, **values)
    )
    return result.rowcount == 1


def order_of(session: Session, call: Call) -> Order:
    return session.get(Order, call.context["order_id"])


def elder_of(session: Session, order: Order) -> Member:
    return session.get(Member, order.elder_id)


def owner_name(session: Session, family_id: int) -> str | None:
    owner = caregiver(session, family_id)
    return owner.name if owner else None


def plan_call(session: Session, order: Order, purpose: str, at: datetime, to_phone: str | None = None, **context) -> Call:
    elder = elder_of(session, order)
    when = deliver_time(at, False, window_for(elder))
    return new_call(session, elder, purpose, when, context={"order_id": order.id, **context}, to_phone=to_phone)


def plan_shop_call(session: Session, order: Order, tried: list[int], now: datetime) -> Call:
    shop = session.get(Shop, order.shop_id)
    return plan_call(session, order, SHOP_ORDER, now, to_phone=shop.phone, tried=tried)


def set_need(session: Session, order: Order, status: str, now: datetime) -> None:
    need = session.get(Need, order.need_id) if order.need_id else None
    if need is not None:
        set_need_status(session, need, status, now)


def close_order(session: Session, order: Order, state: str, now: datetime, note: str | None = None, need_status: str | None = None) -> None:
    move(order, state, now)
    order.note = note
    set_need(session, order, need_status or NEED_AFTER.get(state, NeedStatus.OPEN), now)


def alert_family(session: Session, order: Order, level: str, kind: str, text: str, key: str | None = None, now: datetime | None = None) -> Alert:
    return create_alert(session, order.family_id, order.elder_id, level, kind, text, f"{kind}:{key or order.id}", now)


def fail_order(session: Session, order: Order, reason: str, now: datetime) -> None:
    shop = session.get(Shop, order.shop_id)
    close_order(session, order, OrderState.FAILED, now, reason)
    alert_family(
        session,
        order,
        AlertLevel.ACTION,
        "order_failed",
        f"Could not place {address_of(elder_of(session, order))}'s order ({items_text(order.items)}): {reason}. "
        f"Call {shop.name} on {shop.phone}, or order from your own app?",
        now=now,
    )


def standing_total(session: Session, family_id: int, now: datetime) -> int:
    start = ist_at(ist_date(now), time(0))
    rows = session.scalars(
        select(Approval).where(
            Approval.family_id == family_id,
            Approval.standing.is_(True),
            Approval.created_at >= start,
            Approval.created_at < start + timedelta(days=1),
        )
    )
    return sum(a.price_limit_paise for a in rows)


def fits_standing(session: Session, order: Order, now: datetime) -> bool:
    settings = session.get(FamilySettings, order.family_id)
    limit = settings.standing_limit_paise if settings else 0
    return standing_total(session, order.family_id, now) + order.price_limit_paise <= limit


def submit_for_approval(session: Session, order: Order, now: datetime, allow_standing: bool = True) -> Approval:
    standing = allow_standing and fits_standing(session, order, now)
    approval = Approval(
        family_id=order.family_id,
        order_id=order.id,
        payload_hash=payload_hash(order),
        price_limit_paise=order.price_limit_paise,
        status=ApprovalStatus.APPROVED if standing else ApprovalStatus.OPEN,
        standing=standing,
        created_at=now,
        expires_at=now + APPROVAL_TTL,
        decided_at=now if standing else None,
    )
    session.add(approval)
    session.flush()
    order.approval_id = approval.id
    if standing:
        start_shop_calls(session, order, now)
    else:
        ask_family(session, order, approval, now)
    return approval


def ask_family(session: Session, order: Order, approval: Approval, now: datetime) -> None:
    move(order, OrderState.AWAITING_FAMILY, now)
    shop = session.get(Shop, order.shop_id)
    elder = elder_of(session, order)
    text = (
        f"{address_of(elder)} would like {items_text(order.items)} from {shop.name}, "
        f"about {rupees(order.price_limit_paise)}, cash on delivery. Approve?"
    )
    alert_family(session, order, AlertLevel.ACTION, "approval", text, str(approval.id), now=now)


def start_shop_calls(session: Session, order: Order, now: datetime) -> None:
    move(order, OrderState.APPROVED, now)
    plan_shop_call(session, order, [order.shop_id], now)


def confirm_by_elder(session: Session, order: Order, now: datetime) -> None:
    order.elder_confirmed = True
    submit_for_approval(session, order, now)


def decline_by_elder(session: Session, order: Order, now: datetime) -> None:
    close_order(session, order, OrderState.DECLINED, now, "elder declined", NeedStatus.DECLINED)


def drop_unconfirmed(session: Session, order: Order, now: datetime) -> None:
    close_order(session, order, OrderState.DECLINED, now, "elder did not confirm")
    alert_family(
        session,
        order,
        AlertLevel.INFO,
        "order_unconfirmed",
        f"{address_of(elder_of(session, order))} did not confirm the order of {items_text(order.items)}, so it was not placed.",
        now=now,
    )


def settle_confirmation(session: Session, order: Order, ack: str, now: datetime) -> None:
    if order.state != OrderState.REQUESTED:
        return
    if ack == Ack.DONE:
        confirm_by_elder(session, order, now)
    elif ack == Ack.NO:
        decline_by_elder(session, order, now)
    else:
        drop_unconfirmed(session, order, now)


def expire_due(session: Session, now: datetime) -> None:
    due = session.scalars(select(Approval).where(Approval.status == ApprovalStatus.OPEN, Approval.expires_at <= now)).all()
    for approval in due:
        approval.status = ApprovalStatus.EXPIRED
        order = session.get(Order, approval.order_id)
        if order.state != OrderState.AWAITING_FAMILY:
            continue
        close_order(session, order, OrderState.DECLINED, now, "approval expired")
        shop = session.get(Shop, order.shop_id)
        alert_family(
            session,
            order,
            AlertLevel.INFO,
            "approval_expired",
            f"The order of {items_text(order.items)} from {shop.name} expired without approval.",
            str(approval.id),
            now=now,
        )


def require_decider(member: Member) -> None:
    if member.role not in ADULT_ROLES:
        raise OrderError(403, "only a family adult can decide on an order")


def require_open(approval: Approval) -> None:
    if approval.status == ApprovalStatus.EXPIRED:
        raise OrderError(409, "approval_expired")
    if approval.status != ApprovalStatus.OPEN:
        raise OrderError(409, f"approval is already {approval.status}")


def approve(session: Session, approval: Approval, member: Member, now: datetime) -> Order:
    require_decider(member)
    require_open(approval)
    order = session.get(Order, approval.order_id)
    if payload_hash(order) != approval.payload_hash:
        raise OrderError(409, "approval_mismatch")
    if not swap_status(session, approval.id, ApprovalStatus.OPEN, ApprovalStatus.APPROVED, decided_by_id=member.id, decided_at=now):
        raise OrderError(409, "approval is no longer open")
    start_shop_calls(session, order, now)
    return order


def reject(session: Session, approval: Approval, member: Member, now: datetime) -> Order:
    require_decider(member)
    require_open(approval)
    order = session.get(Order, approval.order_id)
    swap_status(session, approval.id, ApprovalStatus.OPEN, ApprovalStatus.REJECTED, decided_by_id=member.id, decided_at=now)
    close_order(session, order, OrderState.DECLINED, now, f"rejected by {member.name}")
    return order


def claim_approval(session: Session, order: Order, now: datetime) -> str | None:
    approval = session.get(Approval, order.approval_id) if order.approval_id else None
    if approval is None or payload_hash(order) != approval.payload_hash:
        return "approval_mismatch"
    if not swap_status(session, approval.id, ApprovalStatus.APPROVED, ApprovalStatus.USED, used_at=now):
        return "approval_not_available"
    move(order, OrderState.CALLING_SHOP, now)
    order.address_shared_at = order.address_shared_at or now
    return None


def still_covered(session: Session, order: Order) -> bool:
    approval = session.get(Approval, order.approval_id) if order.approval_id else None
    return bool(approval and approval.status == ApprovalStatus.USED and approval.price_limit_paise == order.price_limit_paise)


def next_shop(session: Session, order: Order, tried: list[int]) -> Shop | None:
    current = session.get(Shop, order.shop_id)
    candidates = session.scalars(
        select(Shop).where(Shop.elder_id == order.elder_id, Shop.consented.is_(True), Shop.id.not_in(tried)).order_by(Shop.id)
    )
    return next((s for s in candidates if set(s.categories) & set(current.categories)), None)


def fallback_or_fail(session: Session, order: Order, call: Call, reason: str, now: datetime) -> None:
    tried = call.context.get("tried", [order.shop_id])
    shop = next_shop(session, order, tried)
    if shop is None:
        fail_order(session, order, reason, now)
        return
    order.shop_id = shop.id
    plan_shop_call(session, order, [*tried, shop.id], now)


def reprice(session: Session, order: Order, quote: Quote, now: datetime) -> None:
    shop = session.get(Shop, order.shop_id)
    order.quoted_price_paise = quote.price_paise
    order.note = f"{shop.name} quoted {rupees(quote.price_paise)}, above the approved {rupees(order.price_limit_paise)}"
    order.price_limit_paise = quote.price_paise
    submit_for_approval(session, order, now, allow_standing=False)


def place(session: Session, order: Order, quote: Quote, now: datetime) -> None:
    order.quoted_price_paise = quote.price_paise
    order.delivery_eta_minutes = quote.eta_minutes
    move(order, OrderState.PLACED, now)
    plan_call(session, order, ORDER_UPDATE, now)
    next_day = ist_date(now) + timedelta(days=1)
    plan_call(session, order, DELIVERY_FOLLOWUP, ist_at(next_day, FOLLOWUP_AT))
    owner = caregiver(session, order.family_id)
    if owner:
        shop = session.get(Shop, order.shop_id)
        text = f"{shop.name} will deliver {items_text(order.items)} for {rupees(quote.price_paise)} in about {quote.eta_minutes} minutes."
        notify(session, order.family_id, owner.id, text, now)


def settle_quote(session: Session, order: Order, call: Call, quote: Quote, now: datetime) -> None:
    if not quote.available:
        fallback_or_fail(session, order, call, "the shop does not have the items", now)
    elif quote.price_paise > order.price_limit_paise:
        reprice(session, order, quote, now)
    else:
        place(session, order, quote, now)


def parse_quote(args: dict) -> Quote | None:
    available = args.get("available", True)
    if not isinstance(available, bool):
        return None
    if not available:
        return Quote(False)
    price, eta = args.get("price_paise"), args.get("eta_minutes")
    valid = all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in (price, eta))
    return Quote(True, price, eta) if valid else None


def quote_tool(session: Session, call: Call, event, args: dict, now: datetime) -> None:
    if call.purpose != SHOP_ORDER or call.context.get("quoted"):
        return
    order = order_of(session, call)
    quote = parse_quote(args)
    if order.state != OrderState.CALLING_SHOP or quote is None:
        return
    call.context = {**call.context, "quoted": True}
    settle_quote(session, order, call, quote, now)


def confirm_order_tool(session: Session, call: Call, event, args: dict, now: datetime) -> None:
    order_id = args.get("order_id")
    order = session.get(Order, order_id) if isinstance(order_id, int) else None
    answers = {"yes": Ack.DONE, "no": Ack.NO}
    ack = answers.get(args.get("answer"))
    if order and order.family_id == call.family_id and order.elder_id == call.member_id and ack:
        settle_confirmation(session, order, ack, now)


def settle_delivery(session: Session, order: Order, ack: str, now: datetime) -> None:
    if order.state != OrderState.PLACED:
        return
    elder = elder_of(session, order)
    shop = session.get(Shop, order.shop_id)
    if ack == Ack.DONE:
        close_order(session, order, OrderState.DELIVERED, now)
    elif ack == Ack.NO:
        close_order(session, order, OrderState.NOT_DELIVERED, now, "not delivered")
        text = f"{address_of(elder)} says the order from {shop.name} has not arrived. Call the shop on {shop.phone}?"
        alert_family(session, order, AlertLevel.ACTION, "not_delivered", text, now=now)
    else:
        text = f"Could not confirm whether {address_of(elder)}'s order from {shop.name} arrived. Call {address_of(elder)}?"
        alert_family(session, order, AlertLevel.ACTION, "delivery_unconfirmed", text, now=now)


def reply_ack(result: CallResult) -> str:
    return classify(result.replies.get(ANSWER_KEY))


def greeting(session: Session, elder: Member) -> str:
    return f"Namaste {address_of(elder)}. This is {helper_name(owner_name(session, elder.family_id))}, a computer assistant."


class OrderCallPurpose:
    name = ""
    max_attempts = 2
    states: tuple[str, ...] = ()

    def blocked(self, session: Session, call: Call, now: datetime) -> str | None:
        elder = session.get(Member, call.member_id)
        return blocked_reason(elder, Channel.CALL, ist_date(now)) or self.order_reason(session, order_of(session, call), now)

    def order_reason(self, session: Session, order: Order, now: datetime) -> str | None:
        return None if order.state in self.states else "order_closed"

    def build_script(self, session: Session, call: Call) -> dict:
        raise NotImplementedError

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        return None

    def may_retry(self, session: Session, call: Call, at: datetime) -> bool:
        order = order_of(session, call)
        return order.state in self.states and window_for(elder_of(session, order)).contains(at)

    def on_retry(self, session: Session, old: Call, new: Call) -> None:
        return None

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        return None


class OrderConfirmPurpose(OrderCallPurpose):
    name = ORDER_CONFIRM
    states = (OrderState.REQUESTED,)

    def build_script(self, session: Session, call: Call) -> dict:
        order = order_of(session, call)
        elder = elder_of(session, order)
        shop = session.get(Shop, order.shop_id)
        question = f"Shall I order {items_text(order.items)} from {shop.name} for about {rupees(order.price_limit_paise)}?"
        return {
            "language": elder.language,
            "greeting": greeting(session, elder),
            "prompt": question,
            "expects_answer": True,
            "reply_key": ANSWER_KEY,
        }

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        run_tools(session, call, None, result, now)
        settle_confirmation(session, order_of(session, call), reply_ack(result), now)

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        order = order_of(session, call)
        if order.state == OrderState.REQUESTED:
            drop_unconfirmed(session, order, now)


class ShopOrderPurpose(OrderCallPurpose):
    name = SHOP_ORDER
    states = (OrderState.CALLING_SHOP,)

    def order_reason(self, session: Session, order: Order, now: datetime) -> str | None:
        if not session.get(Shop, order.shop_id).consented:
            return "shop_not_consented"
        if order.state == OrderState.APPROVED:
            return claim_approval(session, order, now)
        if order.state == OrderState.CALLING_SHOP and still_covered(session, order):
            return None
        return "order_not_approved"

    def build_script(self, session: Session, call: Call) -> dict:
        order = order_of(session, call)
        elder = elder_of(session, order)
        shop = session.get(Shop, order.shop_id)
        script = {
            "language": shop.language,
            "greeting": f"Namaste. This is {helper_name(owner_name(session, order.family_id))}, a computer assistant, calling to place an order for {address_of(elder)}.",
            "customer": address_of(elder),
            "items": order.items,
            "ask": ["price_paise", "eta_minutes", "available"],
            "payment": "cash on delivery",
            "tool": "quote",
        }
        if order.state == OrderState.CALLING_SHOP and elder.address:
            script["delivery_address"] = elder.address
        return script

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        run_tools(session, call, None, result, now)
        order = order_of(session, call)
        if order.state == OrderState.CALLING_SHOP and not call.context.get("quoted"):
            fallback_or_fail(session, order, call, "the shop gave no price", now)

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        order = order_of(session, call)
        if order.state == OrderState.CALLING_SHOP and outcome in GAVE_UP_OUTCOMES:
            fallback_or_fail(session, order, call, "the shop did not answer", now)
        elif order.state in (OrderState.APPROVED, OrderState.CALLING_SHOP):
            fail_order(session, order, f"the call could not be made ({outcome})", now)


class OrderUpdatePurpose(OrderCallPurpose):
    name = ORDER_UPDATE
    states = (OrderState.PLACED,)

    def build_script(self, session: Session, call: Call) -> dict:
        order = order_of(session, call)
        elder = elder_of(session, order)
        when = f"in about {order.delivery_eta_minutes} minutes" if order.delivery_eta_minutes else "soon"
        owner = owner_name(session, order.family_id) or "Your family"
        message = f"Your {items_text(order.items)} is coming {when}. {owner} ordered it for you."
        return {"language": elder.language, "greeting": greeting(session, elder), "message": message, "expects_answer": False}


class DeliveryFollowupPurpose(OrderCallPurpose):
    name = DELIVERY_FOLLOWUP
    states = (OrderState.PLACED,)

    def build_script(self, session: Session, call: Call) -> dict:
        order = order_of(session, call)
        elder = elder_of(session, order)
        shop = session.get(Shop, order.shop_id)
        prompt = f"Did your order of {items_text(order.items)} from {shop.name} arrive?"
        return {
            "language": elder.language,
            "greeting": greeting(session, elder),
            "prompt": prompt,
            "expects_answer": True,
            "reply_key": ANSWER_KEY,
        }

    def on_answered(self, session: Session, call: Call, result: CallResult, now: datetime) -> None:
        settle_delivery(session, order_of(session, call), reply_ack(result), now)

    def on_gave_up(self, session: Session, call: Call, outcome: str, now: datetime) -> None:
        if outcome in GAVE_UP_OUTCOMES:
            settle_delivery(session, order_of(session, call), Ack.UNCLEAR, now)


def create_order(
    session: Session,
    elder: Member,
    shop: Shop,
    items: list[dict],
    price_limit_paise: int,
    need: Need | None,
    elder_confirmed: bool,
    now: datetime,
) -> Order:
    if elder.role != Role.ELDER:
        raise OrderError(422, "orders are placed for an elder")
    if shop.elder_id != elder.id or shop.family_id != elder.family_id:
        raise OrderError(422, "this shop is not saved for that elder")
    if not shop.consented:
        raise OrderError(422, "this shop has not agreed to take calls")
    if need is not None and need.member_id != elder.id:
        raise OrderError(422, "that need belongs to someone else")
    order = Order(
        family_id=elder.family_id,
        elder_id=elder.id,
        need_id=need.id if need else None,
        shop_id=shop.id,
        items=items,
        price_limit_paise=price_limit_paise,
        state=OrderState.REQUESTED,
        created_at=now,
        updated_at=now,
    )
    session.add(order)
    session.flush()
    if need is not None:
        need.status = NeedStatus.ORDERING
    if elder_confirmed:
        confirm_by_elder(session, order, now)
    else:
        plan_call(session, order, ORDER_CONFIRM, now)
    return order


def shop_out(shop: Shop) -> dict:
    return {
        "id": shop.id,
        "elder_id": shop.elder_id,
        "name": shop.name,
        "phone": shop.phone,
        "language": shop.language,
        "categories": shop.categories,
        "cash_on_delivery": shop.cash_on_delivery,
        "consented": shop.consented,
    }


def need_out(need: Need, names: dict[int, str]) -> dict:
    return {
        "id": need.id,
        "member_id": need.member_id,
        "member": names.get(need.member_id),
        "text": need.text,
        "category": need.category,
        "suggested_action": need.suggested_action,
        "status": need.status,
        "claimed_by_id": need.claimed_by_id,
        "claimed_by": names.get(need.claimed_by_id),
        "assigned_to_id": need.assigned_to_id,
        "assigned_to": names.get(need.assigned_to_id),
        "created_at_ist": ist_iso(need.created_at),
        "resolved_at_ist": ist_iso(need.resolved_at) if need.resolved_at else None,
    }


def approval_out(approval: Approval | None) -> dict | None:
    if approval is None:
        return None
    return {
        "id": approval.id,
        "status": approval.status,
        "standing": approval.standing,
        "price_limit_paise": approval.price_limit_paise,
        "expires_at_ist": ist_iso(approval.expires_at),
    }


def order_out(session: Session, order: Order) -> dict:
    shop = session.get(Shop, order.shop_id)
    approval = session.get(Approval, order.approval_id) if order.approval_id else None
    return {
        "id": order.id,
        "elder_id": order.elder_id,
        "need_id": order.need_id,
        "shop_id": shop.id,
        "shop": shop.name,
        "items": order.items,
        "state": order.state,
        "elder_confirmed": order.elder_confirmed,
        "price_limit_paise": order.price_limit_paise,
        "quoted_price_paise": order.quoted_price_paise,
        "delivery_eta_minutes": order.delivery_eta_minutes,
        "note": order.note,
        "approval": approval_out(approval),
        "created_at_ist": ist_iso(order.created_at),
    }


def family_needs(session: Session, family_id: int) -> list[dict]:
    names = {m.id: m.name for m in session.scalars(select(Member).where(Member.family_id == family_id))}
    rows = session.scalars(select(Need).where(Need.family_id == family_id, Need.shared.is_(True)).order_by(Need.id.desc()))
    return [need_out(n, names) for n in rows]


def family_orders(session: Session, family_id: int) -> list[dict]:
    rows = session.scalars(select(Order).where(Order.family_id == family_id).order_by(Order.id.desc()).limit(MAX_LISTED)).all()
    session.scalars(select(Shop).where(Shop.family_id == family_id)).all()
    approvals = [o.approval_id for o in rows if o.approval_id]
    if approvals:
        session.scalars(select(Approval).where(Approval.id.in_(approvals))).all()
    return [order_out(session, o) for o in rows]


def dashboard_section(session: Session, family_id: int, now: datetime) -> dict:
    return {"needs": family_needs(session, family_id), "orders": family_orders(session, family_id)}


def seed_shops(session: Session, seeded: demo.DemoFamily, now: datetime) -> None:
    amma = seeded.members["amma"]
    shops = [
        ("Sree Krishna Tiffins", "+910000000101", ["food"]),
        ("Lakshmi Medicals", "+910000000102", ["medicines"]),
        ("Udupi Grand", "+910000000103", ["food"]),
    ]
    session.add_all(
        Shop(
            family_id=seeded.family.id,
            elder_id=amma.id,
            name=name,
            phone=phone,
            language="ta-IN",
            categories=categories,
            cash_on_delivery=True,
            consented=True,
            created_at=now,
        )
        for name, phone, categories in shops
    )


def register() -> None:
    for purpose in (OrderConfirmPurpose(), ShopOrderPurpose(), OrderUpdatePurpose(), DeliveryFollowupPurpose()):
        register_purpose(purpose)
    register_tool("quote", quote_tool)
    register_tool("confirm_order", confirm_order_tool)
    register_periodic(expire_due)
    dashboard.register_section("orders", dashboard_section)
    demo.register_seeder(seed_shops)
