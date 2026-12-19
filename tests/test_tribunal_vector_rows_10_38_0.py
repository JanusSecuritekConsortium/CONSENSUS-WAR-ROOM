"""Proposal 67 (owner, 2026-12-19: "Taller box"): TRIBUNAL VECTOR shows one row per voter, so every voter's vote is
visible, not only the first one, and the panel still fits the smallest review screen."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from ui.components import verdict_panel as vp
from ui.themes.catalog import THEMES

import test_arbiter_panel_bounds as bounds

VOTERS = ("RATIONALIS", "AETERNUM", "BELLATOR")


def _result() -> TribunalResult:
    votes = {key: Vote(node_key=key, role="voter", vote=VoteValue.APPROVE, confidence=0.8, reasoning="ok")
             for key in VOTERS}
    return TribunalResult(query="example", verdict=FinalVerdict.APPROVE, confidence=0.8, reason="Agreed.",
                          votes=votes, vote_distribution={"APPROVE": 3}, quorum_met=True, review_triggers=[],
                          session_id="vector-rows", theme="military")


def _rows(control) -> list:
    found = []
    data = getattr(control, "data", None)
    if isinstance(data, dict) and data.get("role") == "verdict_vote_row":
        found.append(control)
    content = getattr(control, "content", None)
    if content is not None:
        found += _rows(content)
    for child in getattr(control, "controls", []) or []:
        found += _rows(child)
    return found


@pytest.mark.parametrize("theme_key", sorted(THEMES))
def test_every_voter_has_a_row_inside_the_box(theme_key) -> None:
    panel = vp.build_verdict_panel(THEMES[theme_key], _result())
    rows = _rows(panel)
    assert [row.data["agent"] for row in rows] == list(VOTERS)
    used = sum(row.height for row in rows) + vp.VERDICT_VECTOR_ROW_SPACING * (len(rows) - 1)
    assert used <= vp.VERDICT_VECTOR_HEIGHT


def test_the_box_holds_three_voters_and_is_taller_than_before() -> None:
    assert vp.VERDICT_VECTOR_ROWS == len(VOTERS)
    assert vp.VERDICT_VECTOR_HEIGHT > 20


@pytest.mark.parametrize("theme_key", sorted(THEMES))
def test_the_panel_still_fits_the_smallest_review_screen(theme_key) -> None:
    for _width, height in bounds.VIEWPORTS:
        assert bounds.arbiter_content_required_height() <= bounds.arbiter_panel_available_height(height, theme_key)
