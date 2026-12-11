from titles import title_case


def test_mixed_case_words_still_fixed():
    assert title_case("hELLO wORLD") == "Hello World"


def test_several_acronyms():
    assert title_case("the USA and UK") == "The USA And UK"


def test_single_letters():
    assert title_case("a b C") == "A B C"
