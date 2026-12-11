import pytest
from grades import letter


def test_every_boundary():
    assert [letter(s) for s in (90, 80, 70, 60)] == ["A", "B", "C", "D"]


def test_just_below():
    assert [letter(s) for s in (89, 79, 69, 59)] == ["B", "C", "D", "F"]


def test_out_of_range():
    with pytest.raises(ValueError):
        letter(101)
