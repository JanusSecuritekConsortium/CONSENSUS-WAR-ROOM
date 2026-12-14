"""10.27.0: EVA-UI's colours and the MAGI cores' movement on the LIVE DELIBERATION board (owner, 12 Dec 2026: "add the
new animations and colours crediting the original author"). Example data only; no window opens."""
from __future__ import annotations

from pathlib import Path

import flet.canvas as cv

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components import activity_clock as ac
from ui.components import deliberation_board as db
from ui.themes.catalog import THEMES

ROOT = Path(__file__).resolve().parents[1]
WORKING = {AETERNUM: "APPROVE", RATIONALIS: "DENY", BELLATOR: "THINKING"}


def base_shapes(board):
    inner = board.content
    return inner.content.shapes if isinstance(getattr(inner, "content", None), cv.Canvas) else inner.controls[0].shapes


def layers(board, kind=None):
    return [part for part in db.motion_parts(board) if kind is None or part.data.get("kind") == kind]


def test_magi_board_uses_eva_ui_colours_and_other_themes_keep_theirs():
    board = db.build_deliberation_board(THEMES["eva"], WORKING)
    fills = {s.data["agent"]: s.paint.gradient.colors for s in base_shapes(board)
             if isinstance(s.data, dict) and s.data.get("role") == "board_panel" and s.paint.gradient}
    assert fills[AETERNUM][0] == db._shade(db.MAGI_MINT, 0.2) and fills[RATIONALIS][0] == db._shade(db.MAGI_ALERT, 0.2)
    assert db.fill_color(THEMES["wh40k"], "approve") != db.MAGI_MINT and db.accent(THEMES["wh40k"]) == THEMES["wh40k"].accent_color
    assert db.accent(THEMES["nerv"]) == db.MAGI_BLUE


def test_flicker_follows_magi_timing_and_never_passes_three_flashes_a_second():
    for agent in (AETERNUM, RATIONALIS, BELLATOR):
        _, spells = db._flicker_plan(agent)
        lit, dark = spells[0::2], spells[1::2]
        assert all(0.07 <= s <= 0.26 for s in lit) and all(s >= 0.05 for s in dark)
        assert all(a + b >= db.MIN_FLASH - 1e-9 for a, b in zip(lit, dark))
        samples = {db.flicker_lit(agent, 100 + k * 0.03) for k in range(200)}
        assert samples == {True, False}
    assert db.flicker_lit(BELLATOR, 123.4) == db.flicker_lit(BELLATOR, 123.4)  # the same moment looks the same


def test_computing_core_flickers_and_deliberating_blinks_only_with_motion_on_magi_themes():
    moving = db.build_deliberation_board(THEMES["eva"], WORKING, now=50.0)
    assert [part.data["agent"] for part in layers(moving, "flicker")] == [BELLATOR]
    sync = layers(moving, "sync")
    assert len(sync) == 1 and "審議中" in sync[0].content.shapes[0].text
    assert not [s for s in base_shapes(moving) if isinstance(s, cv.Text) and s.text == sync[0].content.shapes[0].text]
    assert layers(db.build_deliberation_board(THEMES["eva"], WORKING, now=50.0, reduced_motion=True)) == []
    assert layers(db.build_deliberation_board(THEMES["eva"], WORKING)) == []  # no clock time, nothing moves
    assert layers(db.build_deliberation_board(THEMES["wh40k"], WORKING, now=50.0)) == []
    assert db.motion_state({"kind": "sync"}, 10.3) == (True, 1.0)
    assert db.motion_state({"kind": "sync"}, 10.8) == (True, db.SYNC_DIM)


def test_a_landing_vote_locks_on_with_two_blinks_in_its_first_second():
    landed = {RATIONALIS: 100.0}
    board = db.build_deliberation_board(THEMES["nerv"], WORKING, now=100.3, landed=landed)
    lock = layers(board, "lock")
    assert [part.data["agent"] for part in lock] == [RATIONALIS] and lock[0].visible  # dark in the 2nd quarter
    data = lock[0].data
    pattern = [db.motion_state(data, 100.0 + k * 0.25)[0] for k in range(5)]
    assert pattern == [False, True, False, True, False]  # lit, dark, lit, dark, then held lit
    assert layers(db.build_deliberation_board(THEMES["nerv"], WORKING, now=101.5, landed=landed), "lock") == []


def test_clock_has_eva_ui_digits_and_red_on_magi_and_blinks_in_the_last_minute():
    clock = ac.build_activity_clock(THEMES["eva"], ac.Clock(0.0, 1500.0), "who", 61.25)
    colours = {s.paint.color for s in clock.content.shapes if isinstance(s, cv.Path)}
    assert {"#ff2218", "#4c1412"} <= colours
    assert len([s for s in clock.content.shapes if isinstance(s, cv.Circle)]) == 4  # two round colons
    late = ac.Clock(0.0, 100.0)
    lit = ac.build_activity_clock(THEMES["wh40k"], late, "x", 50.2)
    dim = ac.build_activity_clock(THEMES["wh40k"], late, "x", 50.7)
    calm = ac.build_activity_clock(THEMES["wh40k"], late, "x", 50.7, reduced_motion=True)
    faded = f"{THEMES['wh40k'].error_color},{ac.ALARM_DIM}"  # the digits at 0.28 in the dim half second
    paths = lambda c: {s.paint.color for s in c.content.shapes if isinstance(s, cv.Path)}  # noqa: E731
    assert faded in paths(dim) and faded not in paths(lit) and faded not in paths(calm)
    stopped = ac.build_activity_clock(THEMES["nerv"], ac.Clock(0.0, 100.0, stopped=10.0), "x", 50.7)
    assert stopped.data["state"] == "stopped" and stopped.data["lamp"] == "STOP"  # 10.31.0: EVA-UI's STOP lamp
    layout = ac.digit_layout("25:00:00", 11.0, 52.0)
    assert layout[-1][1] + 56 * layout[-1][3] < ac.WIDTH - 4  # the hundredths fit inside the box
    assert layout[7][2] + 100 * layout[7][3] == layout[0][2] + 100 * layout[0][3]  # same baseline


def test_the_fast_tick_switches_only_the_parts_that_changed(monkeypatch):
    class Page(SmokePage):
        updates = []

        def update(self, *controls):
            self.updates.append(controls)
    state = make_gui_state("eva")
    state.deliberation_viewer_open = True
    state.reduced_motion = False
    state.directorate_animation = True
    state.monolith_statuses = {AETERNUM: "APPROVE", RATIONALIS: "APPROVE", BELLATOR: "THINKING", ARBITER: "ONLINE"}
    state.deliberation_pending = {BELLATOR: "round 1 / assessment"}
    page = Page()
    gui._render_page(page, state)
    board = state.live_panels["deliberation_board"][0]
    flicker = layers(board, "flicker")[0]
    flicker.visible = not db.flicker_lit(BELLATOR, 500.0)  # out of step, so the tick must switch it
    monkeypatch.setattr(gui.time, "monotonic", lambda: 500.0)
    waits = iter([False, True])
    monkeypatch.setattr(state.ui_stopped, "wait", lambda timeout=None: next(waits))
    Page.updates.clear()
    gui._tick_board_motion(page, state)
    assert flicker.visible is db.flicker_lit(BELLATOR, 500.0)
    assert Page.updates and flicker in Page.updates[-1]


def test_credits_name_both_authors_with_their_licences():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "EVA-UI" in notices and "Soham Waychal" in notices and "https://www.ff.bio/ui/evangelion" in notices
    assert "gonzalo-/magi" in notices and "Copyright (c) 2026 gonzalo@x61.sh" in notices
    assert notices.count("MIT License") >= 2 and notices.count("THE SOFTWARE IS PROVIDED \"AS IS\"") == 2
    assert "THIRD_PARTY_NOTICES.md" in (ROOT / "README.md").read_text(encoding="utf-8")
