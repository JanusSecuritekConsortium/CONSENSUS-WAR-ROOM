"""10.7.1: an extra round's prompt fits the voter's context window (test vote of 1 Dec 2026).

In the first extra round CONSENSUS added the passages it had looked up to prompts that were already full after
every extra had been trimmed; each passage was printed twice (in lookup_answers and in evidence_passages), and
BELLATOR's prompt reached 8,782 tokens of the model's 8,192, so the server refused it and the vote ended without
a verdict. Example data only.
"""
from __future__ import annotations

from copy import deepcopy

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.llm.prompts import build_node_prompt
from core.models import Vote, VoteValue
from core.prompting import fit
from core.prompting.assembler import IN_EVIDENCE_PASSAGES
from core.voting.arguments import validate_argument
from core.voting.evidence import supplied_passages

PASSAGE = {"source": "decision:earlier", "text": "Earlier vote: buy a label printer. Verdict: APPROVE. Labels are reprinted monthly."}
ANSWER = {"source": "owner_answer_1", "text": "The example printer uses 20 W.", "after_round": 3,
          "questions": []}


def _rerun_context(**extra):
    context = {"deliberation": {"round": 4, "phase": "revision", "rerun": 1, "previous_rounds": []}, **extra}
    context["evidence_passages"] = supplied_passages("Buy a label printer", context)
    return context


# ---- a looked-up passage or an owner's answer is printed once -----------------------------------------------

def test_a_looked_up_passage_is_printed_once_and_still_quotable():
    context = _rerun_context(lookup_answers=[{"after_round": 3, "questions": [], "passages": [PASSAGE]}])
    before = deepcopy(context)
    prompt = build_node_prompt(DEFAULT_NODES[BELLATOR], "Buy a label printer", context)
    assert prompt.count("Labels are reprinted monthly.") == 1 and IN_EVIDENCE_PASSAGES in prompt
    assert "each passage's text is in evidence_passages" in prompt
    assert context == before  # only the printed copy changes; the quote checks read evidence_passages
    assert any(item["text"] == PASSAGE["text"] for item in context["evidence_passages"])


def test_an_owners_answer_is_printed_once():
    prompt = build_node_prompt(DEFAULT_NODES[BELLATOR], "Buy a label printer", _rerun_context(owner_answers=[ANSWER]))
    assert prompt.count("uses 20 W.") == 1 and "The owner has answered the voters' open questions" in prompt


def test_a_passage_missing_from_evidence_passages_keeps_its_text():
    other = {"source": "decision:other", "text": "Something only lookup_answers has."}
    context = _rerun_context(lookup_answers=[{"after_round": 3, "questions": [], "passages": [PASSAGE]}])
    context["lookup_answers"][0]["passages"].append(other)  # added after evidence_passages was built
    prompt = build_node_prompt(DEFAULT_NODES[BELLATOR], "Buy a label printer", context)
    assert "Something only lookup_answers has." in prompt


# ---- the feeds' health reports go before the brief, the latest round is shortened last -----------------------

def _full_context():
    assessment = {"vote": "ABSTAIN", "confidence": 0.8, "critical_risk": False, "review_required": False,
                  "argument": {"claim": "A manual step decays.", "strongest_objection": "It is cheap.",
                               "change_condition": "Is there an example check?", "evidence": [{"source": "proposal",
                                                                                                  "detail": "d" * 180}],
                               "assumptions": ["a" * 120]},
                  "evidence_audit": [{"source": "proposal", "anchor": "matched"}] * 2,
                  "peer_responses": [{"peer": "X", "round": 2, "claim": "c" * 320, "reason": "r" * 180}] * 2,
                  "reasoning": "w" * 900, "conditions": ["Is there an example check?"]}
    return {
        "proposal": "Keep me",
        "bellator_context_packet": {"sources": {"feed": {"diagnostics": "x" * 900}}, "filters": {"f": "y" * 300},
                                    "real_data_layer": {"sources": {"feed": "z" * 300}, "status": "DATA_UNAVAILABLE"},
                                    "operator_note": "feed:DISABLED"},
        "memory_context": {"second_brain": "b" * 2_000},
        "deliberation": {"round": 4, "phase": "revision", "previous_rounds": [
            {"round": 3, "phase": "revision",
             "assessments": {name: deepcopy(assessment) for name in (BELLATOR, AETERNUM, RATIONALIS)}}]},
    }


def test_health_reports_go_first_then_the_brief_then_the_latest_round(monkeypatch):
    context = _full_context()
    monkeypatch.setattr(fit, "char_budget", lambda *a: len(str(context)) - 3_000)
    prompt, trimmed = fit.fit_prompt(str, context, 900)
    assert trimmed[:4] == ["bellator_context_packet.sources", "bellator_context_packet.filters",
                           "bellator_context_packet.real_data_layer.sources", "memory_context.second_brain"]
    assert trimmed[-1] == fit.LATEST_ROUND and len(prompt) <= len(str(_full_context())) - 3_000
    assert context["bellator_context_packet"]["operator_note"] == "feed:DISABLED"  # still names each feed's status
    latest = context["deliberation"]["previous_rounds"][-1]["assessments"][AETERNUM]
    assert latest["argument"]["claim"] == "A manual step decays." and latest["conditions"] and latest["excerpted"]
    assert "peer_responses" not in latest and latest["reasoning"].endswith("[shortened to fit]")


def test_a_voter_can_still_answer_a_shortened_round(monkeypatch):
    context = _full_context()
    monkeypatch.setattr(fit, "char_budget", lambda *a: 10)
    fit.fit_prompt(str, context, 900)
    answer = Vote(RATIONALIS, DEFAULT_NODES[RATIONALIS].role, VoteValue.ABSTAIN, .8, "Still uncertain.")
    answer.peer_responses = [{"peer": peer, "round": 3, "claim": "A manual step decays.", "stance": "support",
                              "reason": "Agreed."} for peer in (BELLATOR, AETERNUM)]
    errors = validate_argument(answer, context)
    assert not [error for error in errors if "peer" in error or "vote_change_reason" in error]


def test_fitting_ends_when_the_latest_round_is_already_short(monkeypatch):
    context = _full_context()
    monkeypatch.setattr(fit, "char_budget", lambda *a: 10)
    calls = []

    def counting(ctx):
        calls.append(1)
        assert len(calls) < 50, "fit_prompt kept looping"
        return str(ctx)
    prompt, trimmed = fit.fit_prompt(counting, context, 900)
    assert len(prompt) > 10 and trimmed.count(fit.LATEST_ROUND) == 1  # the server's own refusal stops the vote
