from cart import Cart


def make_cart():
    cart = Cart()
    cart.add("tea", 100)
    cart.add("cake", 25, qty=2)
    return cart


def test_subtotal():
    assert make_cart().subtotal() == 150


def test_total_with_discount():
    assert make_cart().total(10) == 135.0
