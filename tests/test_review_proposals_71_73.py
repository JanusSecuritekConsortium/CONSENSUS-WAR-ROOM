"""Proposals 71, 72 and 73 of the Codex review of 2026-12-14 (owner, 15 Dec 2026: "proceed with the changes found
out during night session"). Example data only; no model is called and no window opens."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from config.runtime import RuntimeConfig
from integrations.mcp import tribunal_job as job
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components import magi_alert_flash as af

QUESTION = "Should the team label the spare USB cables by length?"


def _start(jobs: Path) -> str:
    return job.start(QUESTION, jobs_dir=jobs, launch=lambda ticket: None, check_memory=lambda: None,
                     free_local_ai=lambda: [])["ticket"]


def _busy_lock(monkeypatch, busy: list) -> None:
    original = job._ticket_lock

    def lock(path, *args, **kwargs):
        if busy:
            raise job.TicketBusy("The ticket is being updated; try again in a moment.")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(job, "_ticket_lock", lock)


# ---- 71: a stuck lock still marks the ticket, so a later cancel is refused -------------------------------------

def test_71_with_the_lock_stuck_a_later_cancel_is_refused_and_the_verdict_saved(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    ticket = _start(tmp_path)
    busy: list = []
    _busy_lock(monkeypatch, busy)
    refused = []

    def deliberate(query, ask_owner=None, on_event=None):
        busy.append(True)
        try:
            on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        finally:
            busy.clear()
        assert json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))["saving_verdict"] is True
        with pytest.raises(ValueError, match="Too late to cancel"):
            job.cancel(ticket, jobs_dir=tmp_path)
        refused.append(True)
        return result(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert refused and record["status"] == "finished" and record.get("result")


def test_71_a_cancel_written_just_after_the_unlocked_mark_still_stops_the_save(tmp_path, monkeypatch):
    ticket = _start(tmp_path)
    busy: list = []
    _busy_lock(monkeypatch, busy)
    original = job._write

    def write(path, record):
        original(path, record)
        if busy and record.get("saving_verdict"):  # the owner's cancel lands right after the unlocked mark
            stored = json.loads(path.read_text(encoding="utf-8"))
            stored["cancel_requested"] = True
            original(path, stored)

    monkeypatch.setattr(job, "_write", write)
    saved = []

    def deliberate(query, ask_owner=None, on_event=None):
        busy.append(True)
        try:
            on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        finally:
            busy.clear()
        saved.append(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "cancelled" and saved == []


def test_71_a_stuck_lock_and_a_failed_write_still_keep_the_verdict(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    ticket = _start(tmp_path)
    busy: list = []
    _busy_lock(monkeypatch, busy)
    original = job._write

    def write(path, record):
        if busy:
            raise OSError("disk full")
        return original(path, record)

    monkeypatch.setattr(job, "_write", write)

    def deliberate(query, ask_owner=None, on_event=None):
        busy.append(True)
        try:
            on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        finally:
            busy.clear()
        return result(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "finished" and record.get("result")


def test_71_a_cancel_already_on_the_ticket_still_stops_a_stuck_lock_save(tmp_path, monkeypatch):
    ticket = _start(tmp_path)
    busy: list = []
    _busy_lock(monkeypatch, busy)
    saved = []

    def deliberate(query, ask_owner=None, on_event=None):
        job.cancel(ticket, jobs_dir=tmp_path)
        busy.append(True)
        try:
            on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        finally:
            busy.clear()
        saved.append(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "cancelled" and saved == []
    assert not json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8")).get("saving_verdict")


# ---- 72: a vote a failed voter cut short raises the EMERGENCY card ---------------------------------------------

def test_72_an_incomplete_vote_raises_the_emergency_card_tagged_voter_failed():
    flash = af.flash_for("NO_CONSENSUS", False, False, 5.0, incomplete=True)
    assert flash.variant == "emergency" and flash.tag == "VOTER FAILED" and flash.english == "EMERGENCY"
    assert af.flash_for("", False, True, 5.0, incomplete=True).tag == "SUBMISSION FAILED"
    assert af.flash_for("NO_CONSENSUS", False, False, 5.0) is None
    assert af.flash_for("ESCALATE", False, False, 5.0, incomplete=False).variant == "alert"


def test_72_the_window_raises_it_when_a_voter_fails(monkeypatch):
    original = gui.VotingOrchestrator.cast_votes

    def cast(self, *args, **kwargs):
        votes = original(self, *args, **kwargs)
        key = next(iter(votes))
        votes[key] = dataclasses.replace(votes[key], validation_errors=["the example model did not answer"])
        return votes

    monkeypatch.setattr(gui.VotingOrchestrator, "cast_votes", cast)
    state = gui.create_gui_state("eva", RuntimeConfig(theme="eva", backend="mock"))
    outcome = gui.submit_proposal_live_for_gui(state, QUESTION, skip_animations=True)
    assert outcome.terminal_branch == "deliberation_incomplete"
    assert state.magi_flash is not None and state.magi_flash.variant == "emergency"
    assert state.magi_flash.tag == "VOTER FAILED"


def test_72_a_finished_vote_raises_no_card():
    state = gui.create_gui_state("eva", RuntimeConfig(theme="eva", backend="mock"))
    outcome = gui.submit_proposal_live_for_gui(state, QUESTION, skip_animations=True)
    assert outcome.terminal_branch != "deliberation_incomplete"
    assert state.magi_flash is None or state.magi_flash.variant != "emergency"


# ---- 73: nothing on the board's fast tick runs while the window is minimised -----------------------------------

def _ticking_board(minimised: bool):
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
    page = Page()
    gui._render_page(page, state)
    page.window = SimpleNamespace(minimized=minimised)
    return Page, page, state


@pytest.mark.parametrize("minimised", [True, False])
def test_73_the_waves_stop_only_while_the_window_is_minimised(monkeypatch, minimised):
    Page, page, state = _ticking_board(minimised)
    waits = iter([False, False, True])
    monkeypatch.setattr(state.ui_stopped, "wait", lambda timeout=None: next(waits))
    Page.updates.clear()
    gui._tick_board_motion(page, state)
    if minimised:
        assert Page.updates == []
    else:
        assert Page.updates  # on screen the waves move as before (10.32.1)


def test_73_a_page_without_window_details_still_ticks():
    assert gui._window_minimised(SimpleNamespace()) is False
    assert gui._window_minimised(SimpleNamespace(window=SimpleNamespace(minimized=True))) is True
