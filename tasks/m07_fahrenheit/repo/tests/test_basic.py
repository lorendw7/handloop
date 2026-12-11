import pytest
from temps.convert import f_to_c
from temps.summary import daily_summary


def test_f_to_c():
    assert f_to_c(212) == 100


def test_no_readings():
    with pytest.raises(ValueError):
        daily_summary([])
