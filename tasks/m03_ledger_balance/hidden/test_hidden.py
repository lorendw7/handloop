import pytest
from bank.account import Account, transfer


def test_withdraw():
    acc = Account("ann")
    acc.deposit(100)
    acc.withdraw(30)
    assert acc.balance() == 70


def test_transfer():
    a, b = Account("a"), Account("b")
    a.deposit(100)
    transfer(a, b, 40)
    assert (a.balance(), b.balance()) == (60, 40)


def test_cannot_overdraw_after_withdrawals():
    acc = Account("c")
    acc.deposit(100)
    acc.withdraw(80)
    with pytest.raises(ValueError):
        acc.withdraw(30)
