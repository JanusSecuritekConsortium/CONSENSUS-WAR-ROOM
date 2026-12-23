from __future__ import annotations

from typing import Any, Dict, List

from core.memory.retrieval import retrieve_relevant_context
from core.knowledge.second_brain import shared_brain_context
from core.knowledge.ghostnotes import search as search_ghostnotes
from core.voting.relevance import materially_related

REFERENCE_CANDIDATES = 8  # searched in the GhostNotes archive; only those about the proposal are kept
REFERENCES_KEPT = 3
PROPOSAL_ONLY_SUMMARY = "Proposal only: no earlier votes, references, news or personal brief are used."


def proposal_only_context() -> Dict[str, Any]:
    """The context of a proposal-only vote (10.15.0, owner, 4 Dec 2026): the voters read the proposal and nothing else."""
    return {"prior_decisions_used": 0, "items": [], "summary": PROPOSAL_ONLY_SUMMARY, "proposal_only": True}


def _reference_search(query: str) -> tuple[Dict[str, Any] | None, int]:
    """The GhostNotes references about the proposal (or None) and how many searched ones were left out."""
    references = search_ghostnotes(query[:2000], limit=REFERENCE_CANDIDATES)
    matches = list(references.get("matches") or [])
    material = [match for match in matches if materially_related(match, query)]
    left_out = len(matches) - len(material)
    if not material:
        return None, left_out
    return {**references, "matches": material[:REFERENCES_KEPT], "left_out": left_out}, left_out


def material_references(query: str) -> Dict[str, Any] | None:
    """GhostNotes references about the proposal (core.voting.relevance.materially_related), or None.

    Before 10.15.0 the three best matches were given whatever they were; a question about a booking app got an
    intelligence manual. More are searched now and only the material ones kept; `left_out` counts the others."""
    return _reference_search(query)[0]


def build_context_packet(query: str, tags: List[str] | None = None, limit: int = 3, *,
                         proposal_only: bool = False) -> Dict[str, Any]:
    if proposal_only:
        return proposal_only_context()
    packet = retrieve_relevant_context(query, tags=tags, limit=limit, related_only=True)
    packet["second_brain"] = shared_brain_context()
    if isinstance(query, str) and query.strip():
        references, left_out = _reference_search(query)
        if references:
            packet["external_reference_context"] = references
        if left_out:
            # For the saved report and the cable (10.17.0), also when none was kept; the prompt leaves the counts
            # out (core.prompting.assembler._without_counts).
            packet["left_out"] = {"references": left_out}
    return packet


def context_status(packet: Dict[str, Any] | None) -> str:
    if packet and int(packet.get("prior_decisions_used", 0) or 0) > 0:
        return "ACTIVE"
    return "NONE"
