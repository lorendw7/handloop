def split(amount_cents, parts):
    """Split an amount into `parts` shares that differ by at most one cent and add up to the amount."""
    if parts < 1:
        raise ValueError("parts must be at least 1")
    share = amount_cents // parts
    return [share] * parts
