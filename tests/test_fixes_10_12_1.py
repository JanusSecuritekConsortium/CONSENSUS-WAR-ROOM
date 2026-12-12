"""10.12.1, from the review of 3 Dec 2026 (Codex): in 10.12.0 a conditional approval looked exactly like a plain
approval in the themes with their own vote words, and the pulse timer kept redrawing under reduced motion.
Example data only; no window opens."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.models import FinalVerdict
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components.deliberation_board import build_deliberation_board, status_words
from ui.components.deliberation_style import STYLES
from ui.deliberation import vote_badge, verdict_banner
from ui.themes.catalog import THEMES


def board_texts(board, role):
    inner = board.content  # since 10.28.0 a MAGI board is a stack: canvas first
    canvas = inner.controls[0] if hasattr(inner, "controls") else inner.content
    return [s.text for s in canvas.shapes if isinstance(s.data, dict) and s.data.get("role") == role]


def texts(control):
    found = [control.value] if isinstance(getattr(control, "value", None), str) else []
    for child in getattr(control, "controls", None) or []:
        found += texts(child)
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        found += texts(content)
    return found


@pytest.mark.parametrize("key", sorted(STYLES))
def test_a_conditional_approval_never_looks_like_a_plain_approval(key):
    theme = THEMES[key]
    plain = build_deliberation_board(theme, {}, verdict="APPROVE")
    conditional = build_deliberation_board(theme, {}, verdict="CONDITIONAL_APPROVAL")
    assert board_texts(plain, "board_verdict") != board_texts(conditional, "board_verdict")
    assert board_texts(conditional, "board_verdict") == ["CONDITIONAL APPROVAL"]
    assert board_texts(conditional, "board_arbiter_title") == ["ARBITER"]
    assert "CONDITIONAL APPROVAL" in board_texts(conditional, "board_line")  # the RESOLUTION box
    style = STYLES[key]
    full = verdict_banner(theme, style, SimpleNamespace(verdict=FinalVerdict.APPROVE, confidence=.9, reason=""))
    cond = verdict_banner(theme, style, SimpleNamespace(verdict=FinalVerdict.CONDITIONAL_APPROVAL, confidence=.9,
                                                        reason=""))
    assert texts(full)[1] != texts(cond)[1] and texts(cond)[1] == "CONDITIONAL APPROVAL"
    voter = build_deliberation_board(theme, {AETERNUM: "APPROVE", RATIONALIS: "CONDITIONAL"})
    words = dict(zip((AETERNUM, RATIONALIS, BELLATOR), board_texts(voter, "board_word")))
    assert words[RATIONALIS] == "CONDITIONAL" and words[AETERNUM] != "CONDITIONAL"
    assert texts(vote_badge(theme, style, "CONDITIONAL")[0]) == ["CONDITIONAL"]


def test_plain_votes_keep_the_themes_words():
    theme = THEMES["arasaka"]
    assert status_words(theme, "APPROVE") == ("approve", "RATIFIED", "APPROVE")
    assert status_words(theme, "DENIED", verdict=True) == ("deny", "VETOED", "DENIED")
    assert status_words(theme, "ESCALATE") == ("hold", "TABLED", "ESCALATE")              # a voter's hold
    assert status_words(theme, "ESCALATE", verdict=True) == ("hold", "ESCALATE", "ESCALATE")  # a hold verdict
    assert status_words(THEMES["military"], "CONDITIONAL_APPROVAL", verdict=True)[1] == "CONDITIONAL APPROVAL"


@pytest.mark.parametrize("calm", ["reduced_motion", "animation_off"])
def test_reduced_motion_stops_the_pulse_redraws(calm):
    updated = []

    class Page(SmokePage):
        def update(self, *controls):
            updated.extend(controls)

    state = make_gui_state("military")
    state.deliberation_viewer_open = True
    page = Page()
    gui._render_page(page, state)
    state.deliberation_pending = {AETERNUM: "round 1 / assessment"}
    state.monolith_statuses = {**state.monolith_statuses, AETERNUM: "THINKING"}
    if calm == "reduced_motion":
        state.reduced_motion = True
    else:
        state.directorate_animation = False
    gui._pulse_deliberation(page, state)
    assert not updated
