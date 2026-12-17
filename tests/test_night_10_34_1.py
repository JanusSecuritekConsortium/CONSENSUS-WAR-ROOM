"""10.34.1: the three minor fixes of the 15 Dec review.

1. A minus sign before a number counts: "-5 degrees" and "5 degrees" are no longer listed as settled.
2. A log or history file that cannot be read after a finished desktop vote keeps the verdict (no SUBMISSION FAILED).
3. With motion off, the PHASE HARMONICS waves stand at the current GPU load, not an old eased height.
"""

from __future__ import annotations

import pytest

from core.models import FinalVerdict
from core.voting.decision_points import _amounts, _numbers, _units, decision_points
from tests.helpers.gui_harness import make_gui_state
from tests.test_directorate import make_state, result_fixture
from tests.test_night_10_20_2 import _approve
from ui import flet_app as gui
from ui.components import magi_sync as ms


# ---- 1: a minus sign belongs to the number ----------------------------------------------------------------------------

def test_minus_five_and_five_degrees_differ() -> None:
    assert _numbers("Keep the chamber at -5 degrees") == ("-5",)
    assert _numbers("Keep the chamber at 5 degrees") == ("5",)
    points = decision_points(_approve(["Keep the chamber at -5 degrees"], ["Keep the chamber at 5 degrees"], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")


def test_the_typographic_minus_and_the_hyphen_agree() -> None:
    assert _numbers("Keep the chamber at −5 degrees") == _numbers("Keep the chamber at -5 degrees") == ("-5",)
    first, second = "Keep the chamber at −5 degrees", "Keep the chamber at -5 degrees"
    points = decision_points(_approve([first], [second], [first]))
    assert len(points["settled"]) == 1 and not points["decide"]


@pytest.mark.parametrize("text, numbers", [
    ("Pause for 5-10 days", ("5", "10")),
    ("Retry 5 - 10 times", ("5", "10")),
    ("Keep logs twenty-five days", ("25",)),
    ("Score 3.5-4 at most", ("3.5", "4")),
    ("Use model x-5 GB", ("5",)),
])
def test_a_hyphen_after_a_word_or_number_is_not_a_minus(text, numbers) -> None:
    assert _numbers(text) == numbers


def test_numbers_and_units_stay_paired_with_a_sign() -> None:
    assert _units("Wait -5 days then 3 hours") == ("day", "hour")
    assert _amounts("Wait -5 days") == ("time:-432000",)


# ---- 2: an unreadable log or history file after the verdict ------------------------------------------------------------

def test_an_unreadable_log_or_history_keeps_the_finished_vote(monkeypatch) -> None:
    state = make_state()
    state.config.backend = "mock"
    state.logs, state.recent_decisions = ["earlier log"], ["earlier decision"]
    vote = result_fixture().votes["BELLATOR"]
    orchestrator = type("O", (), {"cast_votes": lambda self, *a, **kw: {"BELLATOR": vote},
                                  "attach_audit": lambda self, r: None})()
    monkeypatch.setattr(gui, "create_proposal", lambda **kwargs: {"proposal_id": "fixture"})
    monkeypatch.setattr(gui, "build_context_packet", lambda query: {})
    monkeypatch.setattr(gui, "VotingOrchestrator", lambda *a: orchestrator)
    monkeypatch.setattr(gui, "record_result", lambda result: None)
    monkeypatch.setattr(gui, "log_decision_trace", lambda result: None)
    monkeypatch.setattr(gui, "link_decision_trace_to_proposal", lambda *a, **kw: {})
    monkeypatch.setattr(gui, "upsert_session_record", lambda record: None)
    monkeypatch.setattr(gui, "read_latest_trace", lambda: {})
    monkeypatch.setattr(gui, "reveal_text_with_cursor_sync", lambda text, **kw: None)

    def held(*args, **kwargs):
        raise PermissionError("held by another program")

    def undecodable(*args, **kwargs):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr(gui, "read_recent_log_events", held)
    monkeypatch.setattr(gui, "read_recent_decisions", undecodable)
    result = gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    assert result.verdict != FinalVerdict.ERROR
    assert state.lifecycle_state == gui.LIFECYCLE_VERDICT_ISSUED
    assert "SUBMISSION FAILED" not in state.displayed_synthesis
    assert state.magi_flash is None or state.magi_flash.variant != "emergency"
    assert (state.logs, state.recent_decisions) == (["earlier log"], ["earlier decision"])


# ---- 3: motion off draws the current GPU load ---------------------------------------------------------------------------

def _state_after_the_waves_ran(reduced_motion: bool):
    state = make_gui_state("eva")
    state.harmonics_at, state.harmonics_load = 50.0, 0.1
    state.telemetry_snapshot = {"latest": {"gpu": {"usage_percent": 90}}}
    state.reduced_motion, state.directorate_animation = reduced_motion, True
    return state


def test_motion_off_still_moves_at_the_eased_load() -> None:
    """10.36.1: the waves move with motion off too (owner: "always be moving"), so they keep the eased load."""
    waves = ms.find_harmonics(gui._board_sync(_state_after_the_waves_ran(reduced_motion=True)))
    assert waves.data["moving"] is True
    assert waves.data["load"] == pytest.approx(0.1)


def test_before_the_first_tick_the_waves_use_the_current_load() -> None:
    state = _state_after_the_waves_ran(reduced_motion=True)
    state.harmonics_at = 0.0
    assert ms.find_harmonics(gui._board_sync(state)).data["load"] == pytest.approx(0.9)


def test_motion_on_still_draws_the_eased_load() -> None:
    waves = ms.find_harmonics(gui._board_sync(_state_after_the_waves_ran(reduced_motion=False)))
    assert waves.data["load"] == pytest.approx(0.1)
