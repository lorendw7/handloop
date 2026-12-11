from slug import slugify


def test_spaced_dash():
    assert slugify("a - b") == "a-b"


def test_trim():
    assert slugify("  Trim me  ") == "trim-me"


def test_already_a_slug():
    assert slugify("Already-slugged") == "already-slugged"


def test_symbols_removed():
    assert slugify("C++ & Python") == "c-python"
