from __future__ import annotations

from collections import Counter
from statistics import mean
from typing import Dict, List

from core.models import NOT_ASKED, FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting.classifier import ClassificationResult, assign_critical_domain_relevance, classify_with_fallback
from core.voting.rules import (
    ConsensusRules,
    average_confidence,
    confidence_qualified_votes,
    consensus_confidence,
    low_stakes_approval,
    majority_result,
    majority_threshold,
    priority_ordered_votes,
    summarize_reason,
)


class ConsensusEngine:
    def __init__(self, rules: ConsensusRules, theme_key: str) -> None:
        self.rules = rules
        self.theme_key = theme_key

    def classify(self, query: str) -> ClassificationResult:
        """The proposal's topic; a question no topic word matches gets the general topic (owner, 28 Nov 2026)."""
        return classify_with_fallback(
            query,
            taxonomy=self.rules.proposal_taxonomy,
            confidence_threshold=self.rules.classification_confidence_threshold,
        )

    def rerun_check(self, query: str):
        """The test that ends reruns: a confident majority that ARBITER would also accept.

        A majority can still end NO_CONSENSUS (weak combined confidence, stale or contradicted evidence).
        Those are what another round with the owner's answer can repair, so they rerun instead of stopping.
        A failed round still stops: rerunning cannot repair it.

        10.1.0 (owner-approved, Codex review 2026-11-28, proposal 2): a split vote is put to ARBITER too. When
        ARBITER would already answer ESCALATE (a voter asks for human review over a critical risk) or CAUTION
        (an unresolved split with a critical risk), the vote stops at once instead of rerunning up to three
        times first: those are the vital matters that go to the owner. Any other split still reruns.
        """
        def settled(votes: Dict[str, Vote]) -> bool:
            if not votes or any(vote.validation_errors for vote in votes.values()):
                return True
            verdict = self.calculate_result(query, votes, "rerun_check").verdict
            if not self.rules.consensus_reached(votes):
                return verdict in (FinalVerdict.ESCALATE, FinalVerdict.CAUTION)
            return verdict != FinalVerdict.NO_CONSENSUS
        return settled

    def calculate_result(self, query: str, votes: Dict[str, Vote], session_id: str) -> TribunalResult:
        review_triggers: List[str] = []
        voting_votes = list(votes.values())
        distribution = Counter(v.vote.value for v in voting_votes)
        not_asked = [vote.node_key for vote in voting_votes if NOT_ASKED in vote.validation_errors]
        failed_agents = [vote.node_key for vote in voting_votes
                         if vote.validation_errors and vote.node_key not in not_asked]
        if failed_agents or not_asked:
            causes = "; ".join(f"{vote.node_key}: {' '.join(str(vote.reasoning or 'invalid response').split())[:220]}"
                               for vote in voting_votes if vote.node_key in failed_agents)
            reason = ("Deliberation incomplete: failed or malformed model responses from " + ", ".join(failed_agents)
                      + (f" ({causes})" if causes else "") + ".")
            if not_asked:
                reason += " Not asked after that failure: " + ", ".join(not_asked) + "."
            return self._terminal_result(
                query, FinalVerdict.NO_CONSENSUS, reason + " No normal verdict was issued.",
                votes, distribution, ["deliberation_incomplete", *[f"vote_validation_failed:{key}" for key in failed_agents],
                                      *[f"voter_not_asked:{key}" for key in not_asked]],
                session_id, "deliberation_incomplete", {}, quorum_met=False,
            )
        for vote in voting_votes:
            if vote.validation_errors:
                review_triggers.append(f"vote_validation_failed:{vote.node_key}")
            elif vote.confidence < self.rules.minimum_confidence:
                review_triggers.append(f"confidence_below_threshold:{vote.node_key}")

        # Owner rule (17 Nov 2026): a question gets an answer. A review request stops the tribunal
        # only when the same voter also reports a critical risk; otherwise it is noted and the vote decides.
        requested_reviews = [vote.node_key for vote in voting_votes if vote.review_required and vote.critical_risk]
        review_triggers.extend(f"review_requested:{key}" for key in requested_reviews)
        review_triggers.extend(f"review_noted:{vote.node_key}" for vote in voting_votes
                               if vote.review_required and vote.node_key not in requested_reviews)
        classification_result = self.classify(query)

        if not classification_result.ok:
            has_critical_risk = any(v.critical_risk for v in voting_votes)
            branch = "classification_failure_review_requested" if requested_reviews else ("classification_failure_critical_risk" if has_critical_risk else "classification_failure")
            review_triggers.append(branch)
            review_reason = " | ".join(f"{vote.node_key}: {vote.review_reason}" for vote in voting_votes if vote.node_key in requested_reviews)
            return TribunalResult(
                query=query,
                verdict=FinalVerdict.ESCALATE if has_critical_risk or requested_reviews else FinalVerdict.NO_CONSENSUS,
                confidence=average_confidence(voting_votes),
                reason=f"Proposal classification failed: {classification_result.failure_reason}." + (f" Human review requested: {review_reason}." if review_reason else ""),
                votes=votes,
                vote_distribution=dict(distribution),
                quorum_met=True,
                review_triggers=review_triggers,
                session_id=session_id,
                theme=self.theme_key,
                terminal_branch=branch,
                proposal_classification={"status": "FAILED", "reason": classification_result.failure_reason},
            )

        classification = classification_result.classification
        classification_payload = classification.to_dict() if classification else {}
        if classification and classification.fallback_reason:
            review_triggers.append(f"classification_fallback:{classification.fallback_reason}")
        assign_critical_domain_relevance(
            voting_votes,
            classification.proposal_classes if classification else (),
            self.rules.monolith_domain_map,
        )
        critical_agents = [vote.node_key for vote in voting_votes if vote.critical_risk and vote.critical_domain_relevance]
        review_triggers.extend(f"critical_risk_reported:{key}" for key in critical_agents)

        qualified_votes = confidence_qualified_votes(voting_votes, self.rules.minimum_confidence)
        confident_reviews = [vote.node_key for vote in qualified_votes if vote.node_key in requested_reviews]
        if len(qualified_votes) < self.rules.quorum and confident_reviews:
            # Owner, 4 Dec 2026 ("Yes, all of them", proposal 36 of the 3 Dec review): a confident voter asking for
            # human review over a critical risk went unheard when the others were not confident enough; the vote
            # stopped at "quorum not met", reran and could end NO_CONSENSUS instead of reaching the owner.
            branch = "explicit_review_requested_below_quorum"
            review_triggers.extend(["quorum_not_met_after_confidence_filter", branch])
            reasons = [f"{vote.node_key}: {vote.review_reason or '; '.join(vote.risks) or vote.reasoning}"
                       for vote in voting_votes if vote.node_key in confident_reviews]
            return self._terminal_result(
                query, FinalVerdict.ESCALATE,
                "Human review required: a confident voter reports a critical risk, and too few voters were "
                f"confident to decide ({len(qualified_votes)}/{self.rules.quorum}). " + " | ".join(reasons),
                votes, distribution, review_triggers, session_id, branch, classification_payload, quorum_met=False,
            )
        if len(qualified_votes) < self.rules.quorum:
            review_triggers.append("quorum_not_met_after_confidence_filter")
            return self._terminal_result(
                query,
                FinalVerdict.NO_CONSENSUS,
                (
                    "NO_CONSENSUS: qualified vote quorum was not met after confidence "
                    f"threshold enforcement ({len(qualified_votes)}/{self.rules.quorum})."
                ),
                votes,
                distribution,
                review_triggers,
                session_id,
                "confidence_threshold_no_quorum",
                classification_payload,
                quorum_met=False,
            )

        decided = majority_result(qualified_votes, self.rules.majority)
        # A denial remains a denial. Approval (including a priority tie-break)
        # must first clear explicit review requests, relevant risks and evidence.
        if decided != VoteValue.DENY:
            if requested_reviews or (self.rules.high_risk_review and critical_agents):
                branch = "explicit_review_requested" if requested_reviews else "domain_critical_risk_review"
                review_triggers.append(branch)
                reasons = [f"{vote.node_key}: {vote.review_reason or '; '.join(vote.risks) or vote.reasoning}"
                           for vote in voting_votes if vote.node_key in requested_reviews or (vote.critical_risk and vote.critical_domain_relevance)]
                return self._terminal_result(
                    query, FinalVerdict.ESCALATE,
                    "Human review required before approval. " + " | ".join(reasons),
                    votes, distribution, review_triggers, session_id, branch, classification_payload,
                )
            if critical_agents:
                review_triggers.append("domain_critical_risk_review_disabled")
            if decided is None and any(vote.critical_risk for vote in voting_votes):
                review_triggers.append("unresolved_critical_risk")
                return self._terminal_result(
                    query, FinalVerdict.CAUTION, "UNRESOLVED tribunal with critical risk reported.",
                    votes, distribution, review_triggers, session_id, "tie_break_caution", classification_payload,
                )
            evidence_blockers = [vote.node_key for vote in voting_votes if any(
                audit.get("support") == "contradicts" or audit.get("freshness") in {"stale", "unknown"}
                for audit in vote.evidence_audit)]
            if evidence_blockers:
                return self._terminal_result(
                    query, FinalVerdict.NO_CONSENSUS,
                    "Approval withheld: cited evidence is contradicted by a supplied review or lacks required freshness. Obtain current supporting passages and reassess.",
                    votes, distribution, [*review_triggers, *[f"evidence_audit_blocked:{key}" for key in evidence_blockers]],
                    session_id, "evidence_audit_no_consensus", classification_payload,
                )
            mean_evidence = mean(vote.evidence_quality for vote in qualified_votes) if qualified_votes else 0.0
            domain_critical_starved = any(
                vote.critical_domain_relevance and vote.evidence_quality < self.rules.evidence_threshold
                for vote in voting_votes
            )
            evidence_short = mean_evidence < self.rules.evidence_threshold or domain_critical_starved
            if evidence_short and decided == VoteValue.APPROVE and low_stakes_approval(voting_votes):
                review_triggers.append("low_stakes_evidence_gate_waived")
            elif evidence_short:
                review_triggers.append("insufficient_evidence")
                if domain_critical_starved:
                    review_triggers.append("domain_critical_evidence_starved")
                return self._terminal_result(
                    query, FinalVerdict.NO_CONSENSUS,
                    "Approval withheld: insufficient evidence quality.", votes, distribution,
                    review_triggers, session_id,
                    "evidence_gate_no_consensus" if decided else "tie_break_no_consensus", classification_payload,
                )
        if decided is not None:
            verdict = FinalVerdict.APPROVE if decided == VoteValue.APPROVE else FinalVerdict.DENY
            matching_count = sum(1 for vote in qualified_votes if vote.vote == decided)
            final_confidence = consensus_confidence(decided, qualified_votes)
            if final_confidence < self.rules.minimum_confidence:
                review_triggers.append("final_confidence_below_threshold")
                return self._terminal_result(
                    query,
                    FinalVerdict.NO_CONSENSUS,
                    (
                        "NO_CONSENSUS: majority confidence fell below the configured "
                        f"threshold ({final_confidence:.2f}/{self.rules.minimum_confidence:.2f})."
                    ),
                    votes,
                    distribution,
                    review_triggers,
                    session_id,
                    "confidence_threshold_final",
                    classification_payload,
                )
            return TribunalResult(
                query=query,
                verdict=verdict,
                confidence=final_confidence,
                reason=summarize_reason(decided, matching_count, votes, review_triggers),
                votes=votes,
                vote_distribution=dict(distribution),
                quorum_met=True,
                review_triggers=review_triggers,
                session_id=session_id,
                theme=self.theme_key,
                terminal_branch="majority",
                proposal_classification=classification_payload,
            )

        stricter = int(self.rules.majority or 0) > majority_threshold(len(voting_votes))
        if majority_result(qualified_votes) is not None or (
                stricter and any(vote.vote in {VoteValue.APPROVE, VoteValue.DENY} for vote in qualified_votes)):
            # A simple majority exists but not the configured one (for example unanimity): the priority
            # tie-break must not override the owner's stricter rule. With a stricter rule a split with no simple
            # majority (APPROVE, DENY, ABSTAIN) ends here too (Codex review 30 Nov, approved 1 Dec 2026).
            review_triggers.append("configured_majority_not_met")
            return self._terminal_result(
                query, FinalVerdict.NO_CONSENSUS,
                f"NO_CONSENSUS: the configured majority of {self.rules.majority} matching votes was not reached.",
                votes, distribution, review_triggers, session_id, "configured_majority_no_consensus",
                classification_payload,
            )

        for vote in priority_ordered_votes(qualified_votes, self.rules.tie_break_priority):
            if vote.vote in {VoteValue.APPROVE, VoteValue.DENY}:
                verdict = FinalVerdict.APPROVE if vote.vote == VoteValue.APPROVE else FinalVerdict.DENY
                review_triggers.append(f"priority_tie_break:{vote.node_key}")
                return self._terminal_result(
                    query,
                    verdict,
                    f"UNRESOLVED tribunal resolved by priority monolith {vote.node_key}.",
                    votes,
                    distribution,
                    review_triggers,
                    session_id,
                    "tie_break_priority",
                    classification_payload,
                )

        review_triggers.append("all_abstain")
        return self._terminal_result(
            query,
            FinalVerdict.NO_CONSENSUS,
            "All voting monoliths abstained.",
            votes,
            distribution,
            review_triggers,
            session_id,
            "tie_break_all_abstain",
            classification_payload,
        )

    def _terminal_result(
        self,
        query: str,
        verdict: FinalVerdict,
        reason: str,
        votes: Dict[str, Vote],
        distribution: Counter,
        review_triggers: List[str],
        session_id: str,
        branch: str,
        classification_payload: Dict[str, object],
        quorum_met: bool = True,
    ) -> TribunalResult:
        return TribunalResult(
            query=query,
            verdict=verdict,
            confidence=average_confidence(votes.values()),
            reason=reason,
            votes=votes,
            vote_distribution=dict(distribution),
            quorum_met=quorum_met,
            review_triggers=review_triggers,
            session_id=session_id,
            theme=self.theme_key,
            terminal_branch=branch,
            proposal_classification=classification_payload,
        )
