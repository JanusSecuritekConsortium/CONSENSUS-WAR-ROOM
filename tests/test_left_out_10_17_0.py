"""10.17.0: the saved report and the cable say how many background references and news items were left out as not
about the proposal; the voters never read those counts. Example data only; no model is called and no window opens.
"""
from __future__ import annotations

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting.relevance import left_out_sentence

QUESTION = "Should the library lend e-readers to members for two weeks at a time?"
ABOUT = {"title": "Library e-reader lending", "text": "The library lends e-readers to members for two weeks.",
         "source_url": "https://example.test/library"}
UNRELATED = {"title": "Night patrols", "text": "Patrol boats crossed the strait at night.",
             "source_url": "https://example.test/patrols"}


def _result(left_out=None):
    votes = {key: Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Reasoned")
             for key in (RATIONALIS, AETERNUM, BELLATOR)}
    result = TribunalResult(QUESTION, FinalVerdict.APPROVE, .9, "Majority approves.", votes, {}, True, [], "s1",
                            "military")
    if left_out is not None:
        result.context_left_out = left_out
    return result


def _background(monkeypatch, matches):
    from core.memory import context
    monkeypatch.setattr(context, "retrieve_relevant_context", lambda *a, **k: {"items": [], "prior_decisions_used": 0,
                                                                                "summary": "none"})
    monkeypatch.setattr(context, "shared_brain_context", lambda: {"summary": "brief"})
    monkeypatch.setattr(context, "search_ghostnotes", lambda query, limit=3: {"matches": [dict(m) for m in matches]})
    return context.build_context_packet(QUESTION)


def test_the_background_counts_what_it_left_out_even_when_it_kept_nothing(monkeypatch):
    packet = _background(monkeypatch, [UNRELATED, UNRELATED])
    assert "external_reference_context" not in packet  # nothing unrelated reaches the voters
    assert packet["left_out"] == {"references": 2}
    packet = _background(monkeypatch, [UNRELATED, ABOUT])
    assert packet["left_out"] == {"references": 1}
    assert [m["source_url"] for m in packet["external_reference_context"]["matches"]] == [ABOUT["source_url"]]
    assert "left_out" not in _background(monkeypatch, [ABOUT])


def test_the_voters_never_read_the_counts():
    from core.prompting.assembler import assemble_monolith_prompt
    context = {"memory_context": {"summary": "none", "left_out": {"references": 3},
                                  "external_reference_context": {"matches": [ABOUT], "left_out": 2}},
               "bellator_context_packet": {"rss_intelligence": {"items": [], "left_out": 40}}}
    prompt = assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], QUESTION, context)
    assert "left_out" not in prompt
    assert ABOUT["source_url"] in prompt  # the references themselves are still there
    assert context["memory_context"]["left_out"] == {"references": 3}  # the context itself is unchanged


def test_the_vote_hands_the_counts_to_its_result():
    from core.voting.orchestrator import VotingOrchestrator
    packets = {BELLATOR: {"bellator_context_packet": {"rss_intelligence": {"items": [], "left_out": 40}}}}
    assert VotingOrchestrator._left_out({"left_out": {"references": 3}}, packets) == {"references": 3, "news": 40}
    assert VotingOrchestrator._left_out({"summary": "none"}, {}) == {}  # proposal only, or nothing left out
    assert VotingOrchestrator._left_out(None, {BELLATOR: {"bellator_context_packet": {"mode": "error"}}}) == {}
    orchestrator = VotingOrchestrator.__new__(VotingOrchestrator)
    orchestrator.transcript, orchestrator.complete, orchestrator.simulation = [], True, False
    orchestrator.owner_answers, orchestrator.lookup_answers = [], []
    orchestrator.left_out = {"references": 3, "news": 40}
    result = _result()
    orchestrator.attach_audit(result)
    assert result.context_left_out == {"references": 3, "news": 40}


def test_one_plain_sentence():
    assert left_out_sentence({"references": 3, "news": 40}) == \
        "Left out as not about the proposal: 3 background references and 40 news items."
    assert left_out_sentence({"news": 1}) == "Left out as not about the proposal: 1 news item."
    assert left_out_sentence({"references": 1, "news": 0}) == "Left out as not about the proposal: 1 background reference."
    assert left_out_sentence({}) == left_out_sentence(None) == left_out_sentence({"news": "x"}) == ""


def test_the_cable_the_saved_report_and_the_record_say_it(monkeypatch):
    from core import logging as consensus_logging
    from core.export.cable import render_cable
    from core.export.verdict import _markdown, _verdict_payload
    from core.history import result_to_dict
    sentence = "Left out as not about the proposal: 3 background references and 40 news items."
    result = _result({"references": 3, "news": 40})
    assert sentence in render_cable(result, [])
    assert result_to_dict(result)["context_left_out"] == {"references": 3, "news": 40}
    logged = []
    monkeypatch.setattr(consensus_logging, "log_event", lambda kind, payload, **k: logged.append((kind, payload)))
    consensus_logging.log_decision_trace(result)
    trace = next(payload for kind, payload in logged if kind == "decision_trace")
    assert trace["context_left_out"] == {"references": 3, "news": 40}
    assert f"- {sentence}\n" in _markdown(_verdict_payload(trace))


def test_a_vote_with_nothing_left_out_reads_as_before():
    from core.export.cable import render_cable
    from core.export.verdict import _markdown, _verdict_payload
    assert "Left out" not in render_cable(_result(), [])
    text = _markdown(_verdict_payload({"session_id": "s1", "final_verdict": "APPROVE", "votes": {}}))
    assert "Left out" not in text and "`\n\n## Votes" in text  # the header ends as it did
