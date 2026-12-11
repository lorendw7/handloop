class OrderStore:
    def __init__(self):
        self.orders = []

    def add(self, order_id, item):
        self.orders.append({"id": order_id, "item": item, "status": "open"})

    def find(self, order_id):
        for order in self.orders:
            if order["id"].startswith(order_id):
                return order
        raise KeyError(order_id)
