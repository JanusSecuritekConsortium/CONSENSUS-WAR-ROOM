"""10.50.0 (proposal 128): the saved report, the cable and background-vote results say when a voter could not read all
the news found for it. Example data only; no model is called and no window opens.
"""
from __future__ import annotations

import json

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting import orchestrator as orchestrator_module
from core.voting.orchestrator import VotingOrchestrator
from core.voting.relevance import news_read_sentence

QUESTION = "Should the library lend e-readers to members for two weeks at a time?"
READ = {BELLATOR: {"news_found": 12, "news_read": 8}}
SENTENCE = f"{BELLATOR} read 8 of 12 news items; the rest did not fit."


def _result(read=None, left_out=None):
    votes = {key: Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Reasoned")
             for key in (RATIONALIS, AETERNUM, BELLATOR)}
    return TribunalResult(QUESTION, FinalVerdict.APPROVE, .9, "Majority approves.", votes, {}, True, [], "s1",
                          "military", context_read=read or {}, context_left_out=left_out or {})


def test_one_plain_sentence():
    assert news_read_sentence(READ) == SENTENCE
    assert news_read_sentence({BELLATOR: {"news_found": 1, "news_read": 0}}) == \
        f"{BELLATOR} read 0 of 1 news item; the rest did not fit."
    assert news_read_sentence({BELLATOR: {"news_found": 12, "news_read": 12}}) == ""
    for nothing in ({}, None, "x", {BELLATOR: None}, {BELLATOR: {"news_found": "x", "news_read": 1}}, {BELLATOR: {}}):
        assert news_read_sentence(nothing) == ""


def test_the_cable_the_saved_report_and_the_record_say_it(monkeypatch):
    from core import logging as consensus_logging
    from core.export.cable import render_cable
    from core.export.verdict import _markdown, _verdict_payload
    from core.history import result_to_dict
    result = _result(READ, {"news": 40})
    assert SENTENCE in render_cable(result, [])
    assert result_to_dict(result)["context_read"] == READ
    logged = []
    monkeypatch.setattr(consensus_logging, "log_event", lambda kind, payload, **k: logged.append((kind, payload)))
    consensus_logging.log_decision_trace(result)
    trace = next(payload for kind, payload in logged if kind == "decision_trace")
    report = _markdown(_verdict_payload(trace))
    assert f"- Left out as not about the proposal: 40 news items.\n- {SENTENCE}\n" in report
    del trace["context_read"]  # a vote saved before 10.50.0
    assert "did not fit" not in _markdown(_verdict_payload(trace))
    assert "did not fit" not in render_cable(_result({BELLATOR: {"news_found": 3, "news_read": 3}}), [])


def test_background_results_and_the_phone_show_the_line():
    from integrations.mcp.tribunal_job import summary
    from integrations.phone import server
    record = {"session_id": "s1", "verdict": "APPROVE", "context_read": READ}
    assert summary(record)["left_out"] == SENTENCE
    both = summary({**record, "context_left_out": {"references": 2, "news": 40}})
    assert both["left_out"] == f"Left out as not about the proposal: 2 background references and 40 news items. {SENTENCE}"
    assert "context_read" not in json.dumps(both)
    view = server._view({"ticket": "0123456789ab", "status": "finished", "query": "Buy a kettle?", "result": both})
    assert view["result"]["left_out"] == both["left_out"]  # not cut


class _Voters:
    """Answers every voter the same way; not a mock backend, so the prompts are fitted."""

    def send_to_agent(self, agent_id, prompt, context):
        peers = [{"peer": peer, "round": context["deliberation"]["round"] - 1, "claim": "Lending is cheap.",
                  "stance": "support", "reason": "It matches the proposal."}
                 for peer in (RATIONALIS, AETERNUM, BELLATOR)
                 if peer != agent_id and context["deliberation"]["previous_rounds"]]
        argument = {"claim": "Lending is cheap.", "evidence": [{"source": "proposal", "detail": "Two weeks at a time"}],
                    "assumptions": [], "strongest_objection": "Devices may be lost.", "change_condition": "High losses"}
        return (f"VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.8\nCRITICAL_RISK: false\nLOW_STAKES: true\n"
                f"RATIONALE: Cheap to try.\nRISKS: loss;\nCONDITIONS: none\nARGUMENT: {json.dumps(argument)}\n"
                f"PEER_RESPONSES: {json.dumps(peers)}\nREVIEW_REQUIRED: false\nREVIEW_REASON:\nVOTE_CHANGE_REASON:\n"
                "UNRESOLVED_DISAGREEMENTS: []")


@pytest.mark.parametrize("kept_by_round, expected", [
    ({1: 5, 2: 2, 3: 0}, 5), ({1: 1, 2: 4, 3: 2}, 4), ({1: 12, 2: 3, 3: 3}, 12), ({1: 0, 2: 0, 3: 0}, 0)])
def test_a_vote_records_the_most_news_a_voter_read_in_one_round(monkeypatch, kept_by_round, expected):
    def fitted(render, context, max_output_tokens, system_prompt_chars=0):
        news = (context.get("bellator_context_packet") or {}).get("rss_intelligence")
        if news:
            del news["items"][kept_by_round[context["deliberation"]["round"]]:]
        return render(context), []

    items = [{"title": f"Library news {n}", "url": f"https://example.test/{n}", "source": "Example",
              "excerpt": f"Library report number {n}."} for n in range(12)]
    monkeypatch.setattr(orchestrator_module, "fit_prompt", fitted)
    monkeypatch.setattr(orchestrator_module, "log_event", lambda *a, **k: None)
    monkeypatch.setattr(orchestrator_module, "log_error", lambda *a, **k: None)
    monkeypatch.setattr(orchestrator_module, "build_aeternum_data_enrichment", lambda *a, **k: {"items": []})
    monkeypatch.setattr(VotingOrchestrator, "_build_bellator_context_packet",
                        lambda self, query: {"rss_intelligence": {"items": items}})
    orchestrator = VotingOrchestrator(DEFAULT_NODES, _Voters())
    orchestrator.cast_votes(QUESTION, "s", "military")
    assert orchestrator.complete, [turn["validation_errors"] for turn in orchestrator.transcript]
    result = _result()
    orchestrator.attach_audit(result)
    assert result.context_read == {BELLATOR: {"news_found": 12, "news_read": expected}}
    assert bool(news_read_sentence(result.context_read)) == (expected < 12)


def test_a_vote_without_news_records_nothing():
    assert VotingOrchestrator._news_count({}) == 0
    assert VotingOrchestrator._news_count({"bellator_context_packet": {"mode": "error"}}) == 0
