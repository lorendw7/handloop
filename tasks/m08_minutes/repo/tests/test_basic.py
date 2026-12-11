from events.schedule import overlaps


def test_overlap():
    assert overlaps(("09:00", "10:00"), ("09:30", "11:00"))


def test_touching():
    assert not overlaps(("09:00", "10:00"), ("10:00", "11:00"))
