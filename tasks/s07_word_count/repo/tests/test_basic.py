from wordcount import count_words


def test_simple():
    assert count_words("a b a") == {"a": 2, "b": 1}


def test_case_is_ignored():
    assert count_words("The cat and the hat")["the"] == 2
