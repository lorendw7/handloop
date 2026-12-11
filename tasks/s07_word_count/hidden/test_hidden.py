from wordcount import count_words, most_common


def test_keys_are_lowercase():
    assert count_words("Dog DOG dog") == {"dog": 3}


def test_most_common():
    assert most_common("Dog dog DOG cat") == [("dog", 3)]


def test_apostrophes_kept():
    assert count_words("Don't don't") == {"don't": 2}
