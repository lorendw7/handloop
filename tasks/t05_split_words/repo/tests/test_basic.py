from tokens import split_words


def test_plain():
    assert split_words("to be or not") == ["to", "be", "or", "not"]


def test_apostrophe():
    assert split_words("don't stop") == ["don't", "stop"]
