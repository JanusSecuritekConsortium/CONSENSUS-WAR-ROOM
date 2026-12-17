"""10.37.0: the MAGI SYNCHRONIZATION lines move all the time (owner, 18 Dec 2026: "Move all the time").

A pulse runs along each line from the voter's name to its point on the scale; the lines themselves stay where the
reading puts them. Example data only; no model is called and no window opens."""
from __future__ import annotations

import math

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from tests.helpers.gui_harness import make_gui_state
from ui import flet_app as gui
from ui.components import magi_sync as ms


def _reading(**offsets) -> ms.Reading:
    states = {agent: ms.state_of(value) for agent, value in offsets.items()}
    return ms.Reading(offsets=offsets, states=states, state="lock")


def _pulse_points(container) -> dict:
    return {s.data["agent"]: (s.x, s.y) for s in container.content.shapes
            if isinstance(getattr(s, "data", None), dict) and s.data.get("role") == "sync_pulse"}


def test_every_line_has_a_pulse_that_moves_with_time():
    result = _reading(**{AETERNUM: 5.0, RATIONALIS: -20.0, BELLATOR: 40.0})
    early, later = ms.build_sync_pulses(result, 10.0), ms.build_sync_pulses(result, 10.5)
    assert set(_pulse_points(early)) == set(ms.CHANNELS)
    assert all(_pulse_points(early)[a] != _pulse_points(later)[a] for a in ms.CHANNELS)


def test_voters_that_have_not_answered_still_get_a_moving_pulse():
    early, later = ms.build_sync_pulses(ms.Reading(), 1.0), ms.build_sync_pulses(ms.Reading(), 1.7)
    assert set(_pulse_points(early)) == set(ms.CHANNELS)
    assert _pulse_points(early) != _pulse_points(later)


@pytest.mark.parametrize("share", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_a_pulse_stays_on_its_line(share):
    for k, offset in enumerate((12.0, -45.0, None)):
        points = ms._line_points(k, offset)
        x, y = ms._along(points, share)
        on_a_segment = any(
            abs(math.dist(a, (x, y)) + math.dist((x, y), b) - math.dist(a, b)) < 1e-6
            for a, b in zip(points, points[1:]))
        assert on_a_segment


def test_the_pulse_runs_from_the_name_to_the_point_on_the_scale():
    points = ms._line_points(0, 30.0)
    assert ms._along(points, 0.0) == points[0]
    assert ms._along(points, 1.0) == pytest.approx(points[-1])
    assert points[-1] == (ms.plot_x(30.0), ms.PLOT_AXIS)


def test_the_board_carries_the_pulses_with_motion_on_and_off():
    state = make_gui_state("eva")
    for reduced in (False, True):
        state.reduced_motion = reduced
        assert ms.find_sync_pulses(gui._board_sync(state)) is not None
