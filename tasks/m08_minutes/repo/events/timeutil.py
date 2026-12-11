def to_minutes(hhmm):
    """'09:30' -> minutes after midnight."""
    hours, minutes = hhmm.split(":")
    return int(hours) * 100 + int(minutes)
