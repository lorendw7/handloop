from events.schedule import total_minutes
from events.timeutil import to_minutes


def test_across_the_hour():
    assert total_minutes([("09:30", "10:15")]) == 45


def test_several():
    assert total_minutes([("08:00", "09:00"), ("13:50", "14:20")]) == 90


def test_to_minutes():
    assert to_minutes("00:00") == 0
    assert to_minutes("23:59") == 1439
