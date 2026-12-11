from retry import backoff_delays


def test_count():
    assert len(backoff_delays(3)) == 3


def test_cap():
    assert all(d <= 30.0 for d in backoff_delays(10))
