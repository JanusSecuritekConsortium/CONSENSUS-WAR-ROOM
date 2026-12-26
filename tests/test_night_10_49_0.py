"""10.49.0: the four small fixes of the 26 Dec 2026 review and the faults the owner approved that day
(81, 82, 89, 92, 94, 95, 113, 114, 119, 120, 121). Every example is made up; no model server is used."""
from __future__ import annotations

import json
from types import SimpleNamespace

import flet as ft
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.llm.backends import ProviderRequestError
from core.models import FinalVerdict, Vote, VoteValue
from core.prompting import fit
from core.voting import orchestrator as orchestrator_module
from core.voting.decision_points import decision_points
from core.voting.evidence import audit_evidence, supplied_passages
from core.voting.orchestrator import owner_questions
from core.voting.parser import parse_vote
from integrations.msty import runtime as runtime_module
from integrations.msty.runtime import SOURCE_NOT_SUPPLIED, correction_request
from tests.argument_fixture import argument_fields
from tests.test_cut_off_retry import BACKUP, GOOD, MAIN, local  # noqa: F401 (a fixture)
from ui import owner_questions as window
from ui.owner_questions import build_question_dialog


# ---- review 1: a refused answer whose text says "timed out" or "context window" is still a refused answer -------

@pytest.mark.parametrize("words", ["The request timed out after a minute", "The context window is small"])
def test_a_refused_answer_quoting_those_words_keeps_its_correction_and_its_backup(local, monkeypatch, words):  # noqa: F811
    run, calls = local
    real = runtime_module._check_answer

    def check(response, *args):
        parsed, dropped = real(response, *args)
        if response == "refused":
            parsed.validation_errors = [f'evidence from x needs a short exact quote (its text begins "{words}")']
        return parsed, dropped

    monkeypatch.setattr(runtime_module, "_check_answer", check)
    text, _ = run(["refused", GOOD])
    assert text == GOOD and [model for model, _ in calls] == [MAIN, MAIN]
    calls.clear()
    text, _ = run(["refused", "refused", GOOD])
    assert text == GOOD and [model for model, _ in calls] == [MAIN, MAIN, BACKUP]


@pytest.mark.parametrize("error", [TimeoutError("timed out"), ProviderRequestError("exceeds the context window")])
def test_a_real_time_out_or_full_window_still_stops_at_once(local, error):  # noqa: F811
    run, calls = local
    with pytest.raises(type(error)):
        run([error, GOOD])
    assert len(calls) == 1


# ---- review 2: an error while closing the question window ------------------------------------------------------

@pytest.mark.parametrize("button,expected", [(1, "Yes, go ahead."), (0, None)])
def test_an_error_while_closing_does_not_lose_the_owners_answer(monkeypatch, button, expected):
    logged, replies = [], []
    monkeypatch.setattr(window, "log_error", lambda event, *a: logged.append(event))

    def broken(dialog):
        raise RuntimeError("window gone")

    dialog = build_question_dialog(ft, [{"agent": "BELLATOR", "vote": "ABSTAIN", "asks": ["Budget?"]}],
                                   replies.append, broken)
    dialog.content.controls[2].value = "Yes, go ahead."
    dialog.actions[button].on_click(None)
    dialog.actions[button].on_click(None)
    assert replies == [expected]
    assert logged == ["gui_question_dialog_close_failed"]


# ---- review 3: the stored report holds the "Not saved to ..." warning ------------------------------------------

@pytest.mark.parametrize("broken", [True, False])
def test_the_stored_report_says_when_a_save_failed(monkeypatch, broken):
    from tests.test_directorate import make_state, result_fixture
    from ui import flet_app as gui

    def save(result):
        if broken:
            raise OSError("disk full")

    state = make_state()
    state.config.backend = "mock"
    vote = result_fixture().votes["BELLATOR"]
    voting = type("O", (), {"cast_votes": lambda self, *a, **kw: {"BELLATOR": vote},
                            "attach_audit": lambda self, r: None})()
    monkeypatch.setattr(gui, "create_proposal", lambda **kwargs: {"proposal_id": "fixture"})
    monkeypatch.setattr(gui, "build_context_packet", lambda query: {})
    monkeypatch.setattr(gui, "VotingOrchestrator", lambda *a: voting)
    monkeypatch.setattr(gui, "record_result", save)
    monkeypatch.setattr(gui, "log_decision_trace", lambda result: None)
    monkeypatch.setattr(gui, "link_decision_trace_to_proposal", lambda trace, *a, **kw: {})
    monkeypatch.setattr(gui, "upsert_session_record", lambda record: None)
    monkeypatch.setattr(gui, "read_trace_by_proposal_id", lambda session: None)
    result = gui.submit_proposal_live_for_gui(state, "Paint the greenhouse?", skip_animations=True)
    reports = state.directorate.dispatches()
    assert len(reports) == 1
    assert ("Not saved to history" in result.reason) is broken
    assert ("Not saved to history" in reports[0].report) is broken


# ---- review 4: a long question from a voter --------------------------------------------------------------------

def _undecided(*asks):
    return {"BELLATOR": Vote("BELLATOR", "role", VoteValue.ABSTAIN, 0.2, "", conditions=list(asks))}


def test_long_questions_with_the_same_beginning_stay_two():
    start = "Please say " + "very " * 60
    asks = owner_questions(_undecided(start + "who pays?", start + "who decides?"))[0]["asks"]
    assert [ask[-12:] for ask in asks] == [(start + "who pays?")[-12:], (start + "who decides?")[-12:]]


def test_a_very_long_question_is_marked_as_cut():
    ask, = owner_questions(_undecided("word " * 200))[0]["asks"]
    assert len(ask) <= 600 and ask.endswith("...")


# ---- the Settled / For you to decide lists ---------------------------------------------------------------------

def _points(*conditions):
    votes = {key: SimpleNamespace(vote=VoteValue.APPROVE, validation_errors=[], conditions=[text], suggestions=[])
             for key, text in zip((RATIONALIS, AETERNUM, BELLATOR), conditions)}
    return decision_points(SimpleNamespace(verdict=FinalVerdict.APPROVE, votes=votes))


@pytest.mark.parametrize("first,second", [
    ("Cap the repair budget at $5 million", "Cap the repair budget at $5 billion"),                   # 81
    ("Cap the repair budget at $5 million", "Cap the repair budget at $5"),
    ("Keep the upload speed above 5 MB/s", "Keep the upload speed above 5 Mb/s"),                     # 82
    ("Keep the backup file below 5 MB", "Keep the backup file below 5 Mb"),
    ("Require audit approval before deployment", "Require audit approval after deployment"),          # 89
    ("Exigir la auditoría antes de publicar", "Exigir la auditoría después de publicar"),
    ("Require backup and encryption", "Require backup or encryption"),                                # 95
    ("Require both backup and encryption", "Require either backup or encryption"),
    ("Keep the refund rate below .5%", "Keep the refund rate below 5%"),                              # 113
    ("Deploy if the audit passes", "Deploy unless the audit passes"),                                 # 114
    ("Publicar si pasa la auditoría", "Publicar salvo si pasa la auditoría"),
    ("Deploy if the audit passes", "Deploy except if the audit passes"),
])
def test_different_terms_are_left_to_the_owner(first, second):
    points = _points(first, second, first)
    assert not points["settled"]
    assert "Voters differ:" in points["decide"][0]


@pytest.mark.parametrize("first,second", [
    ("Cap the repair budget at $5 million", "Cap the repair budget at $5 million."),
    ("Cap the repair budget at $5 million", "The repair budget has a cap of $5 million"),
    ("Cap the repair budget at $100", "Cap the repair budget at 100 USD"),
    ("Cap the repair budget at $100 per month", "Cap the repair budget at $100/month"),
    ("Keep the upload speed above 5 MB/s", "Keep the upload speed above 5 mb/s"),
    ("Require audit approval before deployment", "Require audit approval prior to deployment"),
    ("Require backup and encryption", "Require backup, encryption"),
    ("Require backup or encryption", "Require either encryption or backup"),
    ("Keep the refund rate below .5%", "Keep the refund rate below 0.5%"),
    ("Do not deploy if the audit fails", "Deploy unless the audit fails"),
    ("Review the disability access plan", "Review the access plan"),                                  # 92
    ("Record the stopwatch times for the audit", "Record times for the audit"),
])
def test_the_same_terms_stay_settled(first, second):
    points = _points(first, second, first)
    assert len(points["settled"]) == 1 and not points["decide"], points


@pytest.mark.parametrize("word", ["Disable", "Stop"])
def test_disable_and_stop_still_turn_a_condition_around(word):
    assert not _points("Audit logging", f"{word} audit logging", "Audit logging")["settled"]


# ---- 94: a quote from a news headline --------------------------------------------------------------------------

def _news(**extra):
    return {"items": [{"title": "Port closes after storm", "url": "https://example.org/port", "source": "Example",
                       "published_at": "2026-12-26T08:00:00+00:00", "max_age_days": 14,
                       "excerpt": "Ferries stay in harbour until Monday.", **extra}]}


@pytest.mark.parametrize("quote,anchor", [("Port closes after storm", "matched"), ("Ferries stay in harbour", "matched"),
                                          ("Port opens after storm", "mismatch")])
def test_a_news_headline_can_be_quoted(quote, anchor):
    context = _news()
    context["evidence_passages"] = supplied_passages("Travel?", context)
    argument = {"evidence": [{"source": "https://example.org/port", "detail": "x", "quote": quote}]}
    assert audit_evidence(argument, context)[0]["anchor"] == anchor


def test_a_headline_is_not_repeated_and_archive_passages_are_unchanged():
    repeated = supplied_passages("q", _news(excerpt="Port closes after storm. Ferries wait."))
    assert repeated[1]["text"] == "Port closes after storm. Ferries wait."
    archive = supplied_passages("q", {"matches": [{"title": "Old brief", "url": "https://example.org/a", "excerpt": "Text."}]})
    assert archive[1]["text"] == "Text."


# ---- 119, 120, 121: answers that were refused for a slip -------------------------------------------------------

def _context(phase="assessment"):
    context = {"require_traceable_argument": True, "deliberation": {"phase": phase, "previous_rounds": []}}
    context["evidence_passages"] = supplied_passages("Paint the greenhouse?", context)
    return context


def _answer(replies="[]"):
    argument = {"claim": "It is cheap.", "assumptions": [], "strongest_objection": "Weather.",
                "change_condition": "Rain.", "evidence": [{"source": "proposal", "detail": "The proposal says so."}]}
    return ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.6\nCRITICAL_RISK: false\nRATIONALE: Fine.\nRISKS: none\n"
            f"CONDITIONS: none\nARGUMENT: {json.dumps(argument)}\nPEER_RESPONSES: {replies}\nREVIEW_REQUIRED: false\n"
            "REVIEW_REASON: none\nVOTE_CHANGE_REASON: none\nUNRESOLVED_DISAGREEMENTS: []")


REPLY = json.dumps([{"peer": "RATIONALIS", "round": 1, "claim": "Yes", "stance": "support", "reason": "Agreed."}])


def test_replies_in_the_first_round_are_left_out_and_the_vote_is_kept():
    vote = parse_vote(_answer(REPLY), DEFAULT_NODES[BELLATOR], 0.1, "test", _context())
    assert not vote.validation_errors and vote.vote == VoteValue.APPROVE
    assert vote.peer_responses == [] and vote.first_round_replies_ignored == 1
    plain = parse_vote(_answer(), DEFAULT_NODES[BELLATOR], 0.1, "test", _context())
    assert not plain.validation_errors and plain.first_round_replies_ignored == 0


def test_other_faults_and_later_rounds_are_still_refused():
    other = parse_vote(_answer(REPLY).replace("CONFIDENCE: 0.9\n", ""), DEFAULT_NODES[BELLATOR], 0.1, "test", _context())
    assert other.validation_errors == ["missing confidence"]
    later = parse_vote(_answer(REPLY), DEFAULT_NODES[BELLATOR], 0.1, "test", _context("rebuttal"))
    assert later.validation_errors


def test_ignored_replies_are_written_in_the_log(monkeypatch):
    events = []
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, data, **kw: events.append((name, data)))
    runtime = SimpleNamespace(send_to_agent=lambda agent, prompt, context=None: _answer(REPLY), last_execution={})
    nodes = {key: DEFAULT_NODES[key] for key in (RATIONALIS, AETERNUM, BELLATOR)}
    votes = orchestrator_module.VotingOrchestrator(nodes, runtime).cast_votes("Paint the greenhouse?", "s1", "janus")
    assert votes
    first = [data for name, data in events if name == "first_round_replies_ignored"]
    assert {data["agent_id"] for data in first} == {RATIONALIS, AETERNUM, BELLATOR}
    assert all(data["replies"] == 1 for data in first)


def test_a_stray_semicolon_no_longer_loses_a_json_answer():
    answer = ('{"VOTE": "APPROVE", "CONFIDENCE": 0.8, "EVIDENCE_QUALITY": 0.5, "CRITICAL_RISK": false, '
              '"RATIONALE": "Cheap; easy to undo.";, "RISKS": ["Rain; wind;";], "CONDITIONS": ["Dry weather" ; ]}')
    vote = parse_vote(answer, DEFAULT_NODES[BELLATOR], 0.1, "test")
    assert not vote.validation_errors and vote.vote == VoteValue.APPROVE
    assert vote.reasoning == "Cheap; easy to undo." and vote.conditions == ["Dry weather"]
    assert vote.risks == ["Rain; wind"]


def test_json_broken_in_another_way_is_still_refused():
    assert parse_vote('{"VOTE": "APPROVE"; "CONFIDENCE": 0.8}', DEFAULT_NODES[BELLATOR], 0.1, "test").validation_errors


def test_the_correction_for_a_wrong_source_asks_for_the_quote_too():
    message = correction_request(SOURCE_NOT_SUPPLIED)
    assert "exact id" in message and "exact quote" in message
    assert "exact quote" not in correction_request("missing confidence")
    long = correction_request(", ".join([SOURCE_NOT_SUPPLIED] + [f"problem number {n}" for n in range(90)]))
    assert len(long) <= fit.CORRECTION_RESERVE_CHARS and "exact quote" in long and "further problems" in long
    assert SOURCE_NOT_SUPPLIED in parse_vote(_answer().replace('"source": "proposal"', '"source": "decision:12"'),
                                             DEFAULT_NODES[BELLATOR], 0.1, "test", _context()).validation_errors


# ---- 98: RETRY repeats the first try exactly -------------------------------------------------------------------

@pytest.mark.parametrize("first", [True, False])
def test_retry_keeps_the_proposal_only_choice_of_the_first_try(monkeypatch, first):
    from tests.test_directorate_interaction import button
    from tests.test_directorate_submit_controls import scene
    from ui import flet_app as gui

    page, state = scene("Original proposal")
    monkeypatch.setattr(gui, "update_proposal", lambda *args, **kwargs: {})
    seen = []

    def fail(state, proposal, **kwargs):
        seen.append((proposal, kwargs["proposal_only"]))
        raise ValueError("made-up failure")

    monkeypatch.setattr(gui, "submit_proposal_live_for_gui", fail)
    state.proposal_only = first
    button(page, "SUBMIT TO TRIBUNAL").on_click(None)
    worker, args = page.jobs.pop()
    state.proposal_only = not first  # changed after the vote was sent
    worker(*args)
    button(page, "RETRY").on_click(None)
    worker, args = page.jobs.pop()
    worker(*args)
    assert seen == [("Original proposal", first)] * 2
    assert state.proposal_only is not first  # the box itself is left as the owner set it


def test_the_vote_reads_the_choice_it_was_sent_with(monkeypatch):
    from tests.test_directorate import make_state
    from ui import flet_app as gui

    asked = []

    class Stop(Exception):
        pass

    def packet(query, proposal_only=False):
        asked.append(proposal_only)
        raise Stop

    monkeypatch.setattr(gui, "create_proposal", lambda **kwargs: {"proposal_id": "fixture"})
    monkeypatch.setattr(gui, "build_context_packet", packet)
    for box, sent in ((False, True), (True, False), (True, None)):
        state = make_state()
        state.config.backend = "mock"
        state.proposal_only = box
        with pytest.raises(Stop):
            gui.submit_proposal_live_for_gui(state, "Paint the greenhouse?", skip_animations=True, proposal_only=sent)
    assert asked == [True, False, True]


# ---- 112 and 116: the search of the working notes --------------------------------------------------------------

@pytest.fixture
def notes(tmp_path, monkeypatch):
    from core.knowledge import vault_search

    folder = tmp_path / "vault" / "20 Projects"
    folder.mkdir(parents=True)
    monkeypatch.setenv("CONSENSUS_SECOND_BRAIN", str(tmp_path / "vault"))
    monkeypatch.delenv(vault_search.FOLDERS_ENV, raising=False)

    def write(**texts):
        for name, text in texts.items():
            (folder / f"{name}.md").write_text(text, encoding="utf-8")
        return vault_search
    return write


@pytest.mark.parametrize("line", ["| Password | hunter2hunter2 |", "| **API key** | hunter2hunter2 |",
                                  "| Site | Password |\n|---|---|\n| Shop | hunter2hunter2 |", "contraseña: hunter2hunter2",
                                  "Contrasenya: hunter2hunter2", "Wachtwoord = hunter2hunter2", "| Contraseña | hunter2hunter2 |"])
def test_a_password_in_a_table_or_in_another_language_is_left_out(notes, line):
    vault = notes(Kite=f"# Kite\n\nzebra\n{line}\n\nA plain zebra line.")
    answer = vault.search("zebra", 10)
    assert "hunter2" not in json.dumps(answer) and answer["private_paragraphs_left_out"] == 1
    assert "hunter2" not in vault.read("20 Projects/Kite.md")["text"]


def test_an_ordinary_table_is_still_found(notes):
    vault = notes(Kite="| Kite | Colour |\n|---|---|\n| zebra | blue |")
    assert "blue" in vault.search("zebra", 10)["matches"][0]["text"]


def test_a_note_is_found_by_its_file_name_alone(notes):
    vault = notes(Deployment="# Steps\n\npassword: hunter2hunter2\n\nFirst build, then copy.\n\nLast, tell everyone.",
                  Other="A line about deployment.")
    matches = vault.search("deployment", 10)["matches"]
    assert [match["note"] for match in matches] == ["20 Projects/Other.md", "20 Projects/Deployment.md"]
    assert matches[1]["text"] == "First build, then copy."


def test_a_named_note_with_only_private_text_is_not_shown(notes):
    vault = notes(Deployment="password: hunter2hunter2")
    assert vault.search("deployment", 10)["matches"] == []
