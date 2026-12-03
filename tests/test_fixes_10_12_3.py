"""10.12.3, from the 3 Dec 2026 review: a failed (malformed) answer is counted as ABSTAIN inside the engine, and its
LIVE DELIBERATION card showed the theme's ABSTAIN badge, as if it were a valid undecided vote, while the tribunal
board shows ERROR. The card now shows one INVALID badge in the theme's error colour. Example data only; no window
opens."""
from __future__ import annotations

import pytest

from config.names import RATIONALIS
from core.models import Vote, VoteValue
from ui.components.deliberation_board import status_words
from ui.components.deliberation_style import STYLES
from ui.deliberation import assessment_card, assessment_record
from ui.themes.catalog import THEMES


def walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        yield from walk(content)
    for child in getattr(control, "controls", None) or []:
        yield from walk(child)


def texts(control):
    return [str(c.value) for c in walk(control) if hasattr(c, "value") and isinstance(getattr(c, "value"), str)]


def badges(control):
    return [c for c in walk(control) if isinstance(getattr(c, "data", None), dict)
            and c.data.get("role") == "vote_badge"]


def card(key, valid):
    errors = [] if valid else ["missing field: vote"]
    vote = Vote(RATIONALIS, "security", VoteValue.ABSTAIN, .5, "Reasoning.", model="fixture-model",
                timestamp="2026-12-04T00:30:00", validation_errors=errors)
    record = assessment_record(vote, 1, "assessment")
    theme = THEMES[key] if key in THEMES else next(iter(THEMES.values()))
    return theme, record, assessment_card(theme, STYLES[key], record, None, {})


@pytest.mark.parametrize("key", sorted(STYLES))
def test_failed_answer_card_shows_invalid_not_abstain(key):
    theme, record, control = card(key, valid=False)
    assert record["valid"] is False and record["vote"] == "ABSTAIN"
    words = texts(control)
    assert "INVALID" in words
    _, word, english = status_words(theme, "ABSTAIN")
    assert word not in words and english not in words
    found = badges(control)
    assert [b.data["kind"] for b in found] == ["invalid"]
    assert found[0].bgcolor == theme.error_color


@pytest.mark.parametrize("key", sorted(STYLES))
def test_valid_abstain_card_keeps_the_themed_badge(key):
    theme, _, control = card(key, valid=True)
    words = texts(control)
    _, word, _ = status_words(theme, "ABSTAIN")
    assert word in words
    assert "INVALID" not in words
    assert all(b.data["kind"] != "invalid" for b in badges(control))
