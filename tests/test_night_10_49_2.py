"""10.49.2: the fault found in the night vote of 27 Dec 2026, the five small fixes of that evening's review and the
approved faults 78, 79, 83, 85 and 87. Every example is made up; no model, mail or real memory is used."""
from __future__ import annotations

from datetime import timedelta
import json
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from config.runtime import RuntimeConfig
from core.knowledge import vault_search
from core.llm import online
from core.llm.generation import SubmissionCancelled
from core.memory import outcomes
from core.memory.retrieval import retrieve_relevant_context
from core.voting import orchestrator as orchestrator_module
from core.voting.arguments import validate_argument
from core.voting.parser import parse_vote
from integrations.attention import store
from integrations.mcp import tribunal_job
from integrations.msty import aurelius_memory as memory
from integrations.msty.runtime import MstyRuntime
from tests import test_attention as attention
from tests.argument_fixture import argument_fields
from tests.test_aurelius_msty_guard_10_5_2 import db  # noqa: F401 (a fixture)
from tests.test_night_10_37_3 import _state, _texts
from tests.test_noos_multi_threshold_bindings import points
from ui import flet_app as gui
from ui import owner_questions as window
from ui.decision_inspection import snapshot


# ---- the fault of the 27 Dec vote: two quote marks are not a reason ---------------------------------------------

def _answer(review="", change=""):
    text = ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.8\nCRITICAL_RISK: false\nRATIONALE: Fine\nRISKS: none\n"
            "CONDITIONS: none" + argument_fields("Fine"))
    return text.replace("REVIEW_REASON: \n", f"REVIEW_REASON: {review}\n").replace(
        "VOTE_CHANGE_REASON: \n", f"VOTE_CHANGE_REASON: {change}\n")


@pytest.mark.parametrize("empty", ['""', "''", '" "', "“”"])
def test_only_quote_marks_are_no_reason(empty):
    vote = parse_vote(_answer(empty, empty), DEFAULT_NODES[AETERNUM], 1.0, "made-up")
    assert (vote.review_reason, vote.vote_change_reason) == ("", "")


def test_a_real_reason_with_quote_marks_stays_as_written():
    vote = parse_vote(_answer('The term "pilot" is unclear', '"Audit" was added'), DEFAULT_NODES[AETERNUM], 1.0, "made-up")
    assert (vote.review_reason, vote.vote_change_reason) == ('The term "pilot" is unclear', '"Audit" was added')


@pytest.mark.parametrize("reason, refused", [('""', True), ("The audit plan was added", False)])
def test_a_changed_vote_with_an_empty_reason_is_sent_back(reason, refused):
    vote = parse_vote(_answer(change=reason), DEFAULT_NODES[AETERNUM], 1.0, "made-up")
    context = {"deliberation": {"phase": "revision", "previous_rounds": [
        {"round": 1, "assessments": {AETERNUM: {"vote": "DENY"}}}]}}
    assert ("decision change needs vote_change_reason" in validate_argument(vote, context)) == refused


# ---- review 1: passwords in the style of a settings file --------------------------------------------------------

SETTINGS_LINES = ("SMTP_PASSWORD=x", "OPENAI_API_KEY=x", "client_secret=x", "MY_BOT_TOKEN: x")


@pytest.mark.parametrize("text", [*SETTINGS_LINES, *(f"```\n{line}\n```" for line in SETTINGS_LINES),
                                  "| DB_PASSWORD | x |", "**Password**: x", "_Password_: x"])
def test_the_vault_search_leaves_a_settings_password_out(text):
    assert vault_search._private(text)


@pytest.mark.parametrize("text", ["the password_field: text", "token_limit: 5", "snake_case: a style of names"])
def test_harmless_names_stay_visible(text):
    assert not vault_search._private(text)


@pytest.mark.parametrize("line", SETTINGS_LINES)
def test_the_shared_memory_refuses_them_too(db, line):  # noqa: F811
    with pytest.raises(ValueError):
        memory.remember("mail setup", line, "telegram", db_path=db)


# ---- review 2: the track record alone ---------------------------------------------------------------------------

RECORD = {BELLATOR: {"right": 1, "wrong": 0}}


def test_a_track_record_without_earlier_votes_stays_here():
    context = {"memory_context": {"items": [], "track_record": RECORD, "second_brain": {"brief": "PRIVATE"}}}
    assert online.strip_personal_context(context)
    assert "track_record" not in context["memory_context"] and "PRIVATE" not in json.dumps(context)
    plain = {"memory_context": {"items": [], "track_record": {}}}
    assert not online.strip_personal_context(plain) and plain == {"memory_context": {"items": [], "track_record": {}}}


@pytest.mark.parametrize("record, local_only", [(RECORD, True), ({}, None)])
def test_a_vote_given_only_the_record_stays_local(monkeypatch, record, local_only):
    seen = []

    class Runtime:
        config = SimpleNamespace(backend="msty")

        def send_to_agent(self, agent_id, prompt, context=None):
            seen.append(context.get("local_only"))
            raise TimeoutError("made up")

    monkeypatch.setattr(online, "routes_for", lambda agent: [])
    monkeypatch.setattr(online, "share_personal_context", lambda: False)
    for name in ("log_event", "log_error"):
        monkeypatch.setattr(orchestrator_module, name, lambda *a, **kw: None)
    orchestrator_module.VotingOrchestrator(DEFAULT_NODES, Runtime()).cast_votes(
        "Paint the shed?", "s1", "military", memory_context={"items": [], "track_record": record})
    assert seen and set(seen) == {local_only}


# ---- review 3: swapped actions ----------------------------------------------------------------------------------

@pytest.mark.parametrize("first, second", [
    ("Allow backup retrieval but block backup deletion", "Block backup retrieval but allow backup deletion"),
    ("Turn on logging and turn off alerts", "Turn off logging and turn on alerts"),
])
def test_swapped_actions_are_for_the_owner_to_decide(first, second):
    for order in ((first, first, second), (second, first, first)):
        assert not points(*order)["settled"]


@pytest.mark.parametrize("first, second", [
    ("Allow backup retrieval but block backup deletion", "Block backup deletion but allow backup retrieval"),
    ("Keep the logs for 30 days, then delete them", "Keep logs 30 days and delete the logs afterwards"),
])
def test_the_same_actions_in_another_order_are_not_opposed(first, second):
    from core.voting.decision_points import _opposite_actions
    assert not _opposite_actions(first, second) and not _opposite_actions(second, first)


# ---- review 4: the question window cannot open ------------------------------------------------------------------

def _broken(*_):
    raise RuntimeError("no window")


@pytest.fixture
def logged(monkeypatch):
    events = []
    monkeypatch.setattr(window, "log_error", lambda name, *a: events.append(name))
    return events


def test_a_question_window_that_cannot_open_ends_the_vote_with_its_result(logged):
    assert window.GuiOwnerAsker(_broken)([]) is None
    assert logged == ["gui_question_dialog_open_failed"]
    assert window.GuiOwnerAsker(_broken, dismiss=_broken)([]) is None


def test_a_failing_alert_still_waits_for_the_answer(logged):
    assert window.GuiOwnerAsker(lambda questions, reply: reply("Yes."), alert=_broken)([]) == "Yes."
    assert logged == ["gui_question_alert_failed"]


def test_a_cancel_still_stops_the_vote(logged, monkeypatch):
    def cancel(*_):
        raise SubmissionCancelled("cancelled")

    monkeypatch.setattr(window, "CHECK_SECONDS", 0.01)
    for asker in (window.GuiOwnerAsker(lambda *_: None, check=cancel), window.GuiOwnerAsker(cancel)):
        with pytest.raises(SubmissionCancelled):
            asker([])
    assert not logged


# ---- review 5: request and promise in one first scan ------------------------------------------------------------

class FirstScanTests(attention.AttentionTests):
    def both(self, *, sent=True, **answer):
        now = attention.NOW
        self.mail = [attention.message("m2", "inbox", now - timedelta(hours=1), "I'll send it tomorrow.",
                                       refs="<m1@example.com>" if sent else "")]
        if sent:
            self.mail.insert(0, attention.message("m1", "sent", now - timedelta(hours=6), "Could you send me the report?"))
        self.answers = [attention.result(waiting_on="contact", summary="Laura will send it tomorrow.", **answer)]
        self.scan()
        return self.items()

    def again(self):
        """One more message in the same thread, so it is read again."""
        self.mail.append(attention.message("m3", "inbox", attention.NOW - timedelta(minutes=5), "Still on it.",
                                           refs="<m1@example.com>"))
        self.answers = [attention.result(waiting_on="contact", summary="Laura is still on it.")]
        self.scan()
        return self.items()

    def test_one_wait_dated_from_the_request(self):
        [wait] = self.both()
        self.assertEqual((wait["state"], wait["kind"]), (store.WAITING_ON_OTHER, "waiting"))
        self.assertEqual(wait["first_seen_at"], self.mail[0]["date"])
        [same] = self.again()
        self.assertEqual((same["id"], same["first_seen_at"]), (wait["id"], wait["first_seen_at"]))

    def test_a_closed_one_stays_closed(self):
        [wait] = self.both()
        with store.connect() as connection:
            store.close_from_source(connection, wait["id"], "handled", attention.NOW)
        self.assertEqual(self.again(), [])

    def test_an_unsure_reading_or_a_thread_the_owner_never_wrote_in_makes_none(self):
        self.assertEqual(self.both(confidence=0.2), [])

    def test_nobody_asked(self):
        self.assertEqual(self.both(sent=False), [])


for _name in [name for name in dir(attention.AttentionTests) if name.startswith("test_")]:
    setattr(FirstScanTests, _name, None)  # only this file's own tests run here


# ---- 78: the owner's question keeps its lines -------------------------------------------------------------------

LINES = "Which plan?\n\n1. Paint the shed\n2.  Sell it"


@pytest.mark.parametrize("guest, expected", [(False, LINES), (True, "Which plan? 1. Paint the shed 2. Sell it")])
def test_only_a_guests_question_is_put_on_one_line(tmp_path, guest, expected):
    ticket = tribunal_job.start("  " + LINES.replace("\n", "\r\n") + "\n", jobs_dir=tmp_path, launch=lambda ticket: None,
                                check_memory=lambda: None, free_local_ai=lambda: [], guest=guest)["ticket"]
    assert tribunal_job.status(ticket, jobs_dir=tmp_path)["query"] == expected


def test_a_question_of_spaces_is_still_refused(tmp_path):
    with pytest.raises(ValueError, match="required"):
        tribunal_job.start(" \r\n\t ", jobs_dir=tmp_path)


def test_the_owners_answer_keeps_its_lines(tmp_path):
    ticket = tribunal_job.start("Paint?", jobs_dir=tmp_path, launch=lambda ticket: None, check_memory=lambda: None,
                                free_local_ai=lambda: [])["ticket"]
    path = tribunal_job._path(ticket, tmp_path)
    path.with_suffix(".alive").touch()
    tribunal_job._write(path, {**tribunal_job._read(path), "status": "awaiting_answers"})
    with pytest.raises(ValueError, match="required"):
        tribunal_job.answer(ticket, " \n ", jobs_dir=tmp_path)
    tribunal_job.answer(ticket, "Yes:\r\n- blue\r\n- by May ", jobs_dir=tmp_path)
    assert tribunal_job._read(path)["answer"] == "Yes:\n- blue\n- by May"


# ---- 79: an online call that may not fit the budget -------------------------------------------------------------

def test_an_api_voter_checks_the_budget_before_the_call(monkeypatch):
    calls = []
    monkeypatch.setattr(online, "complete", lambda *a, **kw: calls.append(a) or online.OnlineResult("answer", 30, 20))
    monkeypatch.setattr("integrations.msty.runtime.log_event", lambda *a, **kw: None)
    runtime = MstyRuntime(RuntimeConfig(base_model="base"))
    route = online.parse_route(RATIONALIS, "openai:made-up")
    session = runtime.session_registry.get_or_create(RATIONALIS)
    context = {"session_id": "budget", "system_prompt": "Made up", "max_output_tokens": 100}
    monkeypatch.setenv("CONSENSUS_ONLINE_TOKEN_BUDGET", str(online.MIN_OUTPUT_TOKENS))
    with pytest.raises(online.OnlineModelError, match="Estimated online call"):
        runtime._generate_online_response(route, session, "Prompt", context, "base")
    assert not calls and not runtime._online_tokens.get("budget")  # nothing was sent, so nothing was spent
    monkeypatch.setenv("CONSENSUS_ONLINE_TOKEN_BUDGET", str(online.MIN_OUTPUT_TOKENS + 1000))
    assert runtime._generate_online_response(route, session, "Prompt", context, "base")[0] == "answer"
    assert runtime._online_tokens["budget"] == 50  # the real usage, not the estimate


# ---- 83: a vote that only session memory holds ------------------------------------------------------------------

@pytest.fixture
def stores(tmp_path):
    vote = {"vote": "APPROVE", "model": "made-up.gguf", "response_time": 9.0}
    (tmp_path / "history.json").write_text(json.dumps([
        {"session_id": "h1", "query": "Paint the shed?", "verdict": "APPROVE", "timestamp": "2026-12-01T10:00:00",
         "votes": {BELLATOR: vote}}]), encoding="utf-8")
    (tmp_path / "session.json").write_text(json.dumps({"version": 1, "sessions": [
        {"session_id": name, "proposal": "Paint the shed?", "verdict": "APPROVE", "timestamp": "2026-12-02T10:00:00",
         "monolith_votes": {BELLATOR: {**vote, "model": model}}}
        for name, model in (("h1", "made-up.gguf"), ("s1", "made-up.gguf"), ("test", "mock"))]}), encoding="utf-8")
    return {"path": tmp_path / "outcomes.json", "history_path": tmp_path / "history.json",
            "session_path": tmp_path / "session.json"}


def test_its_outcome_is_recorded_and_counted_once(stores):
    assert [item["session_id"] for item in outcomes.overview(**stores)["awaiting_outcome"]] == ["h1", "s1"]
    for name in ("h1", "s1"):
        outcomes.record_outcome(name, followed=True, result="good", **stores)
    view = outcomes.overview(**stores)
    assert view["track_record"] == {BELLATOR: {"right": 2, "wrong": 0}} and not view["awaiting_outcome"]
    assert [item["question"] for item in view["recent"]] == ["Paint the shed?"] * 2
    context = retrieve_relevant_context("Paint the shed?", session_path=stores["session_path"],
                                        history_path=stores["history_path"], outcomes_path=stores["path"])
    assert context["track_record"] == view["track_record"]


def test_a_simulated_or_unknown_vote_is_still_refused(stores):
    for name in ("test", "nobody"):
        with pytest.raises(ValueError, match="No real decision"):
            outcomes.record_outcome(name, followed=True, result="good", **stores)


def test_another_history_never_reads_the_real_session_memory(stores):
    del stores["session_path"]
    with pytest.raises(ValueError, match="No real decision"):
        outcomes.record_outcome("s1", followed=True, result="good", **stores)


# ---- 85: a voter that was not asked, in the live Decision Explorer ----------------------------------------------

def test_the_explorer_does_not_count_an_earlier_answer_of_a_skipped_voter(monkeypatch):
    state = _state()
    seen = {}
    monkeypatch.setattr(gui, "build_explorer", lambda theme, records, **kw: seen.update(records=records))

    def card(agent, number):
        return {"agent_id": agent, "round": number, "phase": "critique", "vote": "APPROVE", "valid": True,
                "parts": [], "record_id": f"{number}-{agent}"}

    state.deliberation_records = [card(RATIONALIS, 1), card(AETERNUM, 1), card(BELLATOR, 1),
                                  {**card(RATIONALIS, 2), "valid": False}]
    skipped = {"round": 2, "phase": "critique", "vote": "ABSTAIN", "valid": False}
    state.deliberation_skips = [(4, {"agent_id": AETERNUM, **skipped}), (4, {"agent_id": BELLATOR, **skipped})]
    gui.build_decision_explorer_view(state)
    records = seen["records"]
    assert [(r["agent_id"], r["round"]) for r in records[3:]] == [(RATIONALIS, "2"), (AETERNUM, "2"), (BELLATOR, "2")]
    assert snapshot(records)["answered"] == 0 and snapshot(records, 2)["answered"] == 3
    assert len(state.deliberation_records) == 4  # LIVE DELIBERATION gets no new card


# ---- 87: a saved vote without a decision trace ------------------------------------------------------------------

@pytest.fixture
def history(tmp_path, monkeypatch):
    path = tmp_path / "history.json"
    path.write_text(json.dumps([
        {"session_id": f"{n:012x}", "query": f"Paint door {n}?", "verdict": "APPROVE", "reason": f"Reason {n}",
         "timestamp": f"2026-12-0{n}T10:00:00", "deliberation_transcript": [
             {"agent_id": BELLATOR, "round": 1, "vote": "APPROVE", "reasoning": "Fine"}]} for n in (1, 2, 3)]),
        encoding="utf-8")
    monkeypatch.setattr(gui, "HISTORY_PATH", path)
    monkeypatch.setattr(gui, "_HISTORY_HEADS", (None, []))
    return path


def test_it_is_listed_in_order_and_can_be_inspected(history, monkeypatch):
    trace = {"proposal_id": f"{2:012x}", "session_id": f"{2:012x}", "final_verdict": "APPROVE",
             "timestamp": "2026-12-02T10:00:01"}
    monkeypatch.setattr(gui, "list_recent_traces", lambda limit=25: [trace])
    texts = [text for text in _texts(gui.build_decision_trace_viewer(_state())) if text.startswith("PROPOSAL ")]
    assert texts == [f"PROPOSAL {n:012x}" for n in (3, 2, 1)]
    seen = gui.archived_inspection(gui._untraced_history([trace])[-1])
    assert (seen["proposal"], seen["result"]["verdict"], seen["result"]["reason"]) == ("Paint door 3?", "APPROVE", "Reason 3")
    assert [record["vote"] for record in seen["records"]] == ["APPROVE"]


def test_with_a_full_page_older_votes_are_left_to_the_exact_search(history, monkeypatch):
    page = [{"proposal_id": f"a{n:011x}", "session_id": f"a{n:011x}", "timestamp": "2026-12-02T12:00:00"} for n in range(25)]
    assert [head["session_id"] for head in gui._untraced_history(page)] == [f"{3:012x}"]
    monkeypatch.setattr(gui, "list_recent_traces", lambda limit=25: page)
    monkeypatch.setattr(gui, "read_trace_by_proposal_id", lambda name: None)
    state = _state()
    state.trace_filter = f"{1:012x}"
    assert f"PROPOSAL {1:012x}" in _texts(gui.build_decision_trace_viewer(state))


def test_a_new_vote_is_seen_and_a_damaged_history_shows_nothing(history):
    assert len(gui._untraced_history([])) == 3
    history.write_text("[]", encoding="utf-8")
    assert gui._untraced_history([]) == []
    history.write_text("[cut off", encoding="utf-8")
    assert gui._untraced_history([]) == []
