import pytest
from stats import mean, median


def test_even_unsorted():
    assert median([4, 1, 3, 2]) == 2.5


def test_even_repeats():
    assert median([1, 1, 2, 2]) == 1.5


def test_one_item():
    assert median([5]) == 5


def test_odd_still_works():
    assert median([9, 7, 8]) == 8


def test_empty_raises():
    with pytest.raises(ValueError):
        median([])


def test_mean_unchanged():
    assert mean([2, 4]) == 3
