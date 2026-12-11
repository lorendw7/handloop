import pytest
from pagination import page_count, page_slice


def test_counts():
    assert page_count(0, 10) == 0
    assert page_count(1, 10) == 1
    assert page_count(10, 10) == 1
    assert page_count(11, 10) == 2


def test_bad_per_page():
    with pytest.raises(ValueError):
        page_count(5, 0)


def test_last_page_items():
    items = list(range(21))
    assert page_slice(items, page_count(21, 10), 10) == [20]
