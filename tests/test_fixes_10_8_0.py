"""10.8.0: a cheap step that is easy to undo is decided, not abstained on for want of figures (owner, 2 Dec 2026).

Two voters abstained in every round of two test votes on small, harmless steps that came without figures. Each
voter now says whether the proposal is LOW_STAKES; when every valid voter says so and none reports a critical
risk or asks for human review, an approval no longer needs a mean evidence quality of 0.4. Example data only.
"""
from __future__ import annotations

import json

from config.names import AETERNUM, BELLATOR, RATIONALIS, TRIBUNAL_AGENT_IDS
from config.nodes import DEFAULT_NODES
from core.llm.prompts import build_node_prompt
from core.models import FinalVerdict, Vote, VoteValue
from core.prompting.assembler import load_monolith_profile
from core.voting.engine import ConsensusEngine
from core.voting.parser import parse_vote
from core.voting.rules import ConsensusRules, low_stakes_approval

ANSWER = ("VOTE: APPROVE\nCONFIDENCE: 0.75\nEVIDENCE_QUALITY: 0.1\nCRITICAL_RISK: false\nLOW_STAKES: true\n"
          "RATIONALE: Name cards on the meeting-room doors cost little and come off in a minute.\n"
          "RISKS: cards fall off\nCONDITIONS: How often are the rooms booked by mistake?\n")


def parsed(answer: str) -> Vote:
    return parse_vote(answer, DEFAULT_NODES[AETERNUM], 0, "test")


def swap(answer: str, field: str, value: str) -> str:
    return "\n".join(f"{field}: {value}" if line.startswith(field + ":") else line for line in answer.splitlines())


# ---- the answer field ------------------------------------------------------------------------------------------

def test_low_stakes_is_read_from_an_answer():
    vote = parsed(ANSWER)
    assert vote.low_stakes is True and not vote.validation_errors and vote.vote == VoteValue.APPROVE


def test_a_missing_or_unreadable_value_only_keeps_the_normal_bar():
    assert parsed(ANSWER.replace("LOW_STAKES: true\n", "")).low_stakes is False
    vote = parsed(swap(ANSWER, "LOW_STAKES", "perhaps"))
    assert vote.low_stakes is False and not vote.validation_errors


def test_a_critical_risk_or_review_request_is_never_low_stakes():
    assert parsed(swap(ANSWER, "CRITICAL_RISK", "true")).low_stakes is False
    assert parsed(ANSWER + "REVIEW_REQUIRED: true\nREVIEW_REASON: needs the owner\n").low_stakes is False


def test_an_answer_written_as_json_keeps_the_field():
    answer = json.dumps({"VOTE": "DENY", "CONFIDENCE": 0.7, "EVIDENCE_QUALITY": 0.2, "CRITICAL_RISK": False,
                         "LOW_STAKES": True, "RATIONALE": "Not worth the time."})
    assert parsed(answer).low_stakes is True


# ---- the evidence bar ------------------------------------------------------------------------------------------

def small_step(low_stakes=True):
    items = {role: Vote(role, DEFAULT_NODES[role].role, VoteValue.APPROVE, .75, "Cheap and easy to undo",
                        evidence_quality=.1, low_stakes=low_stakes) for role in TRIBUNAL_AGENT_IDS}
    items[RATIONALIS].vote = VoteValue.ABSTAIN
    items[BELLATOR].evidence_quality = .5
    return items


def decide(items):
    return ConsensusEngine(ConsensusRules(), "military").calculate_result("Security threat attack containment", items, "test")


def test_an_approval_of_a_low_stakes_step_does_not_need_the_evidence_bar():
    result = decide(small_step())
    assert result.verdict == FinalVerdict.APPROVE
    assert "low_stakes_evidence_gate_waived" in result.review_triggers
    assert "insufficient_evidence" not in result.review_triggers


def test_one_voter_who_thinks_it_matters_keeps_the_bar():
    items = small_step()
    items[RATIONALIS].low_stakes = False  # the abstainer still counts: it judged the step consequential
    result = decide(items)
    assert result.verdict == FinalVerdict.NO_CONSENSUS and result.terminal_branch == "evidence_gate_no_consensus"


def test_without_low_stakes_thin_evidence_still_blocks():
    result = decide(small_step(low_stakes=False))
    assert result.terminal_branch == "evidence_gate_no_consensus"


def test_contradicted_evidence_still_blocks_a_low_stakes_step():
    items = small_step()
    items[BELLATOR].evidence_audit = [{"source": "news_1", "support": "contradicts", "freshness": "fresh"}]
    assert decide(items).terminal_branch == "evidence_audit_no_consensus"


def test_low_stakes_never_lowers_the_confidence_needed():
    items = small_step()
    for vote in items.values():
        vote.confidence = .5
    assert decide(items).verdict == FinalVerdict.NO_CONSENSUS


def test_a_critical_risk_anywhere_ends_the_waiver():
    items = small_step()
    assert low_stakes_approval(list(items.values())) is True
    items[RATIONALIS].critical_risk = True
    assert low_stakes_approval(list(items.values())) is False
    items[RATIONALIS].critical_risk, items[RATIONALIS].validation_errors = False, ["missing confidence"]
    assert low_stakes_approval(list(items.values())) is True  # a failed answer is not a judgement


# ---- what the voters are told ----------------------------------------------------------------------------------

def test_the_prompt_asks_for_low_stakes_and_says_what_it_means():
    prompt = build_node_prompt(DEFAULT_NODES[RATIONALIS], "Put name cards on the meeting-room doors",
                               {"deliberation": {"round": 1, "phase": "assessment", "previous_rounds": []}})
    assert "CRITICAL_RISK: true | false\nLOW_STAKES: true | false" in prompt
    assert "missing figures alone are no reason to ABSTAIN" in prompt
    assert "Keep ABSTAIN for proposals where a wrong decision would be costly or hard to undo" in prompt


def test_the_cautious_voters_doctrine_leaves_room_for_low_stakes():
    assert "LOW_STAKES" in load_monolith_profile(AETERNUM)["risk_bias"]
    assert "LOW_STAKES" in load_monolith_profile(RATIONALIS)["refusal_escalation_behavior"]
