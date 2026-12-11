from ratings import average_rating


def test_all_rated():
    assert average_rating([5, 3]) == 4.0


def test_none_ignored():
    assert average_rating([4, None, 2]) == 3.0
