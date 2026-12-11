from cart import Cart


def make_cart():
    cart = Cart()
    cart.add("tea", 100)
    cart.add("cake", 25, qty=2)
    return cart


def test_no_discount():
    assert make_cart().total() == 150


def test_full_discount():
    assert make_cart().total(100) == 0


def test_rounding():
    cart = Cart()
    cart.add("pen", 19.99, qty=3)
    assert cart.total(25) == 44.98
