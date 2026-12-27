import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.core import DeviceType, Family, FamilySettings, Job, Member, Role
from app.models.users import AccountRole, FamilyInvite, FamilyMembership, UserAccount, UserSession
from app.timeutil import utcnow

PBKDF2_ITERS = 210_000
SESSION_DAYS = 30
INVITE_DAYS = 7
ADMIN_ROLES = {AccountRole.OWNER, AccountRole.ADMIN}
SEEN_EVERY = timedelta(minutes=5)
SUCCESSION = (AccountRole.ADMIN, AccountRole.CAREGIVER, AccountRole.VIEWER)


class AccountError(ValueError):
    pass


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERS)
    return f"pbkdf2_sha256${PBKDF2_ITERS}${salt}${digest.hex()}"


DUMMY_HASH = hash_password(secrets.token_hex(16))


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iters_s, salt, hex_digest = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iters_s)).hex()
        return hmac.compare_digest(candidate, hex_digest)
    except Exception:
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_session(session: Session, user: UserAccount, now: datetime, device_label: str | None = None) -> tuple[str, UserSession]:
    raw = secrets.token_urlsafe(32)
    row = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw),
        device_label=(device_label or "Web browser")[:120],
        created_at=now,
        last_seen_at=now,
        expires_at=utcnow() + timedelta(days=SESSION_DAYS),
    )
    user.last_login_at = now
    session.add(row)
    session.flush()
    return raw, row


def resolve_session(session: Session, raw_token: str, now: datetime) -> tuple[UserAccount, UserSession] | None:
    if not raw_token:
        return None
    row = session.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    if row is None or row.expires_at <= utcnow():
        return None
    user = session.get(UserAccount, row.user_id)
    if user is None or not user.active:
        return None
    if row.last_seen_at is None or now - row.last_seen_at >= SEEN_EVERY:
        row.last_seen_at = now
    return user, row


def user_families(session: Session, user_id: int) -> list[dict]:
    rows = session.scalars(select(FamilyMembership).where(FamilyMembership.user_id == user_id).order_by(FamilyMembership.id)).all()
    out = []
    for m in rows:
        fam = session.get(Family, m.family_id)
        if fam is None:
            continue
        member = session.get(Member, m.member_id) if m.member_id else None
        elder_link = f"/link/{member.link_token}" if member and member.role == Role.ELDER and member.link_token else None
        out.append(
            {
                "family_id": fam.id,
                "role": m.role,
                "member_id": m.member_id,
                "member_role": member.role if member else None,
                "elder_link": elder_link,
                "label": family_label(session, fam.id),
            }
        )
    return out


def family_label(session: Session, family_id: int) -> str:
    members = session.scalars(select(Member).where(Member.family_id == family_id).order_by(Member.id)).all()
    return ", ".join((x.form_of_address or x.name) for x in members if x.role != Role.CHILD) or f"Family #{family_id}"


COMMON_PASSWORDS = frozenset(
    """12345678 123456789 1234567890 11111111 00000000 87654321 12341234 123123123 11223344 12345679
    password password1 password12 password123 passw0rd p@ssw0rd p@ssword qwerty123 qwertyui qwertyuiop
    qwerty12 1q2w3e4r 1q2w3e4r5t abc12345 abcd1234 iloveyou iloveyou1 letmein1 welcome1 welcome123
    admin123 administrator monkey123 dragon12 football1 baseball1 sunshine1 princess1 superman1
    trustno1 changeme changeme1 whatever1 123qweasd zaq12wsx""".split()
)


def check_password_strength(password: str) -> None:
    if password.strip().lower() in COMMON_PASSWORDS or len(set(password)) == 1:
        raise AccountError("That password is too common. Choose something harder to guess.")


def user_out(session: Session, user: UserAccount) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "phone": user.phone,
        "language": user.language,
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
        "families": user_families(session, user.id),
    }


def register_account(
    session: Session,
    *,
    name: str,
    email: str,
    password: str,
    language: str,
    phone: str | None,
    claim_family_id: int | None,
    now: datetime,
    create_family: bool = True,
) -> UserAccount:
    clean_email = normalize_email(email)
    existing = session.scalar(select(UserAccount).where(UserAccount.email == clean_email))
    if existing is not None:
        raise AccountError("An account with this email already exists")
    check_password_strength(password)

    user = UserAccount(
        email=clean_email,
        name=name.strip(),
        phone=phone.strip() if phone else None,
        language=language,
        password_hash=hash_password(password),
        created_at=now,
        last_login_at=now,
    )
    session.add(user)
    session.flush()

    if not create_family:
        return user
    if claim_family_id is not None and session.get(Family, claim_family_id) is not None and not is_claimed(session, claim_family_id):
        claim(session, claim_family_id, user, now)
    else:
        _new_family(session, user, now)
    return user


def is_claimed(session: Session, family_id: int) -> bool:
    return session.scalar(select(FamilyMembership.id).where(FamilyMembership.family_id == family_id).limit(1)) is not None


def claim(session: Session, family_id: int, user: UserAccount, now: datetime) -> FamilyMembership:
    me = session.scalar(select(Member).where(Member.family_id == family_id, Member.role == Role.ME))
    membership = FamilyMembership(family_id=family_id, user_id=user.id, member_id=me.id if me else None, role=AccountRole.OWNER, created_at=now)
    session.add(membership)
    session.flush()
    return membership


def _new_family(session: Session, user: UserAccount, now: datetime) -> None:
    family = Family(created_at=now)
    session.add(family)
    session.flush()
    session.add(FamilySettings(family_id=family.id))
    me = Member(family_id=family.id, role=Role.ME, name=user.name, language=user.language, phone=user.phone, created_at=now)
    session.add(me)
    session.flush()
    session.add(FamilyMembership(family_id=family.id, user_id=user.id, member_id=me.id, role=AccountRole.OWNER, created_at=now))


def membership_for(session: Session, family_id: int, user_id: int) -> FamilyMembership | None:
    return session.scalar(select(FamilyMembership).where(FamilyMembership.family_id == family_id, FamilyMembership.user_id == user_id))


def create_invite(
    session: Session,
    *,
    family_id: int,
    invited_by_id: int,
    role: AccountRole,
    email: str | None,
    member_id: int | None,
    now: datetime,
    member_role: str | None = None,
) -> FamilyInvite:
    code = secrets.token_urlsafe(12)
    inv = FamilyInvite(
        family_id=family_id,
        code=code,
        email=normalize_email(email) if email else None,
        role=role,
        member_role=member_role,
        member_id=member_id,
        invited_by_id=invited_by_id,
        expires_at=utcnow() + timedelta(days=INVITE_DAYS),
        created_at=now,
    )
    session.add(inv)
    session.flush()
    return inv


def accept_invite(session: Session, *, code: str, user: UserAccount, now: datetime) -> FamilyMembership:
    inv = session.scalar(select(FamilyInvite).where(FamilyInvite.code == code))
    if inv is None or inv.accepted_at is not None or inv.expires_at <= utcnow():
        raise AccountError("Invite link is invalid or has expired")
    if inv.email and inv.email != user.email:
        raise AccountError("This invite was issued for a different email address")

    existing = membership_for(session, inv.family_id, user.id)
    if existing is not None:
        inv.accepted_by_id = user.id
        inv.accepted_at = now
        return existing

    linked_member_id = inv.member_id
    if linked_member_id is None:
        target_role = inv.member_role or (Role.ADULT if inv.role != AccountRole.VIEWER else None)
        if target_role is not None:
            extra = {"link_token": secrets.token_urlsafe(16), "device_type": DeviceType.SMARTPHONE} if target_role == Role.ELDER else {}
            member = Member(
                family_id=inv.family_id,
                role=target_role,
                name=user.name,
                language=user.language,
                phone=user.phone,
                created_at=now,
                **extra,
            )
            session.add(member)
            session.flush()
            linked_member_id = member.id

    mem = FamilyMembership(
        family_id=inv.family_id,
        user_id=user.id,
        member_id=linked_member_id,
        role=inv.role,
        created_at=now,
    )
    inv.accepted_by_id = user.id
    inv.accepted_at = now
    session.add(mem)
    session.flush()
    return mem


def rotate_elder_token(member: Member) -> str:
    member.link_token = secrets.token_urlsafe(16)
    return member.link_token


def purge_family(session: Session, family_id: int) -> None:
    session.execute(delete(Job).where(Job.family_id == family_id))
    session.execute(delete(Family).where(Family.id == family_id))


def hand_over(session: Session, user_id: int) -> None:
    owned = session.scalars(select(FamilyMembership).where(FamilyMembership.user_id == user_id, FamilyMembership.role == AccountRole.OWNER)).all()
    for mine in owned:
        others = session.scalars(
            select(FamilyMembership).where(FamilyMembership.family_id == mine.family_id, FamilyMembership.user_id != user_id).order_by(FamilyMembership.id)
        ).all()
        heir = min(others, key=lambda m: SUCCESSION.index(m.role) if m.role in SUCCESSION else len(SUCCESSION), default=None)
        if heir is None:
            purge_family(session, mine.family_id)
        else:
            heir.role = AccountRole.OWNER
    session.flush()
