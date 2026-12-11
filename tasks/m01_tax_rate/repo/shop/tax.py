RATES = {"JP": 10, "US-CA": 0.0725, "DE": 0.19}


def tax_rate(region):
    try:
        return RATES[region]
    except KeyError:
        raise ValueError(f"unknown region: {region}") from None
