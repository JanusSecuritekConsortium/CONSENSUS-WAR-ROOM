"""10.26.0: the activity-limit countdown on the LIVE DELIBERATION board (owner, 12 Dec 2026: "Could you do the timer?
That's exactly how in Evangelion. Same ticking with milliseconds"). Example data only; no window opens."""
from __future__ import annotations

from types import SimpleNamespace

import flet.canvas as cv

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components import activity_clock as ac
from ui.components.deliberation_board import build_deliberation_board
from ui.themes.catalog import THEMES


def texts(container, role):
    return [s.text for s in container.content.shapes if isinstance(s, cv.Text) and (s.data or {}).get("role") == role]


def test_digits_show_minutes_seconds_and_hundredths():
    assert ac.digits(1500) == "25:00:00"
    assert ac.digits(59.994) == "00:59:99"
    assert ac.digits(0) == ac.digits(-3) == "00:00:00"
    assert ac.digits(10 ** 6) == "99:59:99"


def test_clock_counts_stops_when_the_answer_arrives_and_reaches_the_limit():
    clock = ac.Clock(started=100.0, limit=1500.0)
    assert ac.remaining(clock, 160.5) == 1439.5 and ac.phase(clock, 160.5) == "counting"
    stopped = ac.Clock(100.0, 1500.0, stopped=130.0)
    assert ac.remaining(stopped, 999.0) == 1470.0 and ac.phase(stopped, 999.0) == "stopped"
    assert ac.phase(clock, 1700.0) == "reached" and ac.remaining(clock, 1700.0) == 0.0


def test_limit_follows_the_voters_route(monkeypatch):
    from core.llm import online
    monkeypatch.setattr(online, "routes_for", lambda agent: [])
    assert ac.answer_limit(BELLATOR, 1500) == 1500.0
    cli = SimpleNamespace(provider=SimpleNamespace(subscription=True))
    api = SimpleNamespace(provider=SimpleNamespace(subscription=False))
    monkeypatch.setattr(online, "routes_for", lambda agent: [cli])
    assert ac.answer_limit(BELLATOR, 1500) == online.CLI_TIMEOUT_SECONDS
    monkeypatch.setattr(online, "routes_for", lambda agent: [api])
    assert ac.answer_limit(BELLATOR, 1500) == online.DEFAULT_TIMEOUT_SECONDS


def test_magi_clock_has_english_under_every_japanese_word():
    clock = ac.build_activity_clock(THEMES["eva"], ac.Clock(0.0, 1500.0), "MELCHIOR-1 · BELLATOR", 61.25)
    assert clock.data["digits"] == "23:58:75" and clock.data["state"] == "counting"
    # 10.31.0 (owner: the countdown "exactly like the one I'm referring to"): EVA-UI's own words and its whole chassis,
    # in its own column right of the board.
    from ui.components import magi_countdown
    assert texts(clock, "clock_title") == ["活動限界まで"] and texts(clock, "clock_title_english") == ["ACTIVE TIME REMAINING"]
    assert [s.text for s in clock.content.shapes if isinstance(s, cv.Text) and isinstance(s.data, dict)
            and s.data.get("role") == "countdown_power"] == ["内部", "外部"]
    assert (clock.left, clock.top) == (magi_countdown.LEFT, 0)


def test_last_minute_turns_the_digits_red_and_other_themes_use_their_own_words():
    theme = THEMES["wh40k"]
    late = ac.build_activity_clock(theme, ac.Clock(0.0, 100.0), "MUNITORUM TACTICUS · BELLATOR", 50.0)
    segment_colours = {s.paint.color for s in late.content.shapes if isinstance(s, cv.Path)}
    assert theme.error_color in segment_colours
    assert texts(late, "clock_title") == ["COGITATION LIMIT"] and texts(late, "clock_title_english") == []
    stopped = ac.build_activity_clock(theme, ac.Clock(0.0, 100.0, stopped=10.0), "x", 50.0)
    assert stopped.data["state"] == "stopped" and stopped.data["digits"] == "01:30:00"


def test_board_places_the_clock_over_the_right_hexagons():
    theme = THEMES["wh40k"]  # 10.31.0: the MAGI themes keep their hexagons; their countdown has its own column
    plain = build_deliberation_board(theme, {})
    clock = ac.build_activity_clock(theme, ac.Clock(0.0, 1500.0), "who", 1.0)
    with_clock = build_deliberation_board(theme, {}, clock=clock)
    assert ac.find_clock(with_clock) is clock and ac.find_clock(plain) is None
    def hexagons(board):
        inner = board.content
        canvas = inner.content if isinstance(getattr(inner, "content", None), cv.Canvas) else inner.controls[0]
        return [s for s in canvas.shapes if isinstance(s, cv.Path) and not s.data and len(s.elements) == 7]
    assert len(hexagons(plain)) - len(hexagons(with_clock)) == 12  # the right-hand grid (3 x 4) gives way


def test_vote_events_start_restart_and_stop_the_clock(monkeypatch):
    class Page(SmokePage):
        def update(self, *controls):
            self.updated = controls
    state = make_gui_state("eva")
    state.deliberation_viewer_open = True
    state.deliberation_pending = {BELLATOR: "round 1 / assessment"}
    state.deliberation_clocks = {BELLATOR: ac.Clock(10.0, 1500.0)}
    monkeypatch.setattr(gui.time, "monotonic", lambda: 50.0)
    gui._clock_progress(state, BELLATOR, "GENERATING")
    assert state.deliberation_clocks[BELLATOR] == ac.Clock(10.0, 1500.0, 50.0)
    gui._clock_progress(state, BELLATOR, "WAITING")  # a correction or backup: a new request, a new limit
    assert state.deliberation_clocks[BELLATOR] == ac.Clock(50.0, 1500.0)
    gui._clock_progress(state, AETERNUM, "WAITING")  # a voter without a clock is left alone
    assert AETERNUM not in state.deliberation_clocks
    state.monolith_statuses = {AETERNUM: "APPROVE", RATIONALIS: "APPROVE", BELLATOR: "THINKING", ARBITER: "ONLINE"}
    page = Page()
    gui._render_page(page, state)
    shown = ac.find_clock(state.live_panels["deliberation_board"][0])
    assert shown is not None and shown.data["digits"] == "25:00:00"
    assert "MELCHIOR-1 · BELLATOR" in texts(shown, "clock_who")
