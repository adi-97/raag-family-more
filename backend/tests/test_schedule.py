from datetime import datetime, timedelta

import pytest

from app.reminders.schedule import ScheduleError, occurrences, validate
from app.timeutil import IST
from tests.conftest import ist


def test_daily_times_in_ist():
    found = occurrences({"type": "daily", "times": ["09:00", "21:00"]}, ist(2026, 12, 25), ist(2026, 12, 27))
    assert [f.astimezone(IST).strftime("%d %H:%M") for f in found] == ["25 09:00", "25 21:00", "26 09:00", "26 21:00"]
    assert found[0].utcoffset() == timedelta(0)


def test_window_is_half_open():
    rule = {"type": "daily", "times": ["09:00"]}
    assert occurrences(rule, ist(2026, 12, 25, 9), ist(2026, 12, 25, 9, 1)) == [ist(2026, 12, 25, 9)]
    assert occurrences(rule, ist(2026, 12, 25, 8), ist(2026, 12, 25, 9)) == []


def test_weekly():
    found = occurrences({"type": "weekly", "days": ["sun"], "times": ["19:00"]}, ist(2026, 12, 21), ist(2027, 1, 4))
    assert found == [ist(2026, 12, 27, 19), ist(2027, 1, 3, 19)]


def test_monthly_clamps_to_last_day():
    found = occurrences({"type": "monthly", "day": 31, "times": ["10:00"]}, ist(2027, 2, 1), ist(2027, 3, 1))
    assert found == [ist(2027, 2, 28, 10)]


def test_yearly_and_leap_day():
    rule = {"type": "yearly", "month": 2, "day": 29, "times": ["08:00"]}
    assert occurrences(rule, ist(2027, 1, 1), ist(2028, 1, 1)) == [ist(2027, 2, 28, 8)]
    assert occurrences(rule, ist(2028, 1, 1), ist(2029, 1, 1)) == [ist(2028, 2, 29, 8)]


def test_lead_time_reminders_for_a_fee():
    rule = {"type": "lead", "due": "2027-01-10", "offsets_days": [7, 1], "time": "19:00"}
    assert occurrences(rule, ist(2027, 1, 1), ist(2027, 1, 31)) == [ist(2027, 1, 3, 19), ist(2027, 1, 9, 19)]


def test_once_and_bounds():
    assert occurrences({"type": "once", "at": "2026-12-28T10:00"}, ist(2026, 12, 28), ist(2026, 12, 29)) == [ist(2026, 12, 28, 10)]
    rule = {"type": "daily", "times": ["09:00"], "starts_on": "2026-12-26", "ends_on": "2026-12-27"}
    assert occurrences(rule, ist(2026, 12, 24), ist(2026, 12, 30)) == [ist(2026, 12, 26, 9), ist(2026, 12, 27, 9)]


@pytest.mark.parametrize(
    "rule",
    [
        {"type": "hourly"},
        {"type": "daily", "times": []},
        {"type": "daily", "times": ["25:00"]},
        {"type": "weekly", "days": ["funday"], "times": ["09:00"]},
        {"type": "lead", "due": "2027-01-10", "offsets_days": [-1], "time": "09:00"},
    ],
)
def test_invalid_rules(rule):
    with pytest.raises(ScheduleError):
        validate(rule)


def test_naive_datetimes_rejected():
    with pytest.raises(ValueError):
        occurrences({"type": "daily", "times": ["09:00"]}, datetime(2026, 12, 25), datetime(2026, 12, 26))
