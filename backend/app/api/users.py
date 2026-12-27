from datetime import datetime
from urllib.parse import urlsplit

import segno

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api import access
from app.api.deps import family_or_404, get_now, get_session, member_in_family, refused
from app.languages import Language
from app.models.core import Family, Member, Role
from app.models.users import AccountRole, FamilyInvite, FamilyMembership, UserAccount, UserSession
from app.schemas import trimmed
from app.services import users as svc

router = APIRouter(tags=["users"])

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    name: trimmed(120)
    email: str = Field(pattern=EMAIL_RE, max_length=180)
    password: str = Field(min_length=8, max_length=128)
    language: Language = Language.ENGLISH
    phone: str | None = Field(default=None, max_length=32)
    claim_family_id: int | None = None
    invite_code: str | None = None
    device_label: str | None = None


class LoginIn(BaseModel):
    email: str = Field(pattern=EMAIL_RE, max_length=180)
    password: str = Field(min_length=1, max_length=128)
    device_label: str | None = None


class ProfilePatch(BaseModel):
    name: trimmed(120) | None = None
    phone: str | None = Field(default=None, max_length=32)
    language: Language | None = None
    current_password: str | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


class InviteIn(BaseModel):
    role: AccountRole = AccountRole.CAREGIVER
    member_role: Role | None = None
    email: str | None = Field(default=None, pattern=EMAIL_RE, max_length=180)
    member_id: int | None = None


class MembershipPatch(BaseModel):
    role: AccountRole | None = None
    member_id: int | None = None


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def require_auth(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
) -> tuple[UserAccount, UserSession]:
    raw = _bearer_token(authorization)
    resolved = svc.resolve_session(session, raw or "", now)
    if resolved is None:
        raise HTTPException(401, "authentication required")
    session.commit()
    return resolved


def optional_auth(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
) -> tuple[UserAccount, UserSession] | None:
    raw = _bearer_token(authorization)
    if not raw:
        return None
    resolved = svc.resolve_session(session, raw, now)
    if resolved:
        session.commit()
    return resolved


def _admin_of(session: Session, family_id: int, user: UserAccount) -> None:
    mem = svc.membership_for(session, family_id, user.id)
    if mem is None or mem.role not in svc.ADMIN_ROLES:
        raise HTTPException(403, "only a family owner or admin can manage access")


def _require_family_admin(session: Session, family_id: int, auth: tuple[UserAccount, UserSession] | None) -> None:
    if not svc.is_claimed(session, family_id):
        return
    if auth is None:
        raise HTTPException(401, "sign in required to manage family access")
    _admin_of(session, family_id, auth[0])


@router.post("/v1/auth/register", status_code=201)
def register(body: RegisterIn, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    with refused(session, svc.AccountError, status=422):
        user = svc.register_account(
            session,
            name=body.name,
            email=body.email,
            password=body.password,
            language=body.language,
            phone=body.phone,
            claim_family_id=None if body.invite_code else body.claim_family_id,
            create_family=not body.invite_code,
            now=now,
        )
        if body.invite_code:
            svc.accept_invite(session, code=body.invite_code, user=user, now=now)
    label = body.device_label or request.headers.get("user-agent", "Web browser")[:80]
    token, sess = svc.issue_session(session, user, now, label)
    session.commit()
    return {"token": token, "session_id": sess.id, "user": svc.user_out(session, user)}


@router.post("/v1/auth/login")
def login(body: LoginIn, request: Request, session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    user = session.scalar(select(UserAccount).where(UserAccount.email == svc.normalize_email(body.email)))
    matches = svc.verify_password(body.password, user.password_hash if user else svc.DUMMY_HASH)
    if user is None or not user.active or not matches:
        raise HTTPException(401, "invalid email or password")
    label = body.device_label or request.headers.get("user-agent", "Web browser")[:80]
    token, sess = svc.issue_session(session, user, now, label)
    session.commit()
    return {"token": token, "session_id": sess.id, "user": svc.user_out(session, user)}


@router.post("/v1/auth/logout", status_code=204)
def logout(auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session)):
    session.execute(delete(UserSession).where(UserSession.id == auth[1].id))
    session.commit()


@router.get("/v1/auth/me")
def get_me(auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session)):
    user, cur_sess = auth
    return {"session_id": cur_sess.id, "user": svc.user_out(session, user)}


@router.patch("/v1/auth/me")
def patch_me(body: ProfilePatch, auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session)):
    user, _ = auth
    if body.new_password:
        if not body.current_password or not svc.verify_password(body.current_password, user.password_hash):
            raise HTTPException(422, "current password is incorrect")
        with refused(session, svc.AccountError, status=422):
            svc.check_password_strength(body.new_password)
        user.password_hash = svc.hash_password(body.new_password)
        session.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.id != auth[1].id))
    if body.name is not None:
        user.name = body.name.strip()
    if body.phone is not None:
        user.phone = body.phone.strip() or None
    if body.language is not None:
        user.language = body.language
    session.commit()
    return {"user": svc.user_out(session, user)}


def _rotate_links(session: Session, family_id: int) -> None:
    for elder in session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER)):
        svc.rotate_elder_token(elder)


@router.delete("/v1/auth/me", status_code=204)
def delete_me(auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session)):
    user, _ = auth
    for family_id in session.scalars(select(FamilyMembership.family_id).where(FamilyMembership.user_id == user.id)).all():
        _rotate_links(session, family_id)
    svc.hand_over(session, user.id)
    session.execute(delete(UserAccount).where(UserAccount.id == user.id))
    session.commit()


@router.get("/v1/auth/sessions")
def list_sessions(auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    user, cur = auth
    rows = session.scalars(
        select(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at > now).order_by(UserSession.last_seen_at.desc())
    ).all()
    return [
        {
            "id": s.id,
            "device_label": s.device_label,
            "created_at": s.created_at,
            "last_seen_at": s.last_seen_at,
            "expires_at": s.expires_at,
            "current": s.id == cur.id,
        }
        for s in rows
    ]


@router.delete("/v1/auth/sessions/{session_id}", status_code=204)
def revoke_session(session_id: int, auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session)):
    user, _ = auth
    row = session.get(UserSession, session_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "session not found")
    session.delete(row)
    session.commit()


@router.post("/v1/auth/families/{family_id}/claim")
def claim_family(family_id: int, auth: tuple[UserAccount, UserSession] = Depends(require_auth), session: Session = Depends(get_session), now: datetime = Depends(get_now)):
    family_or_404(session, family_id)
    session.get(Family, family_id, with_for_update=True)
    user, _ = auth
    if svc.is_claimed(session, family_id):
        mine = svc.membership_for(session, family_id, user.id)
        if mine is not None:
            return {"family_id": family_id, "role": mine.role}
        raise HTTPException(403, "this family already has an owner; ask them for an invite")
    mem = svc.claim(session, family_id, user, now)
    session.commit()
    return {"family_id": family_id, "role": mem.role}


@router.get("/v1/families/{family_id}/users")
def list_family_users(
    family_id: int,
    auth: tuple[UserAccount, UserSession] | None = Depends(optional_auth),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    memberships = session.scalars(select(FamilyMembership).where(FamilyMembership.family_id == family_id).order_by(FamilyMembership.id)).all()
    mine = None
    if memberships:
        if auth is None:
            raise HTTPException(401, "sign in required to see family access")
        mine = svc.membership_for(session, family_id, auth[0].id)
        if mine is None:
            raise HTTPException(403, "not a member of this family")

    users_list = []
    for m in memberships:
        u = session.get(UserAccount, m.user_id)
        if u is None:
            continue
        linked = session.get(Member, m.member_id) if m.member_id else None
        users_list.append(
            {
                "user_id": u.id,
                "name": u.name,
                "email": u.email,
                "phone": u.phone,
                "language": u.language,
                "role": m.role,
                "member_id": m.member_id,
                "member_name": (linked.form_of_address or linked.name) if linked else None,
                "last_login_at": u.last_login_at,
            }
        )

    if mine is not None and mine.role not in svc.ADMIN_ROLES:
        return {"claimed": True, "users": users_list, "invites": [], "elder_links": []}

    invites = session.scalars(
        select(FamilyInvite)
        .where(FamilyInvite.family_id == family_id, FamilyInvite.accepted_at.is_(None), FamilyInvite.expires_at > now)
        .order_by(FamilyInvite.created_at.desc())
    ).all()
    invites_list = [
        {
            "id": i.id,
            "code": i.code,
            "email": i.email,
            "role": i.role,
            "member_role": i.member_role,
            "member_id": i.member_id,
            "expires_at": i.expires_at,
        }
        for i in invites
    ]

    elders = session.scalars(select(Member).where(Member.family_id == family_id, Member.role == Role.ELDER)).all()
    elder_links = [
        {"member_id": e.id, "name": e.form_of_address or e.name, "link_token": e.link_token}
        for e in elders
    ]

    return {"claimed": bool(memberships), "users": users_list, "invites": invites_list, "elder_links": elder_links}


@router.post("/v1/families/{family_id}/invites", status_code=201)
def create_family_invite(
    family_id: int,
    body: InviteIn,
    auth: tuple[UserAccount, UserSession] = Depends(require_auth),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    family_or_404(session, family_id)
    actor = auth[0]
    _admin_of(session, family_id, actor)
    if body.role == AccountRole.OWNER:
        raise HTTPException(422, "cannot invite a second owner; choose admin, caregiver, or viewer")
    if body.member_role == Role.ME:
        raise HTTPException(422, "choose elder, adult, child, or relative for member_role")
    if body.member_id is not None:
        member_in_family(session, family_id, body.member_id)
    inv = svc.create_invite(
        session,
        family_id=family_id,
        invited_by_id=actor.id,
        role=body.role,
        member_role=body.member_role,
        email=body.email,
        member_id=body.member_id,
        now=now,
    )
    session.commit()
    return {"id": inv.id, "code": inv.code, "role": inv.role, "member_role": inv.member_role, "email": inv.email, "expires_at": inv.expires_at}


@router.delete("/v1/families/{family_id}/invites/{invite_id}", status_code=204)
def delete_family_invite(
    family_id: int,
    invite_id: int,
    auth: tuple[UserAccount, UserSession] = Depends(require_auth),
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    _require_family_admin(session, family_id, auth)
    inv = session.get(FamilyInvite, invite_id)
    if inv is None or inv.family_id != family_id:
        raise HTTPException(404, "invite not found")
    session.delete(inv)
    session.commit()


@router.post("/v1/auth/invites/{code}/accept")
def accept_family_invite(
    code: str,
    auth: tuple[UserAccount, UserSession] = Depends(require_auth),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
):
    user, _ = auth
    with refused(session, svc.AccountError, status=422):
        mem = svc.accept_invite(session, code=code.strip(), user=user, now=now)
    session.commit()
    return {"family_id": mem.family_id, "role": mem.role, "member_id": mem.member_id}


@router.patch("/v1/families/{family_id}/users/{user_id}")
def update_family_user(
    family_id: int,
    user_id: int,
    body: MembershipPatch,
    auth: tuple[UserAccount, UserSession] = Depends(require_auth),
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    _require_family_admin(session, family_id, auth)
    mem = svc.membership_for(session, family_id, user_id)
    if mem is None:
        raise HTTPException(404, "user is not in this family")
    if body.role is not None:
        if mem.role == AccountRole.OWNER and body.role != AccountRole.OWNER:
            raise HTTPException(422, "the family owner role cannot be downgraded")
        if body.role == AccountRole.OWNER and mem.role != AccountRole.OWNER:
            raise HTTPException(422, "only one owner is supported")
        if body.role == AccountRole.VIEWER and mem.role != AccountRole.VIEWER:
            _rotate_links(session, family_id)
        mem.role = body.role
    if "member_id" in body.model_fields_set:
        if body.member_id is not None:
            member_in_family(session, family_id, body.member_id)
        mem.member_id = body.member_id
    session.commit()
    return {"user_id": mem.user_id, "role": mem.role, "member_id": mem.member_id}


@router.delete("/v1/families/{family_id}/users/{user_id}", status_code=204)
def remove_family_user(
    family_id: int,
    user_id: int,
    auth: tuple[UserAccount, UserSession] = Depends(require_auth),
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    actor = auth[0]
    if actor.id != user_id:
        _require_family_admin(session, family_id, auth)
    mem = svc.membership_for(session, family_id, user_id)
    if mem is None:
        raise HTTPException(404, "user is not in this family")
    if mem.role == AccountRole.OWNER:
        raise HTTPException(422, "the family owner cannot be removed")
    session.delete(mem)
    _rotate_links(session, family_id)
    session.commit()


@router.post("/v1/families/{family_id}/members/{member_id}/rotate_link")
def rotate_member_link(
    family_id: int,
    member_id: int,
    auth: tuple[UserAccount, UserSession] | None = Depends(optional_auth),
    session: Session = Depends(get_session),
):
    family_or_404(session, family_id)
    _require_family_admin(session, family_id, auth)
    member = member_in_family(session, family_id, member_id)
    if member.role != Role.ELDER:
        raise HTTPException(422, "only elder profiles use a companion link token")
    new_token = svc.rotate_elder_token(member)
    session.commit()
    return {"member_id": member.id, "link_token": new_token}


@router.get("/v1/families/{family_id}/members/{member_id}/link_qr")
def member_link_qr(family_id: int, member_id: int, origin: str = Query(max_length=200), session: Session = Depends(get_session)):
    family_or_404(session, family_id)
    if access.is_viewer(session, family_id):
        raise HTTPException(403, "viewers cannot see the elder's link")
    member = member_in_family(session, family_id, member_id)
    parts = urlsplit(origin)
    if member.role != Role.ELDER or parts.scheme not in ("http", "https") or not parts.netloc or parts.path not in ("", "/"):
        raise HTTPException(422, "send the page origin of an elder link")
    page = f"{parts.scheme}://{parts.netloc}/link/{member.link_token}"
    svg = segno.make(page, error="m").svg_inline(scale=6, border=2, dark="#1b2b3a", light="#ffffff")
    return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "no-store"})
