import pytest
from orders.service import cancel
from orders.store import OrderStore


def test_exact_id():
    store = OrderStore()
    store.add("12", "tea")
    store.add("1", "cake")
    assert cancel(store, "1")["item"] == "cake"
    assert store.find("12")["status"] == "open"


def test_prefix_is_not_a_match():
    store = OrderStore()
    store.add("12", "tea")
    with pytest.raises(KeyError):
        store.find("1")
