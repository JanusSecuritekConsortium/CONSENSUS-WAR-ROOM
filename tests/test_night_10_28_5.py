"""10.28.5: the five minor fixes of the 12 Dec review.

1. A decision history of the wrong shape (valid JSON, not a list) is refused, not overwritten.
2. A failed log write after the verdict no longer turns a finished desktop vote into "SUBMISSION FAILED".
3. The desktop exe carries the native GLaDOS manifest.
4. "Twenty-five" is read as 25, not 20, in the Settled / For you to decide lists.
5. Recording an outcome retries when Windows reports the file in use.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import core.history as history
from core.memory import outcomes
from core.models import FinalVerdict
from core.voting.decision_points import _numbers, decision_points
from tests.test_directorate import make_state, result_fixture
from tests.test_night_10_20_2 import _approve
from ui import flet_app as gui

ROOT = Path(__file__).resolve().parents[1]


# ---- 1: a history file of the wrong shape is not overwritten -------------------------------------------------------

def test_a_history_file_that_is_not_a_list_is_refused_and_kept(monkeypatch, tmp_path: Path) -> None:
    errors: list = []
    monkeypatch.setattr(history, "ARBITER_DIR", tmp_path)
    monkeypatch.setattr(history, "log_error", lambda name, error, payload=None: errors.append(name))
    path = tmp_path / "decision_history.json"
    path.write_text('{"items": []}', encoding="utf-8")
    with pytest.raises(RuntimeError, match="unexpected format"):
        history.record_result(result_fixture(), history_path=path)
    assert path.read_text(encoding="utf-8") == '{"items": []}'
    assert errors == ["history_load_error"]


def test_a_history_list_still_takes_the_new_vote(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(history, "ARBITER_DIR", tmp_path)
    monkeypatch.setattr(history, "log_event", lambda *args, **kwargs: None)
    path = tmp_path / "decision_history.json"
    path.write_text("[]", encoding="utf-8")
    history.record_result(result_fixture(), history_path=path)
    assert len(json.loads(path.read_text(encoding="utf-8"))) == 1


# ---- 2: a failed log write keeps the finished verdict on the desktop -----------------------------------------------

def test_a_failed_verdict_log_write_keeps_the_desktop_verdict(monkeypatch) -> None:
    state = make_state()
    state.config.backend = "mock"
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
    monkeypatch.setattr(gui, "read_recent_log_events", lambda: [])
    monkeypatch.setattr(gui, "read_recent_decisions", lambda: [])
    monkeypatch.setattr(gui, "reveal_text_with_cursor_sync", lambda text, **kw: None)

    def log_event(name, payload=None, **kwargs):
        if name in {"verdict", "gui_verdict_update"}:
            raise OSError("disk full")

    monkeypatch.setattr(gui, "log_event", log_event)
    result = gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    assert result.verdict != FinalVerdict.ERROR
    assert not state.displayed_synthesis.startswith("SUBMISSION FAILED")
    assert "SUBMISSION FAILED" not in state.displayed_synthesis


# ---- 3: the exe carries the native GLaDOS manifest -----------------------------------------------------------------

def test_the_spec_packs_the_native_glados_manifest() -> None:
    spec = (ROOT / "CONSENSUS.spec").read_text(encoding="utf-8")
    assert '"native_glados_assets.json"), "voice")' in spec
    assert (ROOT / "voice" / "native_glados_assets.json").is_file()


# ---- 4: compound number words ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("Retain logs for twenty-five days", ("25",)),
    ("Retain logs for Twenty five days", ("25",)),
    ("Retain logs for twenty days", ("20",)),
    ("Retain logs for 25 days", ("25",)),
    ("Retry fifty-nine times", ("59",)),
])
def test_compound_number_words_are_one_number(text, expected) -> None:
    assert _numbers(text) == expected


def test_twenty_five_and_twenty_days_differ() -> None:
    points = decision_points(_approve(["Retain logs for twenty-five days"], ["Retain logs for twenty days"], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")


def test_twenty_five_in_words_and_digits_match() -> None:
    first, second = "Retain logs for twenty-five days", "Retain logs for 25 days"
    points = decision_points(_approve([first], [second], [first]))
    assert len(points["settled"]) == 1 and not points["decide"]


# ---- 5: recording an outcome retries a file in use ------------------------------------------------------------------

def _history(tmp_path: Path) -> Path:
    path = tmp_path / "history.json"
    path.write_text(json.dumps([
        {"session_id": "a1", "proposal": "Tidy the shelf", "verdict": "APPROVE", "synthesis_summary": "Approved.",
         "timestamp": "2027-03-01T10:00:00", "votes": {"BELLATOR": {"model": "m", "response_time": 1.0}}}]),
        encoding="utf-8")
    return path


def test_an_outcome_is_saved_after_the_file_was_briefly_in_use(monkeypatch, tmp_path: Path) -> None:
    real_replace, calls = os.replace, []

    def replace(source, target):
        calls.append(target)
        if len(calls) <= 2:
            raise PermissionError("in use")
        return real_replace(source, target)

    monkeypatch.setattr(outcomes.os, "replace", replace)
    monkeypatch.setattr(outcomes.time, "sleep", lambda seconds: None)
    path = tmp_path / "memory" / "outcomes.json"
    outcomes.record_outcome("a1", followed=True, result="good", path=path, history_path=_history(tmp_path))
    assert len(calls) == 3 and set(outcomes.load_outcomes(path)) == {"a1"}
    assert not list(path.parent.glob("*.tmp"))


def test_an_outcome_still_fails_when_the_file_stays_in_use(monkeypatch, tmp_path: Path) -> None:
    def replace(source, target):
        raise PermissionError("in use")

    monkeypatch.setattr(outcomes.os, "replace", replace)
    monkeypatch.setattr(outcomes.time, "sleep", lambda seconds: None)
    path = tmp_path / "memory" / "outcomes.json"
    with pytest.raises(PermissionError):
        outcomes.record_outcome("a1", followed=True, result="good", path=path, history_path=_history(tmp_path))
    assert not list(path.parent.glob("*.tmp"))
