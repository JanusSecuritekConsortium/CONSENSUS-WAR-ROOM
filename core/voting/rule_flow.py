"""ARBITER's fixed rules as a flow (MAGI idea 8; owner, 2026-12-19: build the "ARBITER rule flow").

`core.voting.engine.VotingEngine.calculate_result` checks a vote in a fixed order and stops at the first rule that
decides; the result records where it stopped as `terminal_branch`. This module turns that recorded branch into the
seven checks, in order, marking which ones the vote passed, the one that decided and the ones never reached. It reads
only the recorded branch; it never recomputes a verdict.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

# The checks in the order the engine makes them: (key, title, what the check asks).
STAGES = (
    ("answers", "ANSWERS", "Every voter gave a valid answer"),
    ("classification", "CLASSIFICATION", "The proposal could be classified"),
    ("quorum", "QUORUM", "Enough voters were confident"),
    ("review", "REVIEW AND RISK", "No voter asked for human review or reported an unresolved critical risk"),
    ("evidence", "EVIDENCE", "The evidence was strong enough"),
    ("majority", "MAJORITY", "The configured majority agreed with enough confidence"),
    ("tie_break", "TIE-BREAK", "The priority voter settled an unresolved vote"),
)

# Each terminal branch of the engine: the check that decided, and what happened there in plain words.
BRANCHES: Dict[str, tuple] = {
    "deliberation_incomplete": ("answers", "A voter's answer failed or a voter was not asked"),
    "classification_failure": ("classification", "The proposal could not be classified"),
    "classification_failure_critical_risk": ("classification", "Classification failed and a critical risk was reported"),
    "classification_failure_review_requested": ("classification", "Classification failed and a voter asked for human review"),
    "explicit_review_requested_below_quorum": ("quorum", "Too few confident voters, and a confident one asked for human review"),
    "confidence_threshold_no_quorum": ("quorum", "Too few voters were confident enough to decide"),
    "explicit_review_requested": ("review", "A voter asked for human review over a critical risk"),
    "domain_critical_risk_review": ("review", "A critical risk in the proposal's own field needs human review"),
    "tie_break_caution": ("review", "Unresolved vote with a critical risk reported"),
    "evidence_audit_no_consensus": ("evidence", "A voter's evidence failed the audit"),
    "evidence_gate_no_consensus": ("evidence", "The evidence was too weak for the majority's verdict"),  # also when a critical field had too little
    "tie_break_no_consensus": ("evidence", "Unresolved vote and too little evidence"),
    "majority": ("majority", "The configured majority agreed"),
    "confidence_threshold_final": ("majority", "The majority was not confident enough"),
    "configured_majority_no_consensus": ("majority", "A simple majority, but not the configured one"),
    "tie_break_priority": ("tie_break", "The priority voter decided the unresolved vote"),
    "tie_break_all_abstain": ("tie_break", "Every voter abstained"),
}

PASSED, DECIDED, NOT_REACHED = "passed", "decided", "not_reached"
# A denying majority never runs REVIEW AND RISK or EVIDENCE (`engine.py`: `if decided != VoteValue.DENY`), and a
# low-stakes approval can have the evidence gate waived (trigger `low_stakes_evidence_gate_waived`). Codex review
# 19 Dec 2026: such checks must not be shown as passed.
SKIPPED, WAIVED = "skipped", "waived"
DENIAL_SKIPS = ("review", "evidence")
DENIAL_NOTE = "A denial skips REVIEW AND RISK and EVIDENCE."
# The tie-break branches are reached only when no majority was found (`engine.py`: `majority_result(...)` is None), so
# MAJORITY must not show as passed there (Codex review 20 Dec 2026). Display only.
NONE_FOUND = "none"
NO_MAJORITY_BRANCHES = ("tie_break_priority", "tie_break_all_abstain")


def rule_flow(branch: Any, verdict: Any = "", triggers: Iterable[Any] = ()) -> Dict[str, Any] | None:
    """The checks for a recorded `terminal_branch`, or None when the record has no known branch (older records).

    `verdict` and `triggers` (the recorded `review_triggers`) are optional; without them the result is as before."""
    found = BRANCHES.get(str(branch or "").strip().lower())
    if found is None:
        return None
    decided, words = found
    branch_key = str(branch).strip().lower()
    denied = branch_key == "majority" and str(verdict or "").strip().upper() == "DENY"
    waived = "low_stakes_evidence_gate_waived" in {str(t).strip().lower() for t in (triggers or ())}
    order = [key for key, _title, _asks in STAGES]
    at = order.index(decided)

    def state(index: int, key: str) -> str:
        if index > at:
            return NOT_REACHED
        if index == at:
            return DECIDED
        if key == "majority" and branch_key in NO_MAJORITY_BRANCHES:
            return NONE_FOUND
        if denied and key in DENIAL_SKIPS:
            return SKIPPED
        if waived and key == "evidence":
            return WAIVED
        return PASSED

    stages: List[Dict[str, str]] = [
        {"key": key, "title": title, "asks": asks, "state": state(index, key)}
        for index, (key, title, asks) in enumerate(STAGES)]
    flow = {"branch": branch_key, "decided": decided, "words": words, "stages": stages}
    if branch_key == "confidence_threshold_final":
        # The record does not say which side the majority took, so the checks a denial skips cannot be marked.
        flow["note"] = DENIAL_NOTE
    return flow
