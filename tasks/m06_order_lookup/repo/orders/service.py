def cancel(store, order_id):
    order = store.find(order_id)
    if order["status"] != "open":
        raise ValueError(f"order {order_id} is already {order['status']}")
    order["status"] = "cancelled"
    return order
