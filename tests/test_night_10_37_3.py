"""10.37.3 (night run of 19 Dec): the three minor fixes of the 2026-12-18 Codex review."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.runtime import RuntimeConfig
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting.follow_up import unresolved_next_steps
import ui.flet_app as gui


def _state():
    return gui.create_gui_state("military", RuntimeConfig(theme="military", backend="mock"), initialize=False)


def _no_consensus(session_id="abcdef123456"):
    votes = {
        "RATIONALIS": Vote("RATIONALIS", "logic", VoteValue.APPROVE, .8, "Fine",
                           unresolved_disagreements=["The cost is not known"]),
        "AETERNUM": Vote("AETERNUM", "history", VoteValue.DENY, .7, "Not yet"),
    }
    return TribunalResult("Should the team tidy the shared folder?", FinalVerdict.NO_CONSENSUS, .5, "Split.",
                          votes, {}, True, [], session_id, "military")


def _texts(control) -> list[str]:
    values = []
    for attr in ("value", "text"):
        if isinstance(getattr(control, attr, None), str):
            values.append(getattr(control, attr))
    if getattr(control, "content", None) is not None:
        values.extend(_texts(control.content))
    for child in getattr(control, "controls", None) or []:
        values.extend(_texts(child))
    return values


# 1. BEFORE REASSESSMENT is filled right after a vote, before the status refresh caches its trace.

def _explorer_result(monkeypatch, state):
    seen = {}

    def fake_explorer(theme, records, *, result, **kwargs):
        seen["result"] = result
        return None

    monkeypatch.setattr(gui, "build_explorer", fake_explorer)
    gui.build_decision_explorer_view(state)
    return seen["result"]


def test_next_steps_come_from_the_result_when_the_cached_trace_is_older(monkeypatch):
    state = _state()
    state.current_result = _no_consensus()
    state.runtime_snapshot_cache = {"latest_decision_trace": {"session_id": "000000000000", "next_steps": ["old"]}}
    result = _explorer_result(monkeypatch, state)
    assert result["next_steps"] == unresolved_next_steps(state.current_result)
    assert any("The cost is not known" in step for step in result["next_steps"])


def test_next_steps_come_from_the_result_with_an_empty_cache(monkeypatch):
    state = _state()
    state.current_result = _no_consensus()
    state.runtime_snapshot_cache = {}
    assert _explorer_result(monkeypatch, state)["next_steps"] == unresolved_next_steps(state.current_result)


def test_matching_cached_trace_keeps_its_steps(monkeypatch):
    state = _state()
    state.current_result = _no_consensus()
    state.runtime_snapshot_cache = {"latest_decision_trace": {"session_id": "abcdef123456", "next_steps": ["saved"]}}
    assert _explorer_result(monkeypatch, state)["next_steps"] == ["saved"]


# 2. An exact session id of an older vote is found in the whole log.

def test_exact_id_of_an_older_vote_is_looked_up(monkeypatch):
    others = [{"proposal_id": f"{i:012x}", "final_verdict": "APPROVE"} for i in range(25)]
    wanted = {"proposal_id": "fedcba987654", "final_verdict": "DENY"}
    asked = []
    monkeypatch.setattr(gui, "list_recent_traces", lambda limit=25: others)
    monkeypatch.setattr(gui, "read_trace_by_proposal_id", lambda pid: asked.append(pid) or wanted)
    state = _state()
    state.trace_filter = " FEDCBA987654 "
    texts = _texts(gui.build_decision_trace_viewer(state))
    assert asked == ["fedcba987654"]
    assert "PROPOSAL fedcba987654" in texts
    assert "NO DECISION TRACES FOUND" not in texts


def test_partial_id_does_not_scan_the_log(monkeypatch):
    monkeypatch.setattr(gui, "list_recent_traces", lambda limit=25: [])
    asked = []
    monkeypatch.setattr(gui, "read_trace_by_proposal_id", lambda pid: asked.append(pid))
    state = _state()
    state.trace_filter = "fedcba98"
    assert "NO DECISION TRACES FOUND" in _texts(gui.build_decision_trace_viewer(state))
    assert asked == []


# 3. A locked system log or history file does not break the status refresh.

def test_locked_log_keeps_the_previous_lists(monkeypatch):
    def locked():
        raise PermissionError("held by another program")

    monkeypatch.setattr(gui, "runtime_snapshot_from_gui_state", lambda state: {})
    monkeypatch.setattr(gui, "refresh_bellator_intelligence_status", lambda state: {})
    monkeypatch.setattr(gui, "read_recent_log_events", locked)
    monkeypatch.setattr(gui, "read_recent_decisions", lambda: (_ for _ in ()).throw(ValueError("bad bytes")))
    state = _state()
    state.logs = ["earlier log"]
    state.recent_decisions = ["earlier decision"]
    gui.refresh_gui_status(state)
    assert state.logs == ["earlier log"]
    assert state.recent_decisions == ["earlier decision"]
