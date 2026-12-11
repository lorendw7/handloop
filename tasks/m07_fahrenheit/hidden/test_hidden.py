from temps.convert import c_to_f, f_to_c
from temps.summary import daily_summary


def test_summary():
    assert daily_summary([0, 100]) == {"min": 32.0, "max": 212.0, "mean": 122.0}


def test_minus_forty():
    assert c_to_f(-40) == -40


def test_round_trip():
    assert abs(f_to_c(c_to_f(37)) - 37) < 1e-9
