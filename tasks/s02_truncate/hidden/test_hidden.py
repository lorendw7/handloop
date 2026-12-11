from textutils import truncate


def test_exact_length_unchanged():
    assert truncate("abcdefghij", 10) == "abcdefghij"


def test_one_over():
    assert truncate("abcdefghijk", 10) == "abcdefg..."


def test_never_longer_than_limit():
    for limit in range(3, 20):
        assert len(truncate("x" * 30, limit)) <= limit


def test_limit_three():
    assert truncate("abcdef", 3) == "..."
