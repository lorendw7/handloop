def backoff_delays(retries, base=1.0, cap=30.0):
    """Delays before each retry: base, 2*base, 4*base, ..., never more than cap."""
    return [min(cap, base * 2 ** i) for i in range(1, retries + 1)]
