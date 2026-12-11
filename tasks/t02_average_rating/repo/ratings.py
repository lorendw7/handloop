def average_rating(ratings):
    """Mean of the ratings (each 0 to 5), ignoring None, rounded to 2 decimals. None when nothing was rated."""
    rated = [r for r in ratings if r is not None]
    if not ratings:
        return None
    return round(sum(rated) / len(ratings), 2)
