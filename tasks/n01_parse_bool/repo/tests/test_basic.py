import pytest
from config import get_bool, parse_bool


def test_words():
    assert parse_bool("true") is True
    assert parse_bool("0") is False


def test_bad_value():
    with pytest.raises(ValueError):
        parse_bool("maybe")


def test_default(monkeypatch):
    monkeypatch.delenv("HL_FLAG", raising=False)
    assert get_bool("HL_FLAG", default=True) is True
