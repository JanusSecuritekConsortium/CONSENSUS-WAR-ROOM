"""The three minor fixes from the Codex review of 5 Dec 2026 (10.19.3)."""
from core.models import FinalVerdict
from core.voting.parser import split_list
from tests.test_directorate import make_state, result_fixture
from ui import flet_app as gui


# ---- 1: a comma inside a number does not split a condition --------------------------------------------

def test_a_comma_between_digits_stays_in_the_number():
    assert split_list("Budget under 1,000 EUR, test first") == ["Budget under 1,000 EUR", "test first"]
    assert split_list("a, b; c") == ["a, b", "c"]  # only at semicolons since 10.39.0 (proposal 104)
    assert split_list("Costs must not exceed 2,5%") == ["Costs must not exceed 2,5%"]
    assert split_list("Keep 1,000; review in 2027") == ["Keep 1,000", "review in 2027"]
    assert split_list("x,y") == ["x", "y"]


# ---- 2: a save error on the desktop keeps the finished verdict ----------------------------------------

def _desktop_submission(monkeypatch, record):
    state = make_state()
    state.config.backend = "mock"
    vote = result_fixture().votes["BELLATOR"]
    orchestrator = type("O", (), {"cast_votes": lambda self, *a, **kw: {"BELLATOR": vote},
                                  "attach_audit": lambda self, r: None})()
    monkeypatch.setattr(gui, "create_proposal", lambda **kwargs: {"proposal_id": "fixture"})
    monkeypatch.setattr(gui, "build_context_packet", lambda query: {})
    monkeypatch.setattr(gui, "VotingOrchestrator", lambda *a: orchestrator)
    monkeypatch.setattr(gui, "record_result", record)
    monkeypatch.setattr(gui, "log_decision_trace", lambda result: None)
    monkeypatch.setattr(gui, "link_decision_trace_to_proposal", lambda *a, **kw: {})
    monkeypatch.setattr(gui, "upsert_session_record", lambda record: None)
    monkeypatch.setattr(gui, "read_latest_trace", lambda: {})
    monkeypatch.setattr(gui, "read_recent_log_events", lambda: [])
    monkeypatch.setattr(gui, "read_recent_decisions", lambda: [])
    monkeypatch.setattr(gui, "reveal_text_with_cursor_sync", lambda text, **kw: None)
    events = []
    monkeypatch.setattr(gui, "log_event", lambda name, payload=None, **kw: events.append(name))
    result = gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    return state, result, events


def test_a_desktop_save_error_keeps_the_verdict_on_screen(monkeypatch):
    def locked(result):
        raise PermissionError("history file is locked")

    state, result, events = _desktop_submission(monkeypatch, locked)
    assert result.verdict != FinalVerdict.ERROR
    assert "verdict_not_saved:history" in result.review_triggers
    assert "Not saved to history (PermissionError)." in result.reason
    assert "verdict_not_saved" in events
    assert "SUBMISSION FAILED" not in state.displayed_synthesis
    assert "Not saved to history" in state.displayed_synthesis
    assert not any(e.kind == "DECISION_SAVED" for e in state.directorate.events())


def test_a_desktop_save_that_works_still_says_so(monkeypatch):
    state, result, _ = _desktop_submission(monkeypatch, lambda result: None)
    assert not any(t.startswith("verdict_not_saved") for t in result.review_triggers)
    assert any(e.kind == "DECISION_SAVED" for e in state.directorate.events())


# ---- 3: the phone's automatic refresh does not wipe an answer being typed -----------------------------

def test_the_automatic_refresh_checks_for_an_answer_after_the_request():
    from integrations.phone import page
    script = page.PAGE
    assert "loadTickets(true); }, 30000);" in script
    body = script.split("async function loadTickets(auto) {", 1)[1].split("\n}\n", 1)[0]
    after_request = body.split("await api('/proposals')", 1)[1]
    assert after_request.index("writingAnswer()") < after_request.index("list.textContent = ''")
    assert "auto === true" in after_request
    # The Refresh button must not pass its click event as `auto`.
    assert "$('refresh').onclick = () => loadTickets();" in script
