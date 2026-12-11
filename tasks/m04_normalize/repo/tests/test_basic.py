from text.search import find_all


def test_case():
    assert find_all("Apple", ["apple", "pear"]) == [0]
