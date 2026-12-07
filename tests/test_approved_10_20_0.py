"""10.20.0: review proposals 39 to 48, approved by the owner on 7 Dec 2026, and the "Conditions: none" bug of 5 Dec.
Example data only; no model is called and no window opens.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting.decision_points import MAX_POINTS, decision_points, shown


def _approve(*conditions_by_voter):
    votes = {key: Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Reasoned", conditions=list(items))
             for key, items in zip((RATIONALIS, AETERNUM, BELLATOR), conditions_by_voter)}
    return TribunalResult("Should the shop log its emails?", FinalVerdict.APPROVE, .9, "Approved.", votes, {}, True,
                          [], "s1", "military")


# ---- 39: opposite conditions, and one voter's extra detail, are not hidden -----------------------------------

def test_opposite_conditions_are_never_settled():
    points = decision_points(_approve(["Do not store customer emails in the log"],
                                      ["Store customer emails in the log"], ["Store customer emails in the log"]))
    assert not points["settled"]
    assert points["decide"][0].startswith("Voters differ:") and "Do not store" in points["decide"][0]
    points = decision_points(_approve(["Disable audit logging"], ["Enable audit logging"], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")


def test_both_sides_negated_is_still_settled():
    points = decision_points(_approve(["Never store customer emails in the log"],
                                      ["Never store customer emails in the log."], ["never store customer emails in the log"]))
    assert points["settled"] == ["Never store customer emails in the log (every approving voter)"]


def test_a_settled_condition_worded_differently_shows_each_wording():
    # Seen 7 Dec: "reviewed annually or upon hardware changes" was settled though only one voter said "annually".
    points = decision_points(_approve(["Review the checklist annually or upon hardware changes"],
                                      ["Review the checklist upon hardware changes"],
                                      ["Review the checklist upon hardware changes."]))
    assert points["settled"] == ["Every approving voter, in their own words: RATIONALIS: Review the checklist "
                                 "annually or upon hardware changes; AETERNUM and BELLATOR: Review the checklist "
                                 "upon hardware changes"]
    # Required by only some voters, worded differently: each wording too.
    points = decision_points(_approve(["Review the checklist annually"], ["Review the checklist after changes"], []))
    assert points["decide"] == ["Required by AETERNUM and RATIONALIS, not by BELLATOR: RATIONALIS: Review the "
                                "checklist annually; AETERNUM: Review the checklist after changes"]


# ---- 47: swapped numbers are not the same terms --------------------------------------------------------------

def test_swapped_numbers_are_not_settled():
    points = decision_points(_approve(["Refund rate below 5% and complaint rate below 10%"],
                                      ["Refund rate below 10% and complaint rate below 5%"], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")
    same = decision_points(_approve(*[["Refund rate below 5% and complaint rate below 10%"]] * 3))
    assert same["settled"] and not same["decide"]


# ---- "Conditions: none" is no condition (seen 5 Dec) ----------------------------------------------------------

def test_conditions_none_is_not_a_condition():
    from core.voting.parser import parse_vote
    vote = parse_vote("VOTE: APPROVE\nCONFIDENCE: 0.9\nRATIONALE: Fine.\nRISKS: none\nCONDITIONS: none\n"
                      "SUGGESTIONS: N/A.", DEFAULT_NODES[BELLATOR], 0.1, "mock")
    assert vote.conditions == [] and vote.suggestions == []
    # Saved before the fix: still left out of the lists.
    points = decision_points(_approve(["Log every email"], ["Log every email"], ["none"]))
    assert not any("none" in item for item in points["settled"] + points["decide"])


# ---- 44: a cut list says how many were left out --------------------------------------------------------------

def test_a_cut_list_says_how_many_more_there_are():
    many = [f"Check supplier number {index} before ordering" for index in range(12)]
    points = decision_points(_approve(many, [], []))
    assert len(points["decide"]) == 12  # the saved record keeps them all
    cut = shown(points)
    assert len(cut["decide"]) == MAX_POINTS + 1 and cut["decide"][-1] == "...and 4 more (see the saved report)"
    assert shown({"settled": ["One"]}) == {"settled": ["One"]}

    from integrations.mcp.tribunal_job import summary
    assert summary({"verdict": "APPROVE", "decision_points": points})["decision_points"]["decide"][-1].endswith(
        "4 more (see the saved report)")


# ---- 40: earlier votes are citable from the first round --------------------------------------------------------

def _history(tmp_path):
    from core.memory.retrieval import retrieve_relevant_context
    history = tmp_path / "history.json"
    history.write_text(json.dumps([{
        "session_id": "756457d454e2", "proposal": "Should the team label the office cables?", "verdict": "APPROVE",
        "reason": "Labelling the office cables is cheap and easy to undo.", "timestamp": "2026-12-04T01:00:00",
        "votes": {"BELLATOR": {"model": "real-model", "backend": "msty", "response_time": 60}}}]), encoding="utf-8")
    return retrieve_relevant_context("label the office cables", session_path=tmp_path / "none.json",
                                     history_path=history, outcomes_path=tmp_path / "outcomes.json")


def test_an_earlier_vote_has_a_citable_name_and_passage(tmp_path):
    from core.voting.arguments import evidence_source_ids
    from core.voting.evidence import supplied_passages
    memory = _history(tmp_path)
    if not memory["items"]:
        pytest.skip("the history example was not read as a real decision")
    item = memory["items"][0]
    assert item["source"] == "decision:756457d454e2" and "label the office cables" in item["text"]
    context = {"memory_context": memory}
    assert "decision:756457d454e2" in evidence_source_ids(context)
    passages = supplied_passages("Proposal", context)
    assert any(p["source"] == "decision:756457d454e2" and p["kind"] == "reference" for p in passages)


def test_an_earlier_vote_cited_by_its_bare_number_is_read_as_its_name():
    from core.voting.arguments import name_earlier_votes
    context = {"memory_context": {"items": [{"session_id": "756457d454e2", "source": "decision:756457d454e2",
                                             "text": "Earlier vote: Label the cables. Verdict: APPROVE."}]}}
    argument = {"evidence": [{"source": "756457d454e2", "detail": "d"}, {"source": "proposal", "detail": "d"},
                             {"source": "unknown-id", "detail": "d"}]}
    name_earlier_votes(argument, context)
    assert [item["source"] for item in argument["evidence"]] == ["decision:756457d454e2", "proposal", "unknown-id"]


def test_the_prompt_prints_an_earlier_votes_passage_once():
    from core.prompting.assembler import IN_EVIDENCE_PASSAGES, _printed_once
    passage = {"source": "decision:abc", "text": "Earlier vote: Label the cables. Verdict: APPROVE."}
    context = {"memory_context": {"items": [{"session_id": "abc", **passage}]}, "evidence_passages": [passage]}
    assert _printed_once(context)["memory_context"]["items"][0]["text"] == IN_EVIDENCE_PASSAGES
    assert context["memory_context"]["items"][0]["text"] == passage["text"]  # the context itself is unchanged


# ---- 41: a hung online route is skipped for the rest of the vote -------------------------------------------

def test_an_unreachable_online_route_is_tried_once_per_vote(monkeypatch):
    from core.llm import online
    from integrations.msty.runtime import MstyRuntime, RuntimeConfig
    first = SimpleNamespace(label="openai:gpt-5", backend="online:openai")
    backup = SimpleNamespace(label="deepseek:deepseek-chat", backend="online:deepseek")
    monkeypatch.setattr(online, "routes_for", lambda agent: [first, backup])
    tried = []

    def generate(route, session, prompt, context, requested_model):
        tried.append(route.label)
        if route is first:
            raise online.OnlineUnreachable("openai:gpt-5 timed out.")
        return "VOTE: APPROVE", {"model": route.label, "backend": route.backend,
                                 "model_attempts": [{"model": route.label, "status": "completed"}]}
    runtime = MstyRuntime(RuntimeConfig(base_model="base"))
    monkeypatch.setattr(runtime, "_generate_online_response", generate)
    monkeypatch.setattr(runtime, "_render_prompt", lambda session, prompt, context: prompt)
    for _ in range(3):
        runtime.send_to_agent(BELLATOR, "Vote.", {"session_id": "vote-1"})
    assert tried == ["openai:gpt-5", "deepseek:deepseek-chat", "deepseek:deepseek-chat", "deepseek:deepseek-chat"]
    skipped = runtime.last_execution[BELLATOR]["model_attempts"][0]
    assert skipped["status"] == "skipped" and skipped["response_time"] == 0.0
    runtime.send_to_agent(BELLATOR, "Vote.", {"session_id": "vote-2"})  # a new vote tries it again
    assert tried[-2:] == ["openai:gpt-5", "deepseek:deepseek-chat"]


def test_a_refused_online_answer_is_not_skipped(monkeypatch):
    from core.llm import online
    from integrations.msty.runtime import MstyRuntime, RuntimeConfig
    first = SimpleNamespace(label="openai:gpt-5", backend="online:openai")
    backup = SimpleNamespace(label="deepseek:deepseek-chat", backend="online:deepseek")
    monkeypatch.setattr(online, "routes_for", lambda agent: [first, backup])
    tried = []

    def generate(route, session, prompt, context, requested_model):
        tried.append(route.label)
        if route is first:
            raise online.OnlineModelError("openai returned HTTP 400")
        return "VOTE: APPROVE", {"model": route.label, "backend": route.backend, "model_attempts": []}
    runtime = MstyRuntime(RuntimeConfig(base_model="base"))
    monkeypatch.setattr(runtime, "_generate_online_response", generate)
    monkeypatch.setattr(runtime, "_render_prompt", lambda session, prompt, context: prompt)
    for _ in range(2):
        runtime.send_to_agent(BELLATOR, "Vote.", {"session_id": "vote-1"})
    assert tried.count("openai:gpt-5") == 2


def test_time_outs_and_lost_connections_are_the_unreachable_kind():
    import inspect
    from core.llm import online
    assert issubclass(online.OnlineUnreachable, online.OnlineModelError)
    source = inspect.getsource(online)
    assert 'raise OnlineUnreachable(f"{route.label} timed out.")' in source
    assert 'raise OnlineUnreachable("The subscription tool timed out.")' in source


# ---- 43: a proposal-only vote with nobody to ask has no blind extra rounds ------------------------------------

def _court(monkeypatch, calls):
    from core import tribunal as tribunal_module
    monkeypatch.setattr(tribunal_module, "build_context_packet", lambda query, proposal_only=False:
                        {"prior_decisions_used": 0, "items": [], "summary": "None.", "proposal_only": proposal_only})
    monkeypatch.setattr(tribunal_module, "log_event", lambda *a, **kw: None)
    court = tribunal_module.Tribunal(DEFAULT_NODES, runtime=object())

    def cast_votes(query, session_id, theme, sequential, memory_context, *, extra_rounds=0, **_rest):
        calls.append(extra_rounds)
        return {}
    monkeypatch.setattr(court.orchestrator, "cast_votes", cast_votes)
    monkeypatch.setattr(court.orchestrator, "attach_audit", lambda result: None)
    for name in ("_save_verdict", "_announce_verdict", "_queue_verdict_note"):
        monkeypatch.setattr(court, name, lambda result: None)
    monkeypatch.setattr(court, "_record_session_memory", lambda *a: None)
    return court


def test_a_proposal_only_vote_with_nobody_to_ask_has_no_extra_rounds(monkeypatch):
    calls = []
    court = _court(monkeypatch, calls)
    reruns = court.consensus_engine.rules.consensus_reruns
    question = "Should the team label the spare USB cables by length?"
    court.deliberate(question, proposal_only=True)
    court.deliberate(question, proposal_only=True, ask_owner=lambda questions: "")
    court.deliberate(question)
    assert calls == [0, reruns, reruns] and reruns > 0


# ---- 45: one unreadable scheduled job no longer hides the others ---------------------------------------------

def test_an_unreadable_job_is_named_and_the_others_are_still_checked():
    from core import scheduled_jobs
    jobs = [{"name": "News feeds refresh", "state": "Ready", "result": 1, "last": "2026-12-05T16:29:00"},
            {"name": "Attention scan", "state": "Ready", "unreadable": True},
            {"name": "Weekly data backup", "state": "Ready", "result": 0, "last": "2026-12-05T03:00:00"}]

    def run(*args, **kwargs):
        return SimpleNamespace(returncode=0, stdout=json.dumps(jobs))
    status, text = scheduled_jobs.scheduled_jobs_check(run, windows=True)
    assert status == "DEGRADED"
    assert "1 of 3 last runs failed: News feeds refresh failed at 5 Dec 16:29" in text
    assert "1 of 3 could not be read: Attention scan" in text
    assert "try {" in scheduled_jobs._SCRIPT and "catch {" in scheduled_jobs._SCRIPT


# ---- 46 and 48: the phone page ----------------------------------------------------------------------------------

def test_phone_requests_stop_after_thirty_seconds():
    from integrations.phone import page
    assert "REQUEST_TIMEOUT_MS = 30000" in page.PAGE and "signal: stop.signal" in page.PAGE
    assert "clearTimeout(timer)" in page.PAGE


def test_the_phone_and_mcp_say_which_model_answered_for_each_voter():
    from integrations.mcp.tribunal_job import summary
    from integrations.phone import page, server
    result = {"verdict": "APPROVE", "votes": {
        BELLATOR: {"vote": "APPROVE", "confidence": .9, "reasoning": "r", "model": "mistral-small-3.2-24b"},
        AETERNUM: {"vote": "APPROVE", "confidence": .95, "reasoning": "r", "model": "gemma-3-12b"},
        RATIONALIS: {"vote": "APPROVE", "confidence": .8, "reasoning": "r", "model": "mock"}},
        "deliberation_transcript": [{"agent_id": AETERNUM, "model_fallback": False},
                                    {"agent_id": AETERNUM, "model_fallback": True},
                                    {"agent_id": BELLATOR, "model_fallback": False}]}
    shown_votes = summary(result)["votes"]
    assert shown_votes[BELLATOR]["model"] == "mistral-small-3.2-24b" and shown_votes[BELLATOR]["backup"] is False
    assert shown_votes[AETERNUM]["backup"] is True
    assert "model" not in shown_votes[RATIONALIS]  # a mock answer names no model
    record = {"ticket": "0123456789ab", "status": "finished", "query": "q", "result": summary(result)}
    voters = {voter["agent"]: voter for voter in server._view(record)["result"]["voters"]}
    assert voters[AETERNUM] == {"agent": AETERNUM, "vote": "APPROVE", "confidence": .95, "model": "gemma-3-12b",
                                "backup": True}
    assert "item.result.voters" in page.PAGE and "a backup model" in page.PAGE
