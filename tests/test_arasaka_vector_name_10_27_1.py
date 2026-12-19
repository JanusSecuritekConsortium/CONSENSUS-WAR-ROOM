"""10.27.1: the voter's name in the verdict panel's TRIBUNAL VECTOR row is readable in every theme.

On Arasaka it was drawn in the theme's secondary colour #1a1a1a on the panel's #151515 (contrast 1.05), so only
"APPROVE 84%" showed. A colour that nearly vanishes now gives way to the theme's own secondary text colour; the other
themes keep their colour unchanged.
"""
from __future__ import annotations

from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from ui.components.verdict_panel import VERDICT_MIN_CONTRAST, _vote_breakdown, _readable_secondary
from ui.directorate import contrast_ratio
from ui.themes.catalog import THEMES


def _texts(control):
    found = []
    stack = [control]
    while stack:
        item = stack.pop()
        if getattr(item, "value", None) is not None and hasattr(item, "color"):
            found.append(item)
        stack.extend(getattr(item, "controls", None) or [])
        if getattr(item, "content", None) is not None:  # 10.38.0: each voter row sits in a box of fixed height
            stack.append(item.content)
    return found


def test_every_theme_draws_the_voter_name_readably():
    for key, theme in THEMES.items():
        color = _readable_secondary(theme)
        assert contrast_ratio(color, theme.surface_color) >= VERDICT_MIN_CONTRAST, key


def test_arasaka_uses_its_secondary_text_colour():
    theme = THEMES["arasaka"]
    assert contrast_ratio(theme.secondary_color, theme.surface_color) < VERDICT_MIN_CONTRAST  # the old, invisible name
    assert _readable_secondary(theme) == theme.secondary_text


def test_the_other_themes_keep_their_colour():
    for key, theme in THEMES.items():
        if key != "arasaka":
            assert _readable_secondary(theme) == theme.secondary_color, key


def test_the_row_shows_the_name_in_that_colour():
    theme = THEMES["arasaka"]
    vote = Vote(node_key="RATIONALIS", role="logic", vote=VoteValue.APPROVE, confidence=0.84,
                reasoning="Small, reversible pilot.")
    result = TribunalResult(query="Run a 90-day pilot.", verdict=FinalVerdict.APPROVE, confidence=0.84,
                            reason="All approve.", votes={"RATIONALIS": vote}, vote_distribution={"APPROVE": 1},
                            quorum_met=True, review_triggers=[], session_id="example-0004", theme="arasaka")
    name = theme.monolith_labels.get("RATIONALIS", {"node": "RATIONALIS"})["node"]
    row = [text for text in _texts(_vote_breakdown(theme, result)) if text.value == name]
    assert row and row[0].color == theme.secondary_text
