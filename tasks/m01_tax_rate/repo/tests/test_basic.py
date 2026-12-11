import pytest
from shop.pricing import price_with_tax


def test_germany():
    assert price_with_tax(100, "DE") == 119.0


def test_unknown_region():
    with pytest.raises(ValueError):
        price_with_tax(100, "XX")
