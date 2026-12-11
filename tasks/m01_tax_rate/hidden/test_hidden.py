from shop.pricing import order_total, price_with_tax


def test_japan():
    assert price_with_tax(1000, "JP") == 1100.0


def test_japan_order():
    assert order_total([(100, 2), (50, 1)], "JP") == 275.0


def test_other_regions_unchanged():
    assert price_with_tax(200, "US-CA") == 214.5
    assert price_with_tax(100, "DE") == 119.0
