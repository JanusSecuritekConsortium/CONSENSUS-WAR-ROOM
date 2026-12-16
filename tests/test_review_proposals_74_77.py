"""Proposals 74-77 of the 15 Dec 2026 review (owner, 16 Dec: "proceed with proposals 74 to 77")."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from config.runtime import RuntimeConfig
from core.models import FinalVerdict, Vote, VoteValue
from core.voting import decision_points as dp
from integrations.mcp import tribunal_job as job
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components import magi_alert_flash as af

QUESTION = "Should the team label the spare USB cables by length?"


def _points(*conditions):
    keys = (RATIONALIS, AETERNUM, BELLATOR)
    votes = {key: Vote(node_key=key, role=key, vote=VoteValue.APPROVE, confidence=0.9, reasoning="ok",
                       conditions=[text], model="m") for key, text in zip(keys, conditions)}
    result = type("Result", (), {"verdict": FinalVerdict.APPROVE, "votes": votes})()
    return dp.decision_points(result)


def _settled(*conditions) -> bool:
    points = _points(*conditions)
    return bool(points["settled"]) and not points["decide"]


# ---- 74: a currency written before the amount counts ------------------------------------------------------------

@pytest.mark.parametrize("text, unit", [
    ("Cap the budget at $100", "dollar"), ("Cap the budget at €100", "euro"), ("Cap the budget at € 100", "euro"),
    ("Cap the budget at £100", "pound_sterling"), ("Cap the budget at ¥100", "yen"),
    ("Cap the budget at US$100", "dollar"), ("Cap the budget at 100", ""),
])
def test_74_a_currency_sign_before_the_number_is_its_unit(text, unit):
    assert dp._units(text) == (unit,)


def test_74_a_unit_after_the_number_still_wins_and_each_number_reads_its_own_sign():
    assert dp._units("Cap the budget at $100 USD") == ("dollar",)
    assert dp._units("Spend between $5 and €10") == ("dollar", "euro")
    # Follow-up: keep the denominator too, so monthly and annual budgets differ.
    assert dp._units("Spend $100 per month") == ("compound:dollar/month",)


def test_74_dollars_and_euros_before_the_amount_are_never_settled():
    assert not _settled("Cap the budget at $100", "Cap the budget at €100")
    assert _settled("Cap the budget at $100", "Cap the budget at $100")
    assert _settled("Cap the budget at $100", "Cap the budget at 100 dollars")


# ---- 77: "1,500" is never guessed to be 1.5 or 1500 -------------------------------------------------------------

@pytest.mark.parametrize("first, second", [
    ("Set the timeout to 1,500 seconds", "Set the timeout to 1.5 seconds"),
    ("Set the timeout to 1,500 seconds", "Set the timeout to 1500 seconds"),
    ("Set the timeout to 1.500 seconds", "Set the timeout to 1.5 seconds"),
    ("Set the timeout to 1,500 seconds", "Set the timeout to 1.500 seconds"),
    ("Keep the cache under 1,500 MB", "Keep the cache under 1.5 MB"),
])
def test_77_a_number_with_three_digits_after_its_comma_is_compared_as_written(first, second):
    assert not _settled(first, second)


def test_77_the_same_grouped_number_and_ordinary_decimals_still_agree():
    assert _settled("Set the timeout to 1,500 seconds", "Set the timeout to 1,500 seconds")
    assert _settled("Set the timeout to 1,5 seconds", "Set the timeout to 1.5 seconds")
    assert _settled("Set the timeout to 1.25 seconds", "Set the timeout to 1,25 seconds")
    assert dp._numbers("Pay 1,500 or 2,5 or 1.5000") == ("1,500", "2.5", "1.5000")


# ---- 75: the ticket's last write is tried again while the heartbeat still runs -----------------------------------

def _start(jobs: Path) -> str:
    return job.start(QUESTION, jobs_dir=jobs, launch=lambda ticket: None, check_memory=lambda: None,
                     free_local_ai=lambda: [])["ticket"]


def _after_first_beat(tmp_path, ticket, then):
    """A made-up vote that, like a real one, runs past the heartbeat's first beat."""
    import time

    def deliberate(query, ask_owner=None):
        deadline = time.monotonic() + 5
        while not (tmp_path / f"{ticket}.alive").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        return then(query)
    return deliberate


def _failing_final_save(monkeypatch, tmp_path, ticket, failures):
    original = job._save
    seen = []

    def save(path, record):
        if record.get("status") in ("finished", "cancelled", "failed") and len(seen) < failures:
            seen.append(path.with_suffix(".alive").exists())
            raise OSError(28, "No space left on device")
        return original(path, record)

    monkeypatch.setattr(job, "_save", save)
    monkeypatch.setattr(job, "FINAL_SAVE_WAITS", (0.0, 0.0, 0.0, 0.0))
    return seen


def test_75_a_failing_last_write_is_tried_again_and_the_result_kept(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    ticket = _start(tmp_path)
    seen = _failing_final_save(monkeypatch, tmp_path, ticket, failures=3)
    record = job.run(ticket, jobs_dir=tmp_path, deliberate=_after_first_beat(tmp_path, ticket, result))
    assert seen == [True, True, True], "the heartbeat runs while the last write is tried again"
    stored = json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))
    assert stored["status"] == record["status"] == "finished" and stored["result"]["session_id"] == "s1"
    assert not (tmp_path / f"{ticket}.alive").exists()
    assert job.status(ticket, jobs_dir=tmp_path)["status"] == "finished"


def test_75_a_last_write_that_never_works_names_the_vote_in_the_log(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    import core.logging
    ticket = _start(tmp_path)
    _failing_final_save(monkeypatch, tmp_path, ticket, failures=99)
    logged = []
    monkeypatch.setattr(core.logging, "log_error", lambda event, error, payload=None: logged.append((event, payload)))
    with pytest.raises(OSError):
        job.run(ticket, jobs_dir=tmp_path, deliberate=result)
    assert logged and logged[0][0] == "tribunal_job_final_write_failed"
    assert logged[0][1]["session_id"] == "s1" and logged[0][1]["ticket"] == ticket
    assert not (tmp_path / f"{ticket}.alive").exists(), "the heartbeat still stops in the end"


def test_75_a_cancelled_votes_last_write_is_tried_again_too(tmp_path, monkeypatch):
    from core.llm.generation import SubmissionCancelled
    ticket = _start(tmp_path)
    seen = _failing_final_save(monkeypatch, tmp_path, ticket, failures=2)

    def cancelled(query):
        raise SubmissionCancelled("cancelled by the owner")

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=_after_first_beat(tmp_path, ticket, cancelled))
    assert seen == [True, True] and record["status"] == "cancelled"
    assert json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))["status"] == "cancelled"


# ---- 76: the card's seconds start when the board is first on screen ----------------------------------------------

def test_76_a_card_starts_when_first_seen_and_only_once():
    flash = af.flash_for("ESCALATE", False, False, 10.0)
    assert not flash.seen
    shown = af.first_seen(flash, 500.0)
    assert shown.started == 500.0 and shown.seen and shown.word == flash.word
    assert af.first_seen(shown, 900.0) is shown
    assert af.first_seen(None, 1.0) is None


def _board(minimised: bool):
    class Page(SmokePage):
        def update(self, *controls):
            pass

    state = make_gui_state("eva")
    state.deliberation_viewer_open, state.reduced_motion, state.directorate_animation = True, False, True
    state.monolith_statuses = {AETERNUM: "DENY", RATIONALIS: "DENY", BELLATOR: "DENY", ARBITER: "ONLINE"}
    page = Page()
    gui._render_page(page, state)
    page.window = SimpleNamespace(minimized=minimised)
    return page, state


def _one_tick(monkeypatch, page, state, now):
    waits = iter([False, True])
    monkeypatch.setattr(state.ui_stopped, "wait", lambda timeout=None: next(waits))
    monkeypatch.setattr(gui.time, "monotonic", lambda: now)
    gui._tick_board_motion(page, state)


def test_76_a_card_raised_while_minimised_shows_in_full_when_the_window_comes_back(monkeypatch):
    page, state = _board(minimised=True)
    state.magi_flash = af.flash_for("", False, True, 100.0)
    _one_tick(monkeypatch, page, state, 160.0)  # a minute later, still minimised: nothing drawn, card kept
    assert not state.magi_flash.seen and state.magi_flash.started == 100.0
    page.window = SimpleNamespace(minimized=False)
    _one_tick(monkeypatch, page, state, 400.0)  # the owner restores the window
    assert state.magi_flash.seen and state.magi_flash.started == 400.0
    assert gui._flash_showing(state, 400.0 + af.FLASH_SECONDS - 0.1)
    assert not gui._flash_showing(state, 400.0 + af.FLASH_SECONDS + 0.1)


def test_76_on_screen_the_card_runs_as_before(monkeypatch):
    page, state = _board(minimised=False)
    state.magi_flash = af.flash_for("ESCALATE", False, False, 100.0)
    _one_tick(monkeypatch, page, state, 100.07)
    assert state.magi_flash.seen and state.magi_flash.started == 100.07


def test_76_a_new_vote_ends_an_earlier_card_never_seen():
    state = gui.create_gui_state("eva", RuntimeConfig(theme="eva", backend="mock"))
    state.magi_flash = af.flash_for("", False, True, 1.0)
    gui.submit_proposal_live_for_gui(state, QUESTION, skip_animations=True)
    assert state.magi_flash is None or state.magi_flash.started > 1.0
