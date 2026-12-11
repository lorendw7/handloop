from dates import days_in_february, is_leap_year


def test_400_rule():
    assert is_leap_year(1600)
    assert is_leap_year(2400)


def test_100_rule_still_holds():
    assert not is_leap_year(2100)
    assert not is_leap_year(1800)


def test_plain_leap_year():
    assert is_leap_year(1996)


def test_february():
    assert days_in_february(2000) == 29
    assert days_in_february(1900) == 28
