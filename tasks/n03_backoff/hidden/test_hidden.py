from retry import backoff_delays


def test_starts_at_base():
    assert backoff_delays(3) == [1.0, 2.0, 4.0]


def test_other_base():
    assert backoff_delays(2, base=0.5) == [0.5, 1.0]


def test_capped():
    assert backoff_delays(7) == [1.0, 2.0, 4.0, 8.0, 16.0, 30.0, 30.0]


def test_zero():
    assert backoff_delays(0) == []
