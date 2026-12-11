import pytest
from bank.account import Account


def test_deposit():
    acc = Account("ann")
    acc.deposit(50)
    assert acc.balance() == 50


def test_overdraw():
    with pytest.raises(ValueError):
        Account("bo").withdraw(10)
