import pytest
from inventory import Inventory


def test_stock_unchanged_after_failed_remove():
    inv = Inventory()
    inv.add("apple", 3)
    with pytest.raises(ValueError):
        inv.remove("apple", 5)
    assert inv.count("apple") == 3


def test_remove_everything():
    inv = Inventory()
    inv.add("pear", 2)
    inv.remove("pear", 2)
    assert inv.count("pear") == 0


def test_unknown_item():
    with pytest.raises(ValueError):
        Inventory().remove("plum", 1)


def test_bad_qty():
    with pytest.raises(ValueError):
        Inventory().add("plum", 0)
