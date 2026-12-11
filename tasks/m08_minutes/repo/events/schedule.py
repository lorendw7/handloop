from events.timeutil import to_minutes


def overlaps(a, b):
    """a and b are (start, end) like ('09:00', '10:30'). Touching ends do not overlap."""
    return to_minutes(a[0]) < to_minutes(b[1]) and to_minutes(b[0]) < to_minutes(a[1])


def total_minutes(events):
    return sum(to_minutes(end) - to_minutes(start) for start, end in events)
