import pytest
from config import get_bool, parse_bool


def test_case():
    assert parse_bool("FALSE") is False
    assert parse_bool("On") is True


def test_spaces():
    assert parse_bool(" yes ") is True


def test_env(monkeypatch):
    monkeypatch.setenv("HL_FLAG", "TRUE")
    assert get_bool("HL_FLAG") is True


def test_still_rejects():
    with pytest.raises(ValueError):
        parse_bool(" maybe ")
