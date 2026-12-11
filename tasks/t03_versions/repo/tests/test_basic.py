from versions import compare_versions


def test_same():
    assert compare_versions("2.1", "2.1") == 0


def test_two_digit_part():
    assert compare_versions("1.10", "1.9") == 1
