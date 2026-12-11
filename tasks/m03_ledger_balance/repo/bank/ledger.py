class Ledger:
    def __init__(self):
        self.entries = []

    def record(self, kind, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        if kind not in ("deposit", "withdrawal"):
            raise ValueError(f"unknown kind: {kind}")
        self.entries.append((kind, amount))

    def balance(self):
        return sum(amount for kind, amount in self.entries)
