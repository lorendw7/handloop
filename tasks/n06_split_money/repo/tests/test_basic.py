import pytest
from money import split


def test_even():
    assert split(100, 4) == [25, 25, 25, 25]


def test_bad_parts():
    with pytest.raises(ValueError):
        split(100, 0)
