from titles import title_case


def test_plain():
    assert title_case("hello world") == "Hello World"


def test_acronym_kept():
    assert title_case("NASA rocket launch") == "NASA Rocket Launch"
