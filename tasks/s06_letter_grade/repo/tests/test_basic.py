from grades import letter


def test_clear_cases():
    assert letter(95) == "A"
    assert letter(10) == "F"


def test_ninety_is_an_a():
    assert letter(90) == "A"
