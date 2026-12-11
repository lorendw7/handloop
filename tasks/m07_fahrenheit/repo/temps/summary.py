from temps.convert import c_to_f


def daily_summary(celsius_readings):
    """Min, max and mean of a day's readings in Fahrenheit, rounded to 1 decimal."""
    if not celsius_readings:
        raise ValueError("no readings")
    f = [c_to_f(c) for c in celsius_readings]
    return {"min": round(min(f), 1), "max": round(max(f), 1), "mean": round(sum(f) / len(f), 1)}
