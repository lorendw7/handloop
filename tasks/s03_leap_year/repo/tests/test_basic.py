from dates import is_leap_year


def test_common_years():
    assert is_leap_year(2024)
    assert not is_leap_year(2023)
    assert not is_leap_year(1900)


def test_year_2000():
    assert is_leap_year(2000)
