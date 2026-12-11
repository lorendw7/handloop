import pytest
from orders.service import cancel
from orders.store import OrderStore


def test_cancel():
    store = OrderStore()
    store.add("7", "tea")
    assert cancel(store, "7")["status"] == "cancelled"


def test_cancel_twice():
    store = OrderStore()
    store.add("7", "tea")
    cancel(store, "7")
    with pytest.raises(ValueError):
        cancel(store, "7")
