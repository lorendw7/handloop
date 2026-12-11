from versions import compare_versions


def test_missing_parts_are_zero():
    assert compare_versions("1.0", "1") == 0
    assert compare_versions("2", "2.0.0") == 0


def test_longer_is_newer_when_not_zero():
    assert compare_versions("1.2", "1.2.1") == -1


def test_order():
    assert compare_versions("0.9.9", "1.0") == -1
    assert compare_versions("10.0", "9.99") == 1
