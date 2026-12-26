import pytest

from app.services.setup_talk import times_in


@pytest.mark.parametrize(
    "said, times",
    [
        ("10 baje subah aur raat 9 baje", ["10:00", "21:00"]),
        ("9 am, 2 pm and 9 pm", ["09:00", "14:00", "21:00"]),
        ("8 am and night", ["08:00", "21:00"]),
        ("after breakfast and dinner", ["09:00", "21:00"]),
        ("subah aur shaam", ["09:00", "18:30"]),
        ("dedh baje dopahar", ["13:30"]),
        ("dedh baje raat", ["01:30"]),
        ("dhai baje", ["14:30"]),
        ("dhaai baje dopahar", ["14:30"]),
        ("saade chhe baje subah", ["06:30"]),
        ("paune saat baje shaam", ["18:45"]),
        ("sava saat raat", ["19:15"]),
        ("paune ek raat", ["00:45"]),
        ("saade barah raat", ["00:30"]),
        ("12 am", ["00:00"]),
        ("12 pm", ["12:00"]),
        ("kaalai 8 mani, iravu 9 mani", ["08:00", "21:00"]),
        ("iravu 10 manikku", ["22:00"]),
        ("8 gante", ["08:00"]),
        ("sakali 8 vajta", ["08:00"]),
    ],
)
def test_spoken_times_are_read_in_code(said, times):
    assert times_in(said) == times


def test_words_without_a_time_give_nothing():
    assert times_in("dawai do baar") == []
    assert times_in("25 baje") == []
