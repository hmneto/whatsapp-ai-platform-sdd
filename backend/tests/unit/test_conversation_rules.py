import pytest

from app.domain.conversations import normalize_user_text, validate_assistant_reply
from app.domain.providers import InvalidProviderReply


def test_normalize_text_trims_edges():
    assert normalize_user_text("  Olá  ") == "Olá"


@pytest.mark.parametrize("value", ["", "  \n\t"])
def test_rejects_blank_text(value):
    with pytest.raises(ValueError):
        normalize_user_text(value)


def test_rejects_text_over_4000_characters():
    with pytest.raises(ValueError):
        normalize_user_text("x" * 4001)


def test_accepts_text_at_4000_characters():
    assert len(normalize_user_text("x" * 4000)) == 4000


@pytest.mark.parametrize("value", ["", " \n\t"])
def test_rejects_empty_provider_reply(value):
    with pytest.raises(InvalidProviderReply):
        validate_assistant_reply(value)
