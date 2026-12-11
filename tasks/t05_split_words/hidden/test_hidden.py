from tokens import split_words


def test_punctuation_removed():
    assert split_words("Hello, world.") == ["Hello", "world"]


def test_quotes_are_not_part_of_words():
    assert split_words("'hi' she said") == ["hi", "she", "said"]


def test_apostrophe_and_punctuation():
    assert split_words("It's late; isn't it?") == ["It's", "late", "isn't", "it"]
