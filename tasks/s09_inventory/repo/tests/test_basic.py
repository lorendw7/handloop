import pytest
from inventory import Inventory


def test_add_and_remove():
    inv = Inventory()
    inv.add("apple", 3)
    inv.remove("apple", 1)
    assert inv.count("apple") == 2


def test_cannot_remove_more_than_stock():
    inv = Inventory()
    inv.add("apple", 3)
    with pytest.raises(ValueError):
        inv.remove("apple", 5)
