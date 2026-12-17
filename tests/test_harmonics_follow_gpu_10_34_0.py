"""10.34.0: the MAGI PHASE HARMONICS waves follow the GPU load (owner, 15 Dec 2026: "Yes, follow GPU").

Slow and low when the graphics card is quiet, faster and taller as it works harder; the shown load eases towards each
reading; without a GPU reading the waves keep 10.31.0's fixed pace and height.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components import magi_sync as ms

BOX = ms.HARMONICS_BOTTOM - ms.HARMONICS_TOP - 16  # the waves' box between the rails


def snapshot(usage):
    return {"latest": {"gpu": {"usage_percent": usage}}}


def test_the_gpu_load_is_read_from_the_telemetry_snapshot():
    assert ms.gpu_load(snapshot(47.0)) == pytest.approx(0.47)
    assert ms.gpu_load(snapshot(130)) == 1.0
    assert ms.gpu_load(snapshot(-5)) == 0.0
    for missing in (snapshot(None), snapshot("busy"), snapshot(True), snapshot(float("nan")), {}, None,
                    {"latest": {"gpu": {"status": "unavailable"}}}, {"latest": None}):
        assert ms.gpu_load(missing) is None


def test_a_busy_card_makes_the_waves_faster_and_taller_and_no_reading_keeps_the_old_look():
    assert ms.wave_speed(0.0) < ms.wave_speed(0.5) < ms.wave_speed(1.0)
    assert ms.wave_height(0.0) < ms.wave_height(0.5) < ms.wave_height(1.0)
    assert ms.wave_speed(None) == ms.FIXED_SPEED == 1.55
    assert ms.wave_height(None) == ms.FIXED_HEIGHT == 0.36
    assert ms.wave_speed(0.05) < ms.FIXED_SPEED < ms.wave_speed(0.9)
    reading = ms.reading({}, [])
    quiet = ms.build_harmonics(reading, 0.0, moving=True, load=0.05, phase=0.0)
    busy = ms.build_harmonics(reading, 0.0, moving=True, load=0.95, phase=0.0)
    unknown = ms.build_harmonics(reading, 0.0, moving=True, phase=0.0)
    assert quiet.data["height"] < unknown.data["height"] < busy.data["height"]
    assert unknown.data["height"] == pytest.approx(BOX * 0.36, abs=0.01)
    assert busy.data["height"] < BOX / 2  # the tallest wave stays between the rails
    assert (quiet.data["load"], unknown.data["load"]) == (0.05, None)


def test_the_shown_load_eases_towards_a_new_reading_instead_of_jumping():
    assert ms.ease_load(None, 0.8, 0.07) == 0.8      # the first reading is shown at once
    assert ms.ease_load(0.2, None, 0.07) is None     # the reading is gone: back to the fixed look
    step = ms.ease_load(0.1, 0.9, 0.066)
    assert 0.1 < step < 0.2
    assert ms.ease_load(0.1, 0.9, 6.0) == pytest.approx(0.9, abs=0.01)
    assert ms.ease_load(0.5, 0.5, 1.0) == 0.5


def test_the_phase_moves_the_waves_and_motion_off_holds_them():
    reading = ms.reading({}, [])

    def first_point(control):
        path = next(s for s in control.content.shapes if getattr(s, "data", None) == {"role": "harmonics_signal"})
        return path.elements[0].y

    a = ms.build_harmonics(reading, 0.0, moving=True, load=0.5, phase=0.0)
    b = ms.build_harmonics(reading, 0.0, moving=True, load=0.5, phase=1.0)
    still = ms.build_harmonics(reading, 99.0, moving=False, load=0.5, phase=1.0)
    assert first_point(a) != first_point(b)
    assert first_point(still) == first_point(a)


def test_the_waves_run_faster_while_the_card_is_busy():
    def run_for(usage):
        state = make_gui_state("eva")
        state.telemetry_snapshot = snapshot(usage)
        now = 100.0
        for _ in range(16):  # about a second of the fast tick
            gui._advance_harmonics(state, now)
            now += 0.066
        return state.harmonics_phase, state.harmonics_load

    quiet, quiet_load = run_for(5)
    busy, busy_load = run_for(95)
    assert (quiet_load, busy_load) == (pytest.approx(0.05), pytest.approx(0.95))
    assert 0 < quiet < busy < 2 * math.pi
    assert busy / quiet > 3


def test_a_long_pause_does_not_send_the_waves_spinning():
    state = make_gui_state("eva")
    state.telemetry_snapshot = snapshot(50)
    gui._advance_harmonics(state, 10.0)
    gui._advance_harmonics(state, 70.0)  # a minute minimised
    assert state.harmonics_phase == pytest.approx(ms.wave_speed(0.5) * 1.0)


def _ticking_board(usage):
    class Page(SmokePage):
        updates: list = []

        def update(self, *controls):
            self.updates.append(controls)

    state = make_gui_state("eva")
    state.deliberation_viewer_open = True
    state.reduced_motion = False
    state.directorate_animation = True
    state.monolith_statuses = {AETERNUM: "APPROVE", RATIONALIS: "APPROVE", BELLATOR: "THINKING", ARBITER: "ONLINE"}
    state.deliberation_pending = {BELLATOR: "round 1 / assessment"}
    state.telemetry_snapshot = snapshot(usage)
    page = Page()
    gui._render_page(page, state)
    page.window = SimpleNamespace(minimized=False)
    return Page, page, state


@pytest.mark.parametrize("usage, expected", [(88, 0.88), (None, None)])
def test_the_fast_tick_draws_the_waves_at_the_gpu_load(monkeypatch, usage, expected):
    Page, page, state = _ticking_board(usage)
    waits = iter([False, False, True])
    monkeypatch.setattr(state.ui_stopped, "wait", lambda timeout=None: next(waits))
    Page.updates.clear()
    gui._tick_board_motion(page, state)
    waves = [c for controls in Page.updates for c in controls
             if isinstance(getattr(c, "data", None), dict) and c.data.get("role") == ms.HARMONICS_ROLE]
    assert waves
    load = waves[-1].data["load"]
    assert load == (pytest.approx(expected) if expected is not None else None)
    assert waves[-1].data["height"] == pytest.approx(BOX * ms.wave_height(expected), abs=0.01)


def test_the_board_draws_the_gpu_load_before_the_tick_has_run():
    state = make_gui_state("eva")
    state.telemetry_snapshot = snapshot(60)
    state.reduced_motion, state.directorate_animation = True, True  # 10.36.1: motion off, the waves still move
    waves = ms.find_harmonics(gui._board_sync(state))
    assert waves.data["moving"] is True
    assert waves.data["load"] == pytest.approx(0.6)


@pytest.mark.parametrize("reduced, animation", [(True, True), (False, False)])
def test_the_waves_keep_moving_with_motion_off(monkeypatch, reduced, animation):
    """10.36.1 (owner, 17 Dec 2026: "the harmonic phase should always be moving"): with motion off the fast tick
    still advances and redraws the waves, and only them."""
    Page, page, state = _ticking_board(50)
    state.reduced_motion, state.directorate_animation = reduced, animation
    clock = iter([10.0, 10.5, 11.0])
    monkeypatch.setattr(gui.time, "monotonic", lambda: next(clock))
    waits = iter([False, False, False, True])
    monkeypatch.setattr(state.ui_stopped, "wait", lambda timeout=None: next(waits))
    sent = []  # each frame's data as it is sent (the controls themselves are redrawn in place)
    monkeypatch.setattr(page, "update", lambda *controls: sent.append([dict(c.data) for c in controls]))
    gui._tick_board_motion(page, state)
    # 10.37.0: the waves and the synchronization lines' pulses, and nothing else
    assert len(sent) == 3
    assert all([data.get("role") for data in frame] == [ms.HARMONICS_ROLE, ms.PULSES_ROLE] for frame in sent)
    assert all(frame[0]["moving"] is True for frame in sent)
    shares = [frame[1]["shares"] for frame in sent]
    assert shares[0] != shares[1] and shares[1] != shares[2]
    assert state.harmonics_phase == pytest.approx(ms.wave_speed(state.harmonics_load) * 1.0, rel=0.2)
