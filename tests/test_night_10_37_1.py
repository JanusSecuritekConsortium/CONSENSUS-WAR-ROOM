"""10.37.1 (night run of 18 Dec): the five minor fixes of the 2026-12-17 Codex review.

1. ARBITER's voice failing after a saved verdict keeps the verdict (no SUBMISSION FAILED).
2. Inspecting a saved decision takes the proposal and reason from the history entry with the same session id.
3. Saved mock votes keep the SIMULATION banner.
4. A locked or damaged history makes `record_outcome` say the history is unreadable, not "no real decision".
5. The window reads only the end of the system log.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from core.memory import outcomes
from core.models import FinalVerdict
from tests.test_directorate import make_state, result_fixture
from ui import flet_app as gui
from ui.decision_inspection import records_from


# ---- 1: ARBITER's voice cannot undo a saved verdict ---------------------------------------------------------------------

def _patch_submission(monkeypatch) -> None:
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
    monkeypatch.setattr(gui.magi_tones, "hold_for_voice", lambda: None)


def test_a_failing_verdict_voice_keeps_the_saved_verdict(monkeypatch) -> None:
    state = make_state()
    state.config.backend = "msty"
    _patch_submission(monkeypatch)

    def locked(*args, **kwargs):
        raise OSError("log file held by another program")

    logged = []
    monkeypatch.setattr(gui, "dispatch_arbiter_verdict_voice", locked)
    monkeypatch.setattr(gui, "log_event", lambda event, payload=None, **kw: logged.append(event))
    result = gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    assert result.verdict != FinalVerdict.ERROR
    assert state.lifecycle_state == gui.LIFECYCLE_VERDICT_ISSUED
    assert "SUBMISSION FAILED" not in state.displayed_synthesis
    assert "arbiter_voice_dispatch_failed" in logged


def test_the_failure_note_itself_may_fail_without_harm(monkeypatch) -> None:
    state = make_state()
    state.config.backend = "msty"
    _patch_submission(monkeypatch)

    def locked(*args, **kwargs):
        raise OSError("held")

    real_log = gui.log_event

    def log_event(event, *args, **kwargs):
        if event == "arbiter_voice_dispatch_failed":
            raise OSError("held")
        return real_log(event, *args, **kwargs)

    monkeypatch.setattr(gui, "dispatch_arbiter_verdict_voice", locked)
    monkeypatch.setattr(gui, "log_event", log_event)
    gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    assert state.lifecycle_state == gui.LIFECYCLE_VERDICT_ISSUED


# ---- 2 and 3: inspecting a saved decision -------------------------------------------------------------------------------

def _trace(**extra):
    entry = {"agent_id": "RATIONALIS", "round": 1, "vote": "APPROVE", "reasoning": "Low cost.", "confidence": 0.9}
    return {"session_id": "abc123", "final_verdict": "APPROVE", "deliberation_transcript": [entry], **extra}


def test_a_trace_takes_proposal_and_reason_from_the_history(tmp_path) -> None:
    history = tmp_path / "history.json"
    history.write_text(json.dumps([
        {"session_id": "other", "query": "Something else", "reason": "Other"},
        {"session_id": "abc123", "query": "Label the cable drawer", "reason": "All three approve."},
    ]), encoding="utf-8")
    saved = gui.archived_inspection(_trace(), history)
    assert saved["proposal"] == "Label the cable drawer"
    assert saved["result"]["reason"] == "All three approve."
    assert saved["result"]["verdict"] == "APPROVE"


def test_a_trace_with_no_history_entry_keeps_today_s_text(tmp_path) -> None:
    history = tmp_path / "history.json"
    history.write_text("[]", encoding="utf-8")
    saved = gui.archived_inspection(_trace(), history)
    assert saved["proposal"] == "" and saved["result"]["reason"] == ""
    assert gui.archived_inspection(_trace(), tmp_path / "missing.json")["proposal"] == ""
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    assert gui.archived_inspection(_trace(), tmp_path / "bad.json")["proposal"] == ""


def test_the_trace_s_own_proposal_wins(tmp_path) -> None:
    history = tmp_path / "history.json"
    history.write_text(json.dumps([{"session_id": "abc123", "query": "Old", "reason": "Old"}]), encoding="utf-8")
    saved = gui.archived_inspection(_trace(query="From the trace", reason="Trace reason"), history)
    assert saved["proposal"] == "From the trace" and saved["result"]["reason"] == "Trace reason"


def test_a_mock_turn_marked_by_status_is_a_simulation() -> None:
    records = records_from([{"agent_id": "BELLATOR", "vote": "APPROVE", "status": "simulation"},
                            {"agent_id": "AETERNUM", "vote": "APPROVE"}])
    assert [r["simulation"] for r in records] == [True, False]


def test_a_simulation_trace_marks_every_record(tmp_path) -> None:
    saved = gui.archived_inspection(_trace(simulation=True), tmp_path / "missing.json")
    assert saved["records"] and all(r["simulation"] for r in saved["records"])
    assert not any(r["simulation"] for r in gui.archived_inspection(_trace(), tmp_path / "missing.json")["records"])


# ---- 4: an unreadable history is not "no real decision" ----------------------------------------------------------------

def _decision(session_id):
    return {"session_id": session_id, "query": "Move the backups", "verdict": "APPROVE",
            "timestamp": "2026-10-01T10:00:00",
            "votes": {name: {"vote": "APPROVE", "model": "m", "response_time": 4.0}
                      for name in ("RATIONALIS", "AETERNUM", "BELLATOR")}}


def test_a_locked_history_is_reported_as_unreadable(tmp_path) -> None:
    store, history = tmp_path / "outcomes.json", tmp_path / "history.json"
    history.write_text(json.dumps([_decision("backup")]), encoding="utf-8")
    real_read = Path.read_text

    def read_text(self, *args, **kwargs):
        if self == history:
            raise PermissionError("sharing violation")
        return real_read(self, *args, **kwargs)

    with mock.patch.object(Path, "read_text", read_text):
        with pytest.raises(RuntimeError, match="Decision history is unreadable"):
            outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert not store.exists()


@pytest.mark.parametrize("content", ["[{broken", '{"a": 1}'])
def test_a_damaged_history_is_reported_as_unreadable(tmp_path, content) -> None:
    store, history = tmp_path / "outcomes.json", tmp_path / "history.json"
    history.write_text(content, encoding="utf-8")
    with pytest.raises(RuntimeError, match="Decision history is unreadable"):
        outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert not store.exists()


def test_a_missing_history_still_says_no_real_decision(tmp_path) -> None:
    with pytest.raises(ValueError, match="No real decision"):
        outcomes.record_outcome("backup", followed=True, result="good", path=tmp_path / "o.json",
                                history_path=tmp_path / "missing.json")


def test_a_readable_history_records_the_outcome(tmp_path) -> None:
    store, history = tmp_path / "outcomes.json", tmp_path / "history.json"
    history.write_text(json.dumps([_decision("backup")]), encoding="utf-8")
    outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert json.loads(store.read_text(encoding="utf-8"))["backup"]["result"] == "good"


# ---- 5: only the end of the system log is read ------------------------------------------------------------------------

def _event(i):
    return json.dumps({"timestamp": f"2026-12-18T00:{i % 60:02d}:00", "level": "INFO", "event_type": f"event_{i}"})


def _expected(lines, limit=12):
    events = []
    for line in lines[-limit:]:
        record = json.loads(line)
        events.append(f"[{record['timestamp'][11:19]}] INFO {record['event_type']}")
    return events


def test_a_large_log_gives_the_same_last_events(tmp_path, monkeypatch) -> None:
    log = tmp_path / "system.jsonl"
    lines = [_event(i) for i in range(6000)]
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert log.stat().st_size > gui.LOG_TAIL_BYTES
    monkeypatch.setattr(gui, "SYSTEM_LOG_PATH", log)
    assert gui.read_recent_log_events() == _expected(lines)


def test_only_the_tail_is_read(tmp_path, monkeypatch) -> None:
    log = tmp_path / "system.jsonl"
    log.write_text("\n".join(_event(i) for i in range(6000)) + "\n", encoding="utf-8")
    monkeypatch.setattr(gui, "SYSTEM_LOG_PATH", log)
    monkeypatch.setattr(Path, "read_text", lambda *a, **kw: pytest.fail("whole log read"))
    assert len(gui.read_recent_log_events()) == 12


def test_a_short_and_a_missing_log_as_before(tmp_path, monkeypatch) -> None:
    log = tmp_path / "system.jsonl"
    lines = [_event(i) for i in range(5)]
    log.write_text("\n".join(lines), encoding="utf-8")
    monkeypatch.setattr(gui, "SYSTEM_LOG_PATH", log)
    assert gui.read_recent_log_events() == _expected(lines)
    monkeypatch.setattr(gui, "SYSTEM_LOG_PATH", tmp_path / "missing.jsonl")
    assert gui.read_recent_log_events() == []
