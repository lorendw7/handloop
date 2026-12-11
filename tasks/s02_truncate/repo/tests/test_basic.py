from textutils import truncate


def test_short_text_unchanged():
    assert truncate("hello", 10) == "hello"


def test_cut_text_fits_the_limit():
    assert truncate("hello world", 8) == "hello..."
