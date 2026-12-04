"""10.8.1: a second extra round's prompt fits the voter's model (test vote of 2 Dec 2026).

Each extra round's looked-up passages were kept for every later round and nothing could trim them, so in the
second extra round BELLATOR's prompt stayed over its budget after every other trim and left no room for the
answer: three attempts stopped at "length". Earlier rounds' passages are now dropped, and the latest round's are
shortened as the last step. Since 10.13.0 (owner, 4 Dec 2026, proposal 32) the personal brief is shortened to its
floor before an earlier round's passages go. Example data only.
"""
from __future__ import annotations

from copy import deepcopy

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.prompting import fit
from core.voting.arguments import evidence_source_ids
from core.voting.evidence import supplied_passages

QUERY = "Put name cards on the meeting-room doors"
OLD = {"source": "https://example.test/archive/an-older-reference-with-a-long-address", "text": "o" * 700}
NEW = {"source": "decision:example", "text": "An earlier vote approved door cards for one floor. " + "n" * 650}


def context_with_lookups(brief="b" * 2_000):
    assessment = {"vote": "ABSTAIN", "confidence": 0.8, "critical_risk": False, "review_required": False,
                  "argument": {"claim": "Cards may fall off.", "strongest_objection": "They are cheap.",
                               "change_condition": "How often are rooms booked by mistake?"},
                  "peer_responses": [{"peer": "X", "round": 3, "claim": "c" * 300, "reason": "r" * 200}] * 2,
                  "reasoning": "w" * 900, "conditions": ["How often are rooms booked by mistake?"]}
    return {
        "memory_context": {"second_brain": brief},
        "lookup_answers": [{"after_round": 3, "questions": [], "passages": [deepcopy(OLD)]},
                           {"after_round": 4, "questions": [], "passages": [deepcopy(NEW)]}],
        "deliberation": {"round": 5, "phase": "revision", "rerun": 2, "previous_rounds": [
            {"round": 4, "phase": "revision",
             "assessments": {name: deepcopy(assessment) for name in (BELLATOR, AETERNUM, RATIONALIS)}}]},
    }


def render(context):
    # As the orchestrator does: passages and source ids follow the context.
    context["evidence_passages"] = supplied_passages(QUERY, context)
    context["evidence_source_ids"] = evidence_source_ids(context)
    return str(context)


def fitted(monkeypatch, budget):
    context = context_with_lookups()
    monkeypatch.setattr(fit, "char_budget", lambda *a: budget)
    prompt, trimmed = fit.fit_prompt(render, context, 1600)
    return context, prompt, trimmed


def test_an_earlier_rounds_passages_go_once_the_brief_is_at_its_floor(monkeypatch):
    full = len(render(context_with_lookups()))
    context, prompt, trimmed = fitted(monkeypatch, full - 2_000)
    assert trimmed[-1] == fit.EARLIER_LOOKUP and len(prompt) <= full - 2_000
    assert set(trimmed[:-1]) == {"memory_context.second_brain"}
    assert [entry["after_round"] for entry in context["lookup_answers"]] == [4]
    assert context["memory_context"]["second_brain"].startswith("b" * fit.BRIEF_FLOOR)


def test_a_dropped_passage_can_no_longer_be_cited(monkeypatch):
    full = len(render(context_with_lookups()))
    context, _, _ = fitted(monkeypatch, full - 2_000)
    assert OLD["source"] not in context["evidence_source_ids"]
    assert NEW["source"] in context["evidence_source_ids"]
    assert all(item["source"] != OLD["source"] for item in context["evidence_passages"])


def test_the_latest_rounds_passages_are_kept_and_shortened_last(monkeypatch):
    context, _, trimmed = fitted(monkeypatch, 10)
    assert trimmed.index("memory_context.second_brain") < trimmed.index(fit.EARLIER_LOOKUP)
    assert trimmed.index(fit.LATEST_ROUND) < trimmed.index(fit.LATEST_LOOKUP) == len(trimmed) - 1
    passage = context["lookup_answers"][0]["passages"][0]
    assert passage["text"].startswith("An earlier vote approved door cards for one floor.")
    assert passage["text"].endswith("[shortened to fit]") and len(passage["text"]) < 400
    shown = next(item for item in context["evidence_passages"] if item["source"] == NEW["source"])
    assert shown["text"] == passage["text"]  # a quote is checked against the text the voter saw


def test_a_single_extra_rounds_passages_are_never_dropped(monkeypatch):
    context = context_with_lookups()
    context["lookup_answers"].pop(0)
    monkeypatch.setattr(fit, "char_budget", lambda *a: 10)
    _, trimmed = fit.fit_prompt(render, context, 1600)
    assert fit.EARLIER_LOOKUP not in trimmed and len(context["lookup_answers"]) == 1


def test_fitting_still_ends(monkeypatch):
    context = context_with_lookups()
    monkeypatch.setattr(fit, "char_budget", lambda *a: 10)
    calls = []

    def counting(ctx):
        calls.append(1)
        assert len(calls) < 50, "fit_prompt kept looping"
        return render(ctx)
    _, trimmed = fit.fit_prompt(counting, context, 1600)
    assert trimmed.count(fit.LATEST_LOOKUP) == 1 and trimmed.count(fit.EARLIER_LOOKUP) == 1
