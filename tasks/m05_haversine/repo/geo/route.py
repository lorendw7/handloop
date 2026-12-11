from geo.distance import haversine_km


def route_length_km(points):
    """Total length of a route through (lat, lon) points."""
    return sum(haversine_km(*a, *b) for a, b in zip(points, points[1:]))
