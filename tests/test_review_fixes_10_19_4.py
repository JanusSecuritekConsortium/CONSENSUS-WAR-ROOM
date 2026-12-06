"""The five minor fixes from the Codex review of 6 Dec 2026 (10.19.4)."""
from __future__ import annotations

import json
from types import SimpleNamespace

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.verdict_save import save_verdict_safely
from core.voting.decision_points import decision_points
from core.voting.parser import parse_unit_float, parse_vote
from tests.argument_fixture import argument_fields
from ui import flet_app as gui


# ---- 1: the desktop links this vote's own decision trace, never the previous vote's ---------------------

def test_the_desktop_links_its_own_trace_not_the_previous_votes(monkeypatch):
    from tests.test_directorate import make_state, result_fixture
    previous = {"proposal_id": "session-A", "session_id": "session-A", "verdict": "DENY", "votes": {}}
    linked = []

    def broken_trace(result):
        raise OSError("system log is locked")

    state = make_state()
    state.config.backend = "mock"
    vote = result_fixture().votes["BELLATOR"]
    orchestrator = type("O", (), {"cast_votes": lambda self, *a, **kw: {"BELLATOR": vote},
                                  "attach_audit": lambda self, r: None})()
    monkeypatch.setattr(gui, "create_proposal", lambda **kwargs: {"proposal_id": "fixture"})
    monkeypatch.setattr(gui, "build_context_packet", lambda query: {})
    monkeypatch.setattr(gui, "VotingOrchestrator", lambda *a: orchestrator)
    monkeypatch.setattr(gui, "record_result", lambda result: None)
    monkeypatch.setattr(gui, "log_decision_trace", broken_trace)
    monkeypatch.setattr(gui, "link_decision_trace_to_proposal", lambda trace, *a, **kw: linked.append(trace) or {})
    monkeypatch.setattr(gui, "upsert_session_record", lambda record: None)
    monkeypatch.setattr(gui, "read_latest_trace", lambda: previous)  # the newest trace is the previous vote's
    monkeypatch.setattr(gui, "read_trace_by_proposal_id",
                        lambda proposal_id: previous if proposal_id == "session-A" else None)
    monkeypatch.setattr(gui, "read_recent_log_events", lambda: [])
    monkeypatch.setattr(gui, "read_recent_decisions", lambda: [])
    monkeypatch.setattr(gui, "reveal_text_with_cursor_sync", lambda text, **kw: None)
    monkeypatch.setattr(gui, "log_event", lambda name, payload=None, **kw: None)
    result = gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    assert "verdict_not_saved:decision_log" in result.review_triggers
    assert linked, "the trace link was not attempted"
    assert linked[-1] is not previous
    assert linked[-1]["session_id"] == result.session_id != "session-A"


# ---- 2: conditions are compared in full, not cut at 220 characters --------------------------------------

def _vote(key, conditions):
    return Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Reasoned", conditions=list(conditions))


def _result(votes):
    return TribunalResult("Should the shop send payment reminders?", FinalVerdict.APPROVE, .9, "Majority approves.",
                          votes, {}, True, [], "s1", "military")


def test_long_conditions_that_differ_only_at_the_end_are_not_settled():
    stem = ("Send payment reminders only to customers who have agreed to receive messages by email, keep a written "
            "record of every reminder sent with its date and the account it went to, review the wording with the "
            "support team every month, and ")
    first, second = stem + "stop at 5%", stem + "stop at 10%"
    assert len(first) > 220 and len(second) > 220
    points = decision_points(_result({RATIONALIS: _vote(RATIONALIS, [first]), AETERNUM: _vote(AETERNUM, [second])}))
    assert not points["settled"]
    assert len(points["decide"]) == 1 and points["decide"][0].startswith("Voters differ")
    assert all(len(part) < 300 for part in points["decide"][0].split("; "))  # still shown cut


def test_the_same_long_condition_is_still_settled_and_shown_cut():
    text = "Keep a written record of every reminder sent, " * 8 + "and stop at 5%"
    points = decision_points(_result({RATIONALIS: _vote(RATIONALIS, [text]), BELLATOR: _vote(BELLATOR, [text])}))
    assert len(points["settled"]) == 1 and points["settled"][0].endswith("... (every approving voter)")


# ---- 3: a failing error log does not escape the safe-save helper ---------------------------------------

def test_a_failing_log_does_not_lose_the_verdict():
    result = SimpleNamespace(session_id="s1", review_triggers=[], reason="Approved.")

    def broken_save(result):
        raise OSError("disk full")

    def broken_log(*args, **kwargs):
        raise OSError("disk full")

    assert save_verdict_safely(result, (("history", broken_save),), log=broken_log) == ["history"]
    assert "Not saved to history" in result.reason
    assert "verdict_not_saved:history" in result.review_triggers


# ---- 4: indented pretty-printed JSON fields are folded -------------------------------------------------

def test_an_indented_answer_with_multi_line_argument_parses():
    fields = argument_fields("The plan has an audit trail and a rollback.")
    lines = ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.7\nCRITICAL_RISK: false\nRATIONALE: Fine.\n"
             "RISKS: none\nCONDITIONS: none\n" + fields).splitlines()
    pretty = []
    for line in lines:
        if line.startswith("ARGUMENT: "):
            body = json.dumps(json.loads(line[len("ARGUMENT: "):]), indent=2)
            pretty.extend(("ARGUMENT: " + body).splitlines())
        else:
            pretty.append(line)
    raw = "\n".join("  " + line for line in pretty)
    vote = parse_vote(raw, DEFAULT_NODES[AETERNUM], 0.1, "mock")
    assert not vote.validation_errors, vote.validation_errors
    assert vote.vote == VoteValue.APPROVE


# ---- 5: a number followed by a full stop is read ------------------------------------------------------

def test_a_number_followed_by_a_full_stop_is_read():
    assert parse_unit_float("0.9.") == 0.9
    assert parse_unit_float("85%.") == 0.85
    assert parse_unit_float("0.9.5") is None
    assert parse_unit_float("0.9") == 0.9
    assert parse_unit_float("abc") is None
