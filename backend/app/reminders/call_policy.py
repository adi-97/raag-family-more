from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.timeutil import ist_at, parse_hhmm, to_ist

QUIET_START = time(20, 0)
QUIET_END = time(9, 0)
MERGE_WINDOW = timedelta(minutes=30)


@dataclass(frozen=True)
class Item:
    key: int
    at: datetime
    exempt: bool


@dataclass
class PlannedCall:
    at: datetime
    items: list[Item] = field(default_factory=list)

    @property
    def anchored(self) -> bool:
        return any(i.exempt for i in self.items)


@dataclass(frozen=True)
class Window:
    start: time
    end: time

    @classmethod
    def for_member(cls, start: str, end: str) -> "Window":
        s, e = parse_hhmm(start), parse_hhmm(end)
        return cls(max(s, QUIET_END), min(e, QUIET_START))

    def contains(self, dt: datetime) -> bool:
        t = to_ist(dt).time()
        return self.start <= t < self.end


def deliver_time(at: datetime, exempt: bool, window: Window) -> datetime:
    if exempt:
        return at
    local = to_ist(at)
    day: date = local.date()
    if local.time() < window.start:
        return ist_at(day, window.start)
    if local.time() >= window.end:
        return ist_at(day + timedelta(days=1), window.start)
    return at


def _group(items: list[Item], window: Window) -> list[PlannedCall]:
    calls: list[PlannedCall] = []
    anchors: dict[datetime, PlannedCall] = {}
    for item in sorted((i for i in items if i.exempt), key=lambda i: i.at):
        call = anchors.setdefault(item.at, PlannedCall(item.at))
        call.items.append(item)
    calls.extend(anchors.values())
    loose: list[Item] = []
    for item in sorted((i for i in items if not i.exempt), key=lambda i: i.at):
        near = [c for c in calls if abs(c.at - item.at) <= MERGE_WINDOW and window.contains(c.at)]
        if near:
            min(near, key=lambda c: (abs(c.at - item.at), c.at)).items.append(item)
        else:
            loose.append(item)
    current: PlannedCall | None = None
    for item in loose:
        if current is None or item.at - current.at > MERGE_WINDOW:
            current = PlannedCall(item.at)
            calls.append(current)
        current.items.append(item)
    return sorted(calls, key=lambda c: c.at)


def _enforce_cap(calls: list[PlannedCall], cap: int, fixed: int, window: Window) -> list[PlannedCall]:
    calls = sorted(calls, key=lambda c: c.at)
    while len(calls) + fixed > cap:
        movable = [c for c in calls if not c.anchored]
        merged = False
        for victim in sorted(movable, key=lambda c: len(c.items)):
            targets = [c for c in calls if c is not victim and window.contains(c.at)]
            if not targets:
                continue
            target = min(targets, key=lambda c: abs(c.at - victim.at))
            target.items.extend(victim.items)
            calls.remove(victim)
            merged = True
            break
        if not merged:
            break
    return calls


def plan_day(items: list[Item], window: Window, cap: int, fixed_calls: int = 0) -> list[PlannedCall]:
    moved = [Item(i.key, deliver_time(i.at, i.exempt, window), i.exempt) for i in items]
    by_day: dict[date, list[Item]] = {}
    for item in moved:
        by_day.setdefault(to_ist(item.at).date(), []).append(item)
    planned: list[PlannedCall] = []
    for day_items in by_day.values():
        planned.extend(_enforce_cap(_group(day_items, window), cap, fixed_calls, window))
    for call in planned:
        call.items.sort(key=lambda i: (not i.exempt, i.at, i.key))
    return sorted(planned, key=lambda c: c.at)
