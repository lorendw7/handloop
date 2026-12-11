from ratings import average_rating


def test_zero_is_a_rating():
    assert average_rating([0, 4]) == 2.0
    assert average_rating([0, None, 3]) == 1.5


def test_nothing_rated():
    assert average_rating([None, None]) is None
    assert average_rating([]) is None
