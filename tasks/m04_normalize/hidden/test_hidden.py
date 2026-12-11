from text.normalize import normalize
from text.search import contains, find_all


def test_spaces_in_items():
    assert find_all("apple", [" Apple ", "pear", "APPLE"]) == [0, 2]


def test_spaces_in_query():
    assert contains(" pear", ["Pear"])


def test_inner_spaces_kept():
    assert normalize("  New York ") == "new york"
