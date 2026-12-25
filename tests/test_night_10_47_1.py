"""10.47.1 (night run of 26 Dec): a drawing error in the window cannot end a vote or lose its verdict."""

from __future__ import annotations

import pytest

from core.models import FinalVerdict
from tests.test_directorate_interaction import button
from tests.test_directorate_submit_controls import feedback, scene
from tests.test_night_10_37_1 import _patch_submission
from ui import flet_app as gui


@pytest.fixture
def window(monkeypatch):
    page, state = scene("Label the spare cable drawer")
    state.reduced_motion = True
    _patch_submission(monkeypatch)
    monkeypatch.setattr(gui, "dispatch_arbiter_verdict_voice", lambda *args, **kwargs: None)
    monkeypatch.setattr(gui, "update_proposal", lambda *args, **kwargs: {})
    saved, errors, redraws = [], [], []

    def broken(*args):
        redraws.append(1)
        raise RuntimeError("panel could not be drawn")

    monkeypatch.setattr(gui, "record_result", saved.append)
    monkeypatch.setattr(gui, "log_error", lambda event, exc, payload=None: errors.append(event))
    monkeypatch.setattr(gui, "_refresh_live_page", broken)
    return page, state, saved, errors, redraws


def run(page) -> None:
    worker, args = page.jobs.pop()
    worker(*args)


def test_a_drawing_error_at_every_step_keeps_the_verdict_and_is_logged_once(window):
    page, state, saved, errors, redraws = window
    button(page, "SUBMIT TO TRIBUNAL").on_click(None)
    run(page)
    assert len(redraws) > 1 and errors == ["gui_live_refresh_failed"]
    assert len(saved) == 1 and state.current_result is saved[0]
    assert state.current_result.verdict != FinalVerdict.ERROR
    assert state.lifecycle_state == gui.LIFECYCLE_VERDICT_ISSUED
    assert "Verdict recorded" in feedback(state) and "SUBMISSION FAILED" not in state.displayed_synthesis
    assert not state.submission_lock.locked()


def test_a_log_that_cannot_be_written_does_not_end_the_vote_either(window, monkeypatch):
    page, state, saved, _, _ = window

    def held(*args, **kwargs):
        raise OSError("log file held by another program")

    monkeypatch.setattr(gui, "log_error", held)
    button(page, "SUBMIT TO TRIBUNAL").on_click(None)
    run(page)
    assert len(saved) == 1 and "Verdict recorded" in feedback(state)


def test_a_cancel_during_a_vote_with_drawing_errors_still_cancels(window, monkeypatch):
    page, state, saved, errors, _ = window

    def cast_votes(self, *args, **kwargs):
        button(page, "CANCEL").on_click(None)
        state.generation_control.check()

    monkeypatch.setattr(gui, "VotingOrchestrator", lambda *a: type("O", (), {"cast_votes": cast_votes})())
    button(page, "SUBMIT TO TRIBUNAL").on_click(None)
    run(page)
    assert state.lifecycle_state == "CANCELLED" and "cancelled" in feedback(state)
    assert not saved and state.current_result is None and errors == ["gui_live_refresh_failed"]
