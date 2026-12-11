from geo.route import route_length_km


def test_one_point():
    assert route_length_km([(35.0, 139.0)]) == 0


def test_same_point_twice():
    assert route_length_km([(35.0, 139.0), (35.0, 139.0)]) == 0
