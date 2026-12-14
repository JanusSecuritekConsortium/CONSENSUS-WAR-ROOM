"""10.32.2: the four minor fixes of the Codex review of 2026-12-14. Example data only; no model is called."""
from __future__ import annotations

from types import SimpleNamespace

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.voting.decision_points import _amounts
from integrations.mcp import tribunal_job as job
from ui.themes.catalog import THEMES

QUESTION = "Should the team label the spare USB cables by length?"


# ---- 1: amounts are compared exactly ----------------------------------------------------------------------------

def test_amounts_that_differ_after_six_digits_stay_different():
    assert _amounts("cap 1 GB") != _amounts("cap 1.000001 GB")
    assert _amounts("keep 1000001 seconds") != _amounts("keep 1000002 seconds")
    assert _amounts("360 days") != _amounts("1 year")


def test_exact_equivalents_still_agree():
    for first, second in (("1 month", "30 days"), ("1 day", "24 hours"), ("1 GB", "1024 MB"),
                          ("1 year", "365 days"), ("0.1 hours", "6 minutes")):
        assert _amounts(first) == _amounts(second), (first, second)


# ---- 2: a failed "saving the verdict" mark does not cost the verdict --------------------------------------------

def _start(jobs):
    return job.start(QUESTION, jobs_dir=jobs, launch=lambda ticket: None, check_memory=lambda: None,
                     free_local_ai=lambda: [])["ticket"]


def test_a_failed_marker_write_still_saves_the_verdict(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    ticket = _start(tmp_path)
    original = job._write
    failed = []

    def write(path, record):
        if record.get("saving_verdict") and not failed:
            failed.append(True)
            raise OSError("rename refused")
        return original(path, record)

    monkeypatch.setattr(job, "_write", write)

    def deliberate(query, ask_owner=None, on_event=None):
        on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        return result(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert failed and record["status"] == "finished" and record.get("result")


def test_a_cancel_already_asked_still_stops_the_save_when_the_lock_fails(tmp_path, monkeypatch):
    ticket = _start(tmp_path)
    original = job._ticket_lock
    broken = []

    def lock(path, *args, **kwargs):
        if broken:
            raise OSError("lock file refused")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(job, "_ticket_lock", lock)
    saved = []

    def deliberate(query, ask_owner=None, on_event=None):
        job.cancel(ticket, jobs_dir=tmp_path)
        broken.append(True)
        try:
            on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        finally:
            broken.clear()
        saved.append(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "cancelled" and saved == []


# ---- 3: SYNCHRONIZATION reads only voters asked this round ------------------------------------------------------

def test_voters_not_asked_this_round_are_left_out_of_synchronization():
    from tests.helpers.gui_harness import make_gui_state
    from ui import flet_app as gui
    from ui.components import magi_sync
    state = make_gui_state("eva")
    for agent in (RATIONALIS, AETERNUM, BELLATOR):
        state.monolith_vote_details[agent] = {"vote": "APPROVE", "confidence": 0.9}
    state.monolith_statuses[RATIONALIS] = "APPROVE"
    state.monolith_statuses[AETERNUM] = "APPROVE"
    state.monolith_statuses[BELLATOR] = "NOT_ASKED"
    details = gui._sync_details(state)
    assert set(details) == {RATIONALIS, AETERNUM}
    assert BELLATOR in state.monolith_vote_details  # the board keeps it
    assert set(magi_sync.reading(details, []).offsets) == {RATIONALIS, AETERNUM}


# ---- 4: the checks bar counts only checks that have reported ----------------------------------------------------

def test_the_checks_bar_does_not_count_waiting_checks():
    from ui.directorate import _boot_progress
    checks = [SimpleNamespace(status=status) for status in ("OK", "FAILED", "RUNNING", "PENDING", "PENDING", "PENDING")]
    bar = _boot_progress(THEMES["eva"], checks, True)
    assert bar.data["done"] == 2 and bar.data["total"] == 6
    waiting = _boot_progress(THEMES["eva"], [SimpleNamespace(status="PENDING")] * 3, True)
    assert waiting.data["done"] == 0
