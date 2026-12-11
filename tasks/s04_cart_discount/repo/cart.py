class Cart:
    def __init__(self):
        self.items = []

    def add(self, name, price, qty=1):
        if price < 0 or qty < 1:
            raise ValueError("bad item")
        self.items.append((name, price, qty))

    def subtotal(self):
        return sum(price * qty for _, price, qty in self.items)

    def total(self, discount_percent=0):
        """Subtotal after a percentage discount, e.g. 10 means 10% off. Rounded to 2 decimals."""
        return round(self.subtotal() * discount_percent / 100, 2)
