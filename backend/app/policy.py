from datetime import date

from app.models import Channel, ConsentStatus, Member, MemberStatus, Role
from app.reminders.call_policy import Window

LIFTABLE = frozenset({"paused", "opted_out", "no_consent"})


def stopped_reason(member: Member, day: date) -> str | None:
    if member.role == Role.CHILD:
        return "child"
    if member.role == Role.RELATIVE:
        return "relative"
    if member.status == MemberStatus.DECEASED:
        return "deceased"
    if member.status == MemberStatus.OPTED_OUT:
        return "opted_out"
    if member.status == MemberStatus.PAUSED and (member.paused_until is None or day <= member.paused_until):
        return "paused"
    return None


def blocked_reason(member: Member, channel: str, day: date) -> str | None:
    reason = stopped_reason(member, day)
    if reason:
        return reason
    if channel == Channel.CALL and member.consent_status != ConsentStatus.GIVEN:
        return "no_consent"
    return None


def window_for(member: Member) -> Window:
    return Window.for_member(member.call_window_start, member.call_window_end)


def helper_name(member_name: str | None) -> str:
    return f"{member_name}'s helper" if member_name else "your family's helper"
