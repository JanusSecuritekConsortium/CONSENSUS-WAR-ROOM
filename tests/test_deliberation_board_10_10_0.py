"""10.10.0: the tribunal board at the top of LIVE DELIBERATION, after the three-computer vote screen the owner sent
("why not make under a deliberation you can see something like the picture"). Example data only; no window opens."""
from __future__ import annotations

import flet as ft
import flet.canvas as cv
import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from core.models import FinalVerdict
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components.deliberation_board import HEIGHT, WIDTH, _shade, build_deliberation_board, panel_state
from ui.components.monolith_panel import feedback_color
from ui.themes.catalog import THEMES

SPLIT = {AETERNUM: "APPROVE", RATIONALIS: "APPROVE", BELLATOR: "DENY", ARBITER: "ONLINE"}


def shapes(board):
    inner = board.content  # since 10.28.0 a MAGI board is a stack: canvas first, then vignette and grain
    canvas = inner.controls[0] if isinstance(inner, ft.Stack) else inner.content
    assert isinstance(canvas, cv.Canvas) and (canvas.width, canvas.height) == (WIDTH, HEIGHT)
    return canvas.shapes


def find(board, role, **match):
    return [shape for shape in shapes(board) if isinstance(shape.data, dict) and shape.data.get("role") == role
            and all(shape.data.get(key) == value for key, value in match.items())]


def text(board, role, **match):
    return [shape.text for shape in find(board, role, **match)]


def test_each_voter_panel_shows_its_vote():
    board = build_deliberation_board(THEMES["military"], SPLIT, proposal="Put name cards on the doors?")
    kinds = {shape.data["agent"]: shape.data["kind"] for shape in find(board, "board_panel")}
    assert kinds == {AETERNUM: "approve", RATIONALIS: "approve", BELLATOR: "deny"}
    assert text(board, "board_word", agent=BELLATOR) == ["DENY"]
    assert text(board, "board_name", agent=RATIONALIS) == ["LOGICAL ANALYSIS MATRIX"]  # the theme's name (10.10.3)
    assert text(board, "board_small", agent=RATIONALIS) == ["RATIONALIS"]
    assert text(board, "board_centre") == ["CONSENSUS"]
    assert "APPROVE 2 · DENY 1 · HOLD 0" in text(board, "board_line", box="resolution")
    assert text(board, "board_line", box="motion") == ["Put name cards on the doors?"]


def test_a_decided_panel_is_filled_with_the_vote_colour():
    theme = THEMES["military"]
    board = build_deliberation_board(theme, SPLIT)
    deny = find(board, "board_panel", agent=BELLATOR)[0]
    assert deny.paint.gradient.colors == [_shade(feedback_color(theme, "DENY"), 0.2),
                                          _shade(feedback_color(theme, "DENY"), -0.15)]
    approve = find(board, "board_panel", agent=AETERNUM)[0]
    assert approve.paint.gradient.colors[0] == _shade(feedback_color(theme, "APPROVE"), 0.2)


@pytest.mark.parametrize("key", ["eva", "nerv"])
def test_the_magi_themes_use_the_magi_names_and_japanese_words(key):
    board = build_deliberation_board(THEMES[key], SPLIT)
    assert text(board, "board_centre") == ["MAGI"]
    assert text(board, "board_name", agent=RATIONALIS) == ["CASPER-3"]
    assert text(board, "board_name", agent=AETERNUM) == ["BALTHASAR-2"]
    assert text(board, "board_name", agent=BELLATOR) == ["MELCHIOR-1"]
    assert text(board, "board_word", agent=AETERNUM) == ["承認"] and text(board, "board_word", agent=BELLATOR) == ["否定"]
    assert text(board, "board_small", agent=BELLATOR) == ["BELLATOR · DENY"]  # the voter's own name and the meaning


def test_voters_still_working_and_waiting():
    statuses = {AETERNUM: "THINKING", RATIONALIS: "QUEUED", BELLATOR: "ABSTAIN"}
    board = build_deliberation_board(THEMES["military"], statuses, round_label="Round 2/3: critique",
                                     lifecycle="DELIBERATING")
    assert text(board, "board_word", agent=AETERNUM) == ["DELIBERATING"]
    assert text(board, "board_word", agent=RATIONALIS) == ["STANDBY"]
    assert text(board, "board_word", agent=BELLATOR) == ["ABSTAIN"]
    assert find(board, "board_panel", agent=RATIONALIS)[0].paint.gradient is None  # not answered: not filled
    lines = text(board, "board_line", box="resolution")
    assert lines[:2] == ["Round 2/3: critique", "DELIBERATING"] and lines[2].endswith("HOLD 1")
    assert find(board, "board_verdict")[0].data["kind"] == "working"
    magi = build_deliberation_board(THEMES["eva"], statuses)
    assert text(magi, "board_word", agent=AETERNUM) == ["審議中"]


def test_arbiter_shows_the_verdict():
    board = build_deliberation_board(THEMES["military"], SPLIT, verdict="NO_CONSENSUS")
    assert text(board, "board_verdict") == ["NO CONSENSUS"]
    assert find(board, "board_arbiter")[0].data["kind"] == "hold"
    assert text(build_deliberation_board(THEMES["military"], {}), "board_verdict") == ["AWAITING"]


@pytest.mark.parametrize("status,kind", [("APPROVE", "approve"), ("DENIED", "deny"), ("ESCALATE", "hold"),
                                         ("GENERATING", "working"), ("ERROR", "error"), ("ONLINE", "idle"), ("", "idle")])
def test_every_status_has_a_panel_state(status, kind):
    assert panel_state(status)[0] == kind


@pytest.mark.parametrize("key", list(THEMES))
def test_every_theme_draws_the_board(key):
    board = build_deliberation_board(THEMES[key], SPLIT, proposal="x" * 2000, round_label="Rerun 1 (round 4): revision",
                                     verdict="HUMAN_REVIEW_REQUIRED")
    assert len(find(board, "board_panel")) == 3 and find(board, "board_arbiter")
    assert board.alignment == ft.alignment.center  # centred above the assessments


def test_live_deliberation_shows_the_board_above_the_assessments_and_keeps_it_current(monkeypatch):
    class Page(SmokePage):
        def update(self, *controls):
            pass
    state = make_gui_state("eva")
    state.deliberation_viewer_open = True
    state.current_proposal = "Put name cards on the doors?"
    state.monolith_statuses = {AETERNUM: "THINKING", RATIONALIS: "QUEUED", BELLATOR: "QUEUED", ARBITER: "ONLINE"}
    page = Page()
    gui._render_page(page, state)
    board = state.live_panels["deliberation_board"][0]
    overlay = next(control for control in page.overlay if getattr(control, "data", None) == "live_deliberation")
    column = overlay.content.content.controls  # inside the striped frame since 10.12.0
    assert column[1] is board and column[2] is state.live_panels["deliberation_speaking"][0]
    assert column[3] is state.live_panels["deliberation_assessments"][0]
    state.monolith_statuses = {**state.monolith_statuses, AETERNUM: "APPROVE"}
    state.deliberation_round = "Round 1/3: assessment"
    gui._refresh_live_page(page, state)
    assert state.live_panels["deliberation_board"][0] is board  # updated in place, not rebuilt
    assert text(board, "board_word", agent=AETERNUM) == ["承認"]
    assert "Round 1/3: assessment" in text(board, "board_line", box="resolution")
    state.current_result = type("Result", (), {"verdict": FinalVerdict.APPROVE})()
    builder = state.live_panels["deliberation_board"][1]  # what the next refresh shows once ARBITER has ruled
    assert text(builder(), "board_verdict") == ["承認"]  # the theme's word since 10.12.0, with its meaning above
    assert text(builder(), "board_arbiter_title") == ["ARBITER · APPROVE"]


def test_shades():
    assert _shade("#808080", 0.5) == "#c0c0c0" and _shade("#808080", -0.5) == "#404040"
    assert _shade("not a colour", 0.2) == "not a colour"
