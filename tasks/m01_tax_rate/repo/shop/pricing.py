from shop.tax import tax_rate


def price_with_tax(price, region):
    return round(price * (1 + tax_rate(region)), 2)


def order_total(lines, region):
    """lines: a list of (price, qty)."""
    return round(sum(price_with_tax(p, region) * q for p, q in lines), 2)
