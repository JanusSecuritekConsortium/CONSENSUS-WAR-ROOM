from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, Optional

from core.history import record_result
from core.llm.online import without_earlier_votes
from core.logging import log_decision_trace, log_event
from core.memory.context import build_context_packet
from core.memory.session import upsert_session_record
from core.models import NodeIdentity, TribunalResult
from core.themes import THEMES
from core.verdict_save import save_verdict_safely
from core.voting.decision_points import decision_points
from core.voting.engine import ConsensusEngine
from core.voting.orchestrator import AgentRuntime, VotingOrchestrator
from core.voting.rules import ConsensusRules


DECISION_SOURCE = "decision:"


def look_up_questions(questions: list, memory_context: Optional[Dict[str, Any]] = None,
                      earlier_lookups: Optional[list] = None) -> list[Dict[str, Any]]:
    """Passages from CONSENSUS's own records that may answer the voters' open questions: earlier real votes that
    share their words, and the archived GhostNotes reference library. The personal brief is already in every
    prompt, so it is not searched again; nothing is fetched from the internet.

    Owner, 4 Dec 2026 ("Yes, all of them"): the earlier votes the voters already have (in their memory or from an
    earlier extra round's look-up, `earlier_lookups`) are left out before the best three are taken (proposal 23),
    and an earlier vote's recorded outcome comes first in its passage (proposal 22), so a decision that went badly
    is not repeated for want of the 700 characters the voters read."""
    from core.knowledge.ghostnotes import search as search_ghostnotes
    from core.memory.retrieval import decision_passage, retrieve_relevant_context

    text = " ".join(" ".join(str(ask) for ask in question.get("asks", [])) for question in questions
                    if isinstance(question, dict))[:2000].strip()
    if not text:
        return []
    known = {str(item.get("session_id")) for item in (memory_context or {}).get("items", []) if isinstance(item, dict)}
    for lookup in earlier_lookups or []:
        for passage in (lookup.get("passages", []) if isinstance(lookup, dict) else []):
            source = str(passage.get("source", "")) if isinstance(passage, dict) else ""
            if source.startswith(DECISION_SOURCE):
                known.add(source[len(DECISION_SOURCE):])
    passages = []
    for item in retrieve_relevant_context(text, limit=3, exclude=known).get("items", []):
        if item.get("score") and str(item.get("session_id")) not in known:
            # The memory's own passage, so an earlier approval keeps its conditions here too (10.40.0, proposal 97).
            passages.append({"source": f"{DECISION_SOURCE}{item.get('session_id')}",
                             "text": item.get("text") or decision_passage(item)})
    for match in search_ghostnotes(text, limit=2).get("matches", []):
        passages.append({"source": match.get("source_url") or match.get("local_path") or "ghostnotes",
                         "text": match.get("excerpt", ""), "title": match.get("title", ""),
                         "retrieved_at": match.get("retrieved_at", "")})
    return passages


# What the voters see as memory in a guest deliberation: nothing of the owner's.
GUEST_MEMORY_CONTEXT: Dict[str, Any] = {
    "prior_decisions_used": 0, "items": [],
    "summary": "Guest deliberation: no prior decisions or personal context are used.",
}


class Tribunal:
    def __init__(
        self,
        nodes: Dict[str, NodeIdentity],
        runtime: AgentRuntime,
        rules: Optional[ConsensusRules] = None,
        theme_key: str = "military",
        voice_announcer: Optional[Callable[[TribunalResult], Any]] = None,
    ):
        self.nodes = nodes
        self.runtime = runtime
        self.rules = rules or ConsensusRules()
        self.theme_key = theme_key if theme_key in THEMES else "military"
        self.orchestrator = VotingOrchestrator(nodes, runtime)
        self.consensus_engine = ConsensusEngine(self.rules, self.theme_key)
        self.voice_announcer = voice_announcer

    def deliberate(self, query: str, sequential: bool = False, *, guest: bool = False,
                   ask_owner: Optional[Callable[[list], Optional[str]]] = None,
                   on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
                   source: str = "the command line", proposal_only: bool = False) -> TribunalResult:
        """Deliberate on a proposal; a real vote holds the one-vote-at-a-time lock (core.vote_lock) throughout.

        on_event receives the orchestrator's progress events (round, voter, model); source names who
        started the vote in the message a second vote gets while this one runs. proposal_only: the voters read the
        proposal and nothing else (no earlier votes, references, news or look-ups; 10.15.0).
        """
        backend = getattr(getattr(self.runtime, "config", None), "backend", None)
        if backend is None or backend == "mock":
            return self._deliberate(query, sequential, guest=guest, ask_owner=ask_owner, on_event=on_event,
                                    proposal_only=proposal_only)
        from core import vote_lock
        with vote_lock.hold(source):
            return self._deliberate(query, sequential, guest=guest, ask_owner=ask_owner, on_event=on_event,
                                    proposal_only=proposal_only)

    def _deliberate(self, query: str, sequential: bool = False, *, guest: bool = False,
                    ask_owner: Optional[Callable[[list], Optional[str]]] = None,
                    on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
                    proposal_only: bool = False) -> TribunalResult:
        """Deliberate on a proposal.

        ask_owner receives the voters' open questions before each rerun and returns the owner's answer,
        or None to end the reruns. A guest deliberation never asks the owner.

        guest=True is for questions from another system: no personal vault brief, prior decisions or
        references reach the voters, and nothing is saved to history, session memory or decision traces,
        or announced by voice.
        """
        session_id = uuid.uuid4().hex[:12]
        if guest:
            memory_context = GUEST_MEMORY_CONTEXT.copy()
        elif proposal_only:
            memory_context = build_context_packet(query, proposal_only=True)
        else:
            memory_context = build_context_packet(query)
        bare = guest or proposal_only  # no data packets and no look-ups either
        provider_context = self._provider_context()
        log_event(
            "proposal",
            {
                "session_id": session_id,
                "theme": self.theme_key,
                "sequential": sequential,
                "query": query,
                "prior_decisions_used": memory_context.get("prior_decisions_used", 0),
                "guest": guest,
                "proposal_only": proposal_only,
            },
        )
        started = time.perf_counter()
        # The topic is checked before any voter is asked. A question no topic word matches is deliberated under
        # the general topic (owner, 28 Nov 2026); one that cannot be classified at all (empty, or a taxonomy
        # outside the closed set in the settings) stops here instead of after the whole vote and its reruns.
        if not self.consensus_engine.classify(query).ok:
            result = self.consensus_engine.calculate_result(query, {}, session_id)
            log_event("verdict", {"session_id": session_id, "verdict": result.verdict.value, "confidence": result.confidence,
                                  "review_triggers": result.review_triggers, "terminal_branch": result.terminal_branch,
                                  "elapsed": round(time.perf_counter() - started, 6), "voters_asked": 0})
            return result
        # A guest gets no data packets either: they come from the owner's configured sources (one is a brokerage).
        rules = self.consensus_engine.rules
        # With nobody to ask (a night or command-line vote), the voters' open questions are looked up in
        # CONSENSUS's own records before a rerun (10.6.0). A guest vote keeps its plain reruns.
        extra_rounds = rules.consensus_reruns
        if proposal_only and not guest and ask_owner is None:
            # Proposal 43 of the 5 Dec review (owner's yes, 7 Dec): with only the proposal and nobody to ask, an
            # extra round has no answer and no look-up to add, so it repeated the round (3 more rounds, 9 model
            # calls). Guest votes keep their plain reruns; a proposal-only vote with the owner at hand keeps them too.
            extra_rounds = 0
            log_event("proposal_only_without_reruns", {"session_id": session_id, "reruns": rules.consensus_reruns})
        votes = self.orchestrator.cast_votes(query, session_id, self.theme_key, sequential, memory_context,
                                             include_enrichment=not bare, consensus_check=self.consensus_engine.rerun_check(query),
                                             extra_rounds=extra_rounds,
                                             ask_owner=None if guest else ask_owner, on_event=on_event,
                                             look_up=None if bare or ask_owner is not None else
                                             (lambda questions: look_up_questions(
                                                 questions, memory_context,
                                                 getattr(self.orchestrator, "lookup_answers", None))))
        if getattr(self.orchestrator, "earlier_votes_withheld", False):
            memory_context = without_earlier_votes(memory_context)  # the record says what the voters were given
        result = self.consensus_engine.calculate_result(query, votes, session_id)
        if proposal_only:
            result.review_triggers.append("proposal_only")  # a marker in the record, not a request for review
        self.orchestrator.attach_audit(result)
        if not guest:
            if on_event is not None:
                # Proposal 68 (13 Dec review, owner 14 Dec: "proceed with the proposals"): the last moment a cancel
                # can stop the vote. A background job checks the ticket here and, under its lock, marks it as saving
                # its verdict, so a cancel either stops the save or is refused; never "cancelled" and saved at once.
                on_event({"type": "verdict_saving", "phase": "verdict", "verdict": result.verdict.value})
            self._save_verdict(result)
            self._record_session_memory(result, memory_context, provider_context)
        try:  # best effort: a log that cannot be written must not lose a finished verdict
            log_event(
                "verdict",
                {
                    "session_id": session_id,
                    "verdict": result.verdict.value,
                    "confidence": result.confidence,
                    "review_triggers": result.review_triggers,
                    "terminal_branch": result.terminal_branch,
                    "elapsed": round(time.perf_counter() - started, 6),
                },
            )
        except OSError:
            pass
        if not guest:
            self._announce_verdict(result)
            self._queue_verdict_note(result)
        return result

    def _save_verdict(self, result: TribunalResult) -> None:
        """Save to history and the decision log; a save error never throws away a finished verdict.

        Owner decision (28 Nov 2026): a locked or damaged history file used to turn hours of voting into a
        failed ticket with no verdict. The verdict is now returned, marked as not saved, and the error logged.
        """
        save_verdict_safely(result, (("history", record_result), ("decision log", log_decision_trace)), log=log_event)

    def _queue_verdict_note(self, result: TribunalResult) -> None:
        """ARBITER's spoken verdict as a voice note, in its own process; off unless configured."""
        try:
            from voice.arbiter_verdict_note import queue
            queue(result)
        except Exception as exc:
            log_event("arbiter_verdict_note_queue_failed", {"session_id": result.session_id, "error": str(exc)},
                      level="WARN")

    def _announce_verdict(self, result: TribunalResult) -> None:
        if self.voice_announcer is None:
            return
        try:
            self.voice_announcer(result)
        except Exception as exc:
            log_event(
                "arbiter_verdict_announcement_failed",
                {"session_id": result.session_id, "verdict": result.verdict.value, "error": str(exc)},
                level="WARN",
            )

    def _provider_context(self) -> Dict[str, Any]:
        if not hasattr(self.runtime, "health_check"):
            return {"status": "unknown"}
        try:
            payload = self.runtime.health_check()  # type: ignore[attr-defined]
            provider = payload.get("provider", payload) if isinstance(payload, dict) else {}
            return provider if isinstance(provider, dict) else {}
        except Exception as exc:
            return {"status": "unknown", "error": str(exc)}

    def _record_session_memory(
        self,
        result: TribunalResult,
        memory_context: Dict[str, Any],
        provider_context: Dict[str, Any],
    ) -> None:
        model_mapping = {
            agent_id: vote.model
            for agent_id, vote in result.votes.items()
        }
        record = {
            "session_id": result.session_id,
            "active_theme": result.theme,
            "proposal": result.query,
            "monolith_votes": {
                agent_id: {
                    "vote": vote.vote.value,
                    "confidence": vote.confidence,
                    "evidence_quality": vote.evidence_quality,
                    "critical_risk": vote.critical_risk,
                    "low_stakes": vote.low_stakes,
                    "critical_domain_relevance": vote.critical_domain_relevance,
                    "validation_errors": vote.validation_errors,
                    "reasoning": vote.reasoning,
                    "model": vote.model,
                    "response_time": vote.response_time,
                }
                for agent_id, vote in result.votes.items()
            },
            "arbiter_verdict": result.verdict.value,
            "verdict": result.verdict.value,
            "synthesis_summary": result.reason,
            "decision_points": decision_points(result),
            "deliberation_transcript": result.deliberation_transcript,
            "deliberation_complete": result.deliberation_complete,
            "simulation": result.simulation,
            "terminal_branch": result.terminal_branch,
            "proposal_classification": result.proposal_classification,
            "provider_backend": provider_context.get("active_backend") or provider_context.get("backend"),
            "provider_status": provider_context.get("status"),
            "model_mapping": model_mapping,
            "timestamp": result.timestamp,
            "tags": [],
            "context": {
                "retrieval": memory_context.get("retrieval"),
                "prior_decisions_used": memory_context.get("prior_decisions_used", 0),
                "items": memory_context.get("items", []),
            },
        }
        try:
            upsert_session_record(record)
        except Exception as exc:
            try:
                log_event("session_memory_write_failed", {"session_id": result.session_id, "error": str(exc)},
                          level="WARN")
            except OSError:
                pass
