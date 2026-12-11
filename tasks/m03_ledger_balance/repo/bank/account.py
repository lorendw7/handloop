from bank.ledger import Ledger


class Account:
    def __init__(self, owner):
        self.owner = owner
        self.ledger = Ledger()

    def deposit(self, amount):
        self.ledger.record("deposit", amount)

    def withdraw(self, amount):
        if amount > self.balance():
            raise ValueError("insufficient funds")
        self.ledger.record("withdrawal", amount)

    def balance(self):
        return self.ledger.balance()


def transfer(source, target, amount):
    source.withdraw(amount)
    target.deposit(amount)
