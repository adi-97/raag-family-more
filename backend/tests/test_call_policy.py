from app.reminders.call_policy import Item, Window, deliver_time, plan_day
from tests.conftest import ist

WINDOW = Window.for_member("09:00", "20:00")


def test_window_never_wider_than_quiet_hours():
    w = Window.for_member("06:00", "22:00")
    assert w.start.hour == 9 and w.end.hour == 20


def test_medicine_keeps_its_time_in_quiet_hours():
    assert deliver_time(ist(2026, 12, 25, 21, 30), True, WINDOW) == ist(2026, 12, 25, 21, 30)


def test_other_items_move_into_the_window():
    assert deliver_time(ist(2026, 12, 25, 7), False, WINDOW) == ist(2026, 12, 25, 9)
    assert deliver_time(ist(2026, 12, 25, 20), False, WINDOW) == ist(2026, 12, 26, 9)
    assert deliver_time(ist(2026, 12, 25, 12), False, WINDOW) == ist(2026, 12, 25, 12)


def test_nearby_items_share_one_call():
    items = [Item(1, ist(2026, 12, 25, 9), True), Item(2, ist(2026, 12, 25, 9, 20), False)]
    calls = plan_day(items, WINDOW, cap=4)
    assert len(calls) == 1
    assert calls[0].at == ist(2026, 12, 25, 9)
    assert [i.key for i in calls[0].items] == [1, 2]


def test_non_medicine_does_not_join_a_quiet_hours_call():
    items = [Item(1, ist(2026, 12, 25, 21), True), Item(2, ist(2026, 12, 25, 20, 30), False)]
    calls = plan_day(items, WINDOW, cap=4)
    assert [(c.at, [i.key for i in c.items]) for c in calls] == [
        (ist(2026, 12, 25, 21), [1]),
        (ist(2026, 12, 26, 9), [2]),
    ]


def test_daily_cap_merges_non_medicine_calls():
    items = [
        Item(1, ist(2026, 12, 25, 9), True),
        Item(2, ist(2026, 12, 25, 11), False),
        Item(3, ist(2026, 12, 25, 13), False),
        Item(4, ist(2026, 12, 25, 15), False),
        Item(5, ist(2026, 12, 25, 18), False),
        Item(6, ist(2026, 12, 25, 21), True),
    ]
    calls = plan_day(items, WINDOW, cap=4)
    assert len(calls) == 4
    assert sorted(i.key for c in calls for i in c.items) == [1, 2, 3, 4, 5, 6]
    assert any(c.at == ist(2026, 12, 25, 21) and [i.key for i in c.items] == [6] for c in calls)


def test_medicine_calls_are_never_dropped_by_the_cap():
    items = [Item(k, ist(2026, 12, 25, 8 + 2 * k), True) for k in range(6)]
    assert len(plan_day(items, WINDOW, cap=4)) == 6


def test_cap_counts_calls_already_placed():
    items = [Item(1, ist(2026, 12, 25, 11), False), Item(2, ist(2026, 12, 25, 15), False)]
    assert len(plan_day(items, WINDOW, cap=4, fixed_calls=3)) == 1
