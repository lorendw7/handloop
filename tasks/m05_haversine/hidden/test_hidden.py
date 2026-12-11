from geo.distance import haversine_km
from geo.route import route_length_km


def test_tokyo_osaka():
    d = route_length_km([(35.6812, 139.7671), (34.7025, 135.4959)])
    assert abs(d - 403.06) < 0.5


def test_one_degree_on_equator():
    assert abs(haversine_km(0, 0, 0, 1) - 111.19) < 0.05


def test_route_adds_legs():
    d = route_length_km([(0, 0), (0, 1), (0, 2)])
    assert abs(d - 222.39) < 0.05
