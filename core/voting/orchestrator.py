from __future__ import annotations

from copy import deepcopy
import time
from typing import Any, Callable, Dict, Optional, Protocol

from config.version import SYSTEM_VERSION
from config.names import AETERNUM, BELLATOR, TRIBUNAL_AGENT_IDS
from core.data_sources.enrichment import build_aeternum_data_enrichment
from core.intelligence.bellator_context_builder import ANTI_FABRICATION_INSTRUCTION, build_bellator_context_packet
from core.llm.prompts import build_node_prompt
from core.prompting.fit import fit_prompt
from core.llm import online as online_models
from core.llm.generation import SubmissionCancelled
from core.logging import log_error, log_event
from core.models import NOT_ASKED, NodeIdentity, Vote, VoteValue
from core.voting.parser import KEEP_WITHOUT_BAD_PEER_RESPONSES, parse_vote
from core.voting.arguments import DECISION_SOURCE, evidence_source_ids
from core.voting.evidence import collection_members, supplied_passages
from core.voting.relevance import LEFT_OUT_LOGGED, about_the_proposal, left_out_record


DELIBERATION_PHASES = ("assessment", "critique", "revision")
MAX_OWNER_ANSWER_CHARS = 4000
MAX_QUESTION_CHARS = 600  # of each question shown; longer ones end with "..."
MAX_QUESTIONS_PER_VOTER = 3
MAX_LOOKUP_PASSAGES = 4
MAX_LOOKUP_CHARS = 700


def _words(text: Any) -> str:
    return " ".join(str(text or "").split())


def _is_earlier_vote(passage: Any) -> bool:
    return isinstance(passage, dict) and str(passage.get("source") or "").startswith(DECISION_SOURCE)


def new_passages(found: list, query: str, context: Dict[str, Any],
                 unrelated: Optional[list] = None) -> list[Dict[str, Any]]:
    """Passages from a look-up that the voters do not have yet and that are about the proposal (10.8.2), bounded
    for the context window. A short record of each unrelated passage (source, title, shared key words; 10.9.1) is
    added to `unrelated` when it is given.

    Owner, 4 Dec 2026 ("Yes, all of them"): the passage is cut to what the voters will read before it is checked
    against the proposal (proposal 28), so it cannot pass on words they never see; and a passage from a source the
    voters already have counts as known when one text contains the other (proposal 24): the 700-character copy of
    an archived article never equalled the 1,200-character one they had, so an extra round ran on it."""
    supplied: Dict[str, list[str]] = {}
    for record in supplied_passages(query, context):
        supplied.setdefault(record["source"], []).append(_words(record["text"]))
    fresh: list[Dict[str, Any]] = []
    for item in found or []:
        if not isinstance(item, dict) or not isinstance(item.get("source"), str) or not _words(item.get("text")):
            continue
        passage = {**item, "text": _words(item["text"])[:MAX_LOOKUP_CHARS]}
        if not about_the_proposal(passage, query):
            if unrelated is not None:
                unrelated.append(left_out_record(passage, query))
            continue
        known = supplied.get(passage["source"], [])
        if any(passage["text"] in text or text in passage["text"] for text in known if text) \
                or any(p["source"] == passage["source"] for p in fresh):
            continue
        fresh.append(passage)
    return fresh[:MAX_LOOKUP_PASSAGES]


def supplied_by_source(context: Dict[str, Any]) -> Dict[str, list]:
    """The sources this prompt gave a voter, each with its passages (empty for a source without text)."""
    records = [record for record in context.get("evidence_passages", []) or []
               if isinstance(record, dict) and record.get("kind") == "reference"]
    supplied: Dict[str, list] = {}
    for source in context.get("evidence_source_ids") or evidence_source_ids(context):
        if source == "proposal":
            continue
        own = [deepcopy(record) for record in records if record.get("source") == source]
        if not own:
            # A publisher's or collection's name ("Reuters", the GhostNotes label) stands for its articles' passages
            # (proposal 59, owner 13 Dec 2026: "Don't ask me unless it's very major"): kept for a trimmed round
            # without them, citing the name needed no quote and no age check, the hole proposal 34 closed.
            members = collection_members(source, context)
            own = [deepcopy(record) for record in records if record.get("source") in members]
        supplied[source] = own
    return supplied


def carry_earlier_sources(context: Dict[str, Any], earlier: Dict[str, list]) -> list[str]:
    """Keep the sources a voter was given in an earlier round citable when this round's prompt had to leave them out
    (proposal 56, owner: "The first six", 11 Dec 2026). In the night votes of 10 and 11 Dec RATIONALIS's round-2
    prompt was trimmed to fit, dropping the earlier votes it had been given in round 1; it cited one again, was
    refused twice and so was its backup, and the vote stopped after round 1. A quote is still checked against the
    passage the voter was given; a passage shortened since then keeps the fuller text the voter saw too. Changes the
    context in place; returns the sources no longer in the prompt that stay citable."""
    current = set(context.get("evidence_source_ids") or evidence_source_ids(context))
    passages = context.setdefault("evidence_passages", [])
    members = {source: collection_members(source, context) for source in earlier if source in current}
    kept, without_text, added = [], [], False
    for source, records in earlier.items():
        for record in records:
            if record not in passages:
                passages.append(deepcopy(record))
                added = True
        # A name still in the prompt whose earlier passages were trimmed out of it ("S2 Underground GhostNotes" with an
        # empty list) is tied to them again, or citing it needed no quote (night vote of 30 Dec 2026).
        lost_passages = source in current and any(
            record.get("source") not in {source, *members[source]} for record in records)
        if source not in current or lost_passages:
            if source not in current:
                kept.append(source)
            if not records:
                without_text.append({"source": source})
            elif all(record.get("source") != source for record in records):
                # A name kept with its members' passages (proposal 59): listed with them, so a citation of the name
                # is checked against them (core.voting.evidence.collection_members).
                without_text.append({"source": source, "passages": [
                    {key: record[key] for key in ("source", "text", "published_at", "max_age_days", "page")
                     if key in record} for record in records]})
    if without_text:
        known = context.setdefault("earlier_round_sources", [])
        known.extend(item for item in without_text if item not in known)
    if kept or added or without_text:
        context["evidence_source_ids"] = evidence_source_ids(context)
    return sorted(kept)


def peer_cited_sources(transcript: list, agent_id: str, given: Dict[str, Dict[str, list]]) -> Dict[str, list]:
    """The sources the other voters cited in completed turns, with the passages they were given (proposal 62, owner
    13 Dec 2026: "Don't ask me unless it's very major"). In night vote 745bca848105 BELLATOR's prompt never held the
    earlier votes, but the peer claims it had to answer cited `decision:ad6a6b90961b`; it cited that vote too, was
    refused "argument evidence source not supplied" on its model, its correction and its backup, and the vote stopped.
    A source a peer cited counts as supplied to this voter, and its quote is checked against the peer's passage."""
    cited: Dict[str, list] = {}
    for entry in transcript:
        if not isinstance(entry, dict) or entry.get("agent_id") == agent_id or entry.get("validation_errors"):
            continue
        peer_given = given.get(str(entry.get("agent_id")), {})
        for item in ((entry.get("argument") or {}).get("evidence") or []):
            source = item.get("source") if isinstance(item, dict) else None
            if isinstance(source, str) and source in peer_given and source not in cited:
                cited[source] = deepcopy(peer_given[source])
    return cited


SHORTENED = " [shortened to fit]"  # how core.prompting.fit ends a text it cut


def peer_passages_to_show(cited: Dict[str, list], query: str, context: Dict[str, Any]) -> list[Dict[str, Any]]:
    """The passages the other voters cited, for this voter's prompt (28 Dec 2026 review). They were citable, but the
    voter never got to read them, so it had nothing to quote and was refused for the missing quote.

    A passage the voter has too is listed as well: its own copy may be trimmed away, and evidence_passages prints an
    equal text once. A cut copy of a text the voter has in full is left out."""
    own: Dict[str, list[str]] = {}
    for record in supplied_passages(query, context):
        own.setdefault(record["source"], []).append(record["text"])
    shown: list[Dict[str, Any]] = []
    for records in cited.values():
        for record in records:
            text = str(record.get("text") or "")
            cut = any(text != full and text.removesuffix(SHORTENED) in full for full in own.get(record.get("source"), []))
            if text.strip() and not cut and record not in shown:
                shown.append(deepcopy(record))
    return shown


def owner_questions(votes: Dict[str, Vote]) -> list[Dict[str, Any]]:
    """What each undecided voter says would settle its vote: its change condition and conditions.

    Abstainers are asked first; when nobody abstained (a split or low-confidence vote) every voter is."""
    undecided = [vote for vote in votes.values() if vote.vote == VoteValue.ABSTAIN] or list(votes.values())
    questions = []
    for vote in undecided:
        asks: list[str] = []
        known: set[str] = set()  # whole texts: two long questions with the same beginning stay two (26 Dec review)
        for text in [(vote.argument or {}).get("change_condition", ""), *vote.conditions]:
            text = " ".join(str(text or "").split())
            if text and text.lower() not in known:
                known.add(text.lower())
                asks.append(text if len(text) <= MAX_QUESTION_CHARS else text[:MAX_QUESTION_CHARS - 3].rstrip() + "...")
        if asks:
            questions.append({"agent": vote.node_key, "vote": vote.vote.value, "asks": asks[:MAX_QUESTIONS_PER_VOTER]})
    return questions


def round_order(agents, number):
    """Speaking order for round `number` (1-based): forward on odd rounds, reversed on even ones.

    Voters only see earlier rounds, so the order inside a round changes no argument. Alternating it lets each
    round start with the model the previous round ended on, which is still loaded; on a local PC every
    reload of a 24-34B model costs minutes."""
    return tuple(agents) if number % 2 else tuple(reversed(tuple(agents)))


class AgentRuntime(Protocol):
    def send_to_agent(self, agent_id: str, prompt: str, context: Optional[Dict[str, Any]] = None) -> str:
        ...


class VotingOrchestrator:
    """Three round barriers: no agent sees an unfinished round's responses."""

    def __init__(self, nodes: Dict[str, NodeIdentity], runtime: AgentRuntime) -> None:
        self.nodes = nodes
        self.runtime = runtime
        self.transcript: list[Dict[str, Any]] = []
        self.complete = False
        self.owner_answers: list[Dict[str, Any]] = []
        self.lookup_answers: list[Dict[str, Any]] = []
        self.news_read: Dict[str, Dict[str, int]] = {}  # 10.50.0: each voter's news found and read
        self.left_out: Dict[str, int] = {}  # 10.17.0: unrelated references and news kept from the voters
        self.earlier_votes_withheld = False  # 10.40.0: an online voter took part, so nobody was given earlier votes
        self.simulation = getattr(getattr(runtime, "config", None), "backend", None) == "mock"

    def cast_votes(
        self, query: str, session_id: str, theme_key: str, sequential: bool = False,
        memory_context: Optional[Dict[str, Any]] = None,
        on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
        *, assessment_only: bool = False, agent_ids: Optional[tuple[str, ...]] = None,
        include_enrichment: bool = True,
        consensus_check: Optional[Callable[[Dict[str, Vote]], bool]] = None, extra_rounds: int = 0,
        ask_owner: Optional[Callable[[list], Optional[str]]] = None,
        look_up: Optional[Callable[[list], list]] = None,
    ) -> Dict[str, Vote]:
        """Run the rounds. With `consensus_check`, a completed deliberation without consensus gets up to
        `extra_rounds` further revision rounds (owner rule: uncertain voters abstain and the vote reruns).
        With `ask_owner`, each rerun first sends the voters' open questions to the owner; the answer becomes
        citable evidence (owner_answers, source owner_answer_N), and no answer ends the reruns.
        Without it, `look_up` searches CONSENSUS's own records for those questions; new passages become citable
        evidence (lookup_answers), and when nothing new is found the reruns end."""
        # Kept for API compatibility. All submissions now use the same round barriers.
        self.transcript = []
        self.complete = False
        agents = TRIBUNAL_AGENT_IDS if agent_ids is None else agent_ids
        if not agents or len(set(agents)) != len(agents) or any(agent not in TRIBUNAL_AGENT_IDS or agent not in self.nodes for agent in agents):
            raise ValueError("Expected distinct configured tribunal agent IDs")
        if not assessment_only and tuple(agents) != tuple(TRIBUNAL_AGENT_IDS):
            raise ValueError("Full deliberation requires all tribunal agents")
        phases = DELIBERATION_PHASES[:1] if assessment_only else DELIBERATION_PHASES
        base_context = {
            "session_id": session_id, "theme": theme_key,
            "memory_context": memory_context or {"prior_decisions_used": 0, "items": [], "summary": "No prior decisions retrieved."},
            "require_real_model": not self.simulation,
            "require_traceable_argument": True,
        }
        # Local turns can repeat private facts in peer responses sent in later rounds, so one online voter is enough
        # to keep the personal brief and the earlier votes (10.40.0, proposal 90) from all of them.
        keep_private = not self.simulation and not online_models.share_personal_context()
        withhold = keep_private and any(online_models.routes_for(agent) for agent in agents)
        self.earlier_votes_withheld = withhold and bool(base_context["memory_context"].get("items"))
        if withhold:
            base_context["memory_context"] = deepcopy(base_context["memory_context"])
            online_models.strip_personal_context(base_context)
            if self.earlier_votes_withheld:
                log_event("earlier_votes_withheld", {"session_id": session_id, "reason": "online_voter"})
        elif keep_private and ("second_brain" in base_context["memory_context"]
                               or base_context["memory_context"].get("items")
                               or base_context["memory_context"].get("track_record")):
            # A route enabled mid-run must not receive turns that used the private brief or the earlier votes.
            base_context["local_only"] = True
        packets = {
            BELLATOR: {"bellator_context_packet": self._build_bellator_context_packet(query)},
            AETERNUM: {"aeternum_data_packet": build_aeternum_data_enrichment(query, live=False)},
        } if include_enrichment else {}
        self.left_out = self._left_out(base_context["memory_context"], packets)
        votes: Dict[str, Vote] = {}
        previous_rounds: list[Dict[str, Any]] = []
        self.owner_answers = []
        self.lookup_answers = []
        self.news_read = {}
        given: Dict[str, Dict[str, list]] = {}  # each voter's sources from earlier rounds (proposal 56)

        def schedule():
            yield from phases
            if assessment_only or consensus_check is None:
                return
            for _ in range(max(0, extra_rounds)):
                if consensus_check(votes):
                    return
                if (ask_owner is not None or look_up is not None) and not owner_questions(votes):
                    # Owner, 4 Dec 2026 ("Yes, all of them", proposal 26): when no voter says what would change its
                    # mind there is nothing to ask or look up, and the rerun ran blind, repeating the round.
                    log_event("rerun_without_questions", {"session_id": session_id, "voters": len(votes)})
                    return
                if ask_owner is not None:
                    # Owner rule (17 Nov 2026): a rerun without new information repeats the round (test vote 6),
                    # so the voters' open questions go to the owner first; no answer ends the reruns.
                    questions = owner_questions(votes)
                    answer = str(ask_owner(questions) or "").strip() if questions else ""  # lines kept (proposal 78)
                    if questions and not answer:
                        log_event("owner_questions_unanswered", {"session_id": session_id, "questions": len(questions)})
                        return
                    if answer:
                        self.owner_answers.append({
                            "source": f"owner_answer_{len(self.owner_answers) + 1}", "text": answer[:MAX_OWNER_ANSWER_CHARS],
                            "after_round": len(previous_rounds), "questions": deepcopy(questions)})
                        base_context["owner_answers"] = deepcopy(self.owner_answers)
                        log_event("owner_answered", {"session_id": session_id, "questions": len(questions),
                                                     "answer_chars": len(answer)})
                elif look_up is not None:
                    # Owner, 1 Dec 2026 ("Do all of them"): with nobody to ask (a night or command-line vote) a rerun
                    # was blind; in the test vote of 1 Dec three reruns took two hours and changed nothing. The voters'
                    # open questions are looked up in CONSENSUS's own records first. Nobody is told what to assume:
                    # an uncertain voter may still abstain (owner rule, 17 Nov 2026). Nothing new ends the reruns.
                    questions = owner_questions(votes)
                    if questions:
                        unrelated: list = []
                        try:
                            looked_up = look_up(questions)
                            if withhold:  # the archive's passages are public; an earlier vote is the owner's own
                                looked_up = [item for item in looked_up or [] if not _is_earlier_vote(item)]
                            found = new_passages(looked_up, query, base_context, unrelated)
                        except Exception as exc:
                            log_error("rerun_lookup_error", exc, {"session_id": session_id})
                            found = []
                        # 10.9.1 (Gemini's idea 4): the log names what was left out, so the rule can be checked.
                        left_out = unrelated[:LEFT_OUT_LOGGED]
                        if not found:
                            log_event("rerun_without_new_information", {"session_id": session_id,
                                                                        "questions": len(questions),
                                                                        "unrelated": len(unrelated),
                                                                        "left_out": left_out})
                            return
                        if keep_private and any(_is_earlier_vote(item) for item in found):
                            base_context["local_only"] = True  # as above, for an earlier vote found on the way
                        self.lookup_answers.append({"after_round": len(previous_rounds), "questions": deepcopy(questions),
                                                    "passages": found})
                        base_context["lookup_answers"] = deepcopy(self.lookup_answers)
                        log_event("rerun_lookup", {"session_id": session_id, "questions": len(questions),
                                                   "passages": len(found), "unrelated": len(unrelated),
                                                   "left_out": left_out})
                yield "revision"

        for number, phase in enumerate(schedule(), 1):
            rerun = max(0, number - len(phases))
            if rerun:
                log_event("consensus_rerun", {"session_id": session_id, "round": number, "rerun": rerun})
            self._emit(on_event, {"type": "round_started", "round": number, "phase": phase, "rerun": rerun})
            round_votes: Dict[str, Vote] = {}
            for agent_id in round_order(agents, number):
                control = getattr(self.runtime, "generation_control", None)
                if control:
                    control.check()
                node = self.nodes[agent_id]
                failed_first = next((key for key, earlier in round_votes.items() if earlier.validation_errors), "")
                if failed_first:
                    # The round cannot count once a voter has failed; on local models each further call costs minutes.
                    round_votes[agent_id] = Vote(
                        node_key=agent_id, role=node.role, vote=VoteValue.ABSTAIN, confidence=0.0,
                        reasoning=f"Not asked: {failed_first} failed first in {phase}, so the round stopped.",
                        validation_errors=[NOT_ASKED], model=node.model, response_time=0.0, raw_response="",
                        backend="not-asked",
                    )
                    self.transcript.append({"round": number, "phase": phase, "agent_id": agent_id, "status": "not_asked",
                                            "model": node.model, "requested_model": node.model, "backend": "not-asked",
                                            "vote": VoteValue.ABSTAIN.value, "confidence": 0.0,
                                            "reasoning": round_votes[agent_id].reasoning,
                                            "validation_errors": [NOT_ASKED], "raw_response": "", "response_time": 0.0,
                                            "model_fallback": False, "model_fallback_reason": "", "model_attempts": []})
                    log_event("deliberation_turn_skipped", {"session_id": session_id, "round": number, "phase": phase,
                                                            "agent_id": agent_id, "failed_first": failed_first})
                    self._emit(on_event, {"type": "agent_skipped", "round": number, "phase": phase,
                                          "agent_id": agent_id, "failed_first": failed_first})
                    continue
                runtime_context = deepcopy(base_context)
                runtime_context.update(deepcopy(packets.get(agent_id, {})))
                runtime_context.update({
                    "model": node.model, "temperature": node.temperature, "max_output_tokens": node.max_output_tokens,
                    "sampling": node.sampling(),
                    "system_prompt": node.prompt,
                    "deliberation": {"round": number, "phase": phase, "total_rounds": max(len(phases), number), "rerun": rerun,
                                     "previous_rounds": deepcopy(previous_rounds)},
                })
                # Completed rounds only: no voter may see, or cite, what another one cited in the round still going on
                # (until 10.49.7 it could cite it, though its prompt never held it).
                finished_turns = [turn for turn in self.transcript if turn["round"] < number]
                from_finished = peer_cited_sources(finished_turns, agent_id, given)
                peer_passages = peer_passages_to_show(from_finished, query, runtime_context)
                if peer_passages:
                    runtime_context["peer_cited_passages"] = peer_passages

                news_found = self._news_count(runtime_context)

                def render(context: Dict[str, Any], node: NodeIdentity = node) -> str:
                    # Passages and source ids follow the context, so trimmed extras can never be cited.
                    context["evidence_passages"] = supplied_passages(query, context)
                    context["host_claim_reviews"] = deepcopy((memory_context or {}).get("host_claim_reviews", []))
                    context["evidence_source_ids"] = evidence_source_ids(context)
                    return build_node_prompt(node, query, context)

                if self.simulation:
                    prompt, trimmed = render(runtime_context), []
                else:
                    prompt, trimmed = fit_prompt(render, runtime_context, node.max_output_tokens, len(node.prompt or ""))
                if trimmed:
                    log_event("prompt_trimmed_to_fit", {"session_id": session_id, "agent_id": agent_id, "round": number,
                                                        "trimmed": len(trimmed), "parts": sorted(set(trimmed)),
                                                        "counts": {part: trimmed.count(part) for part in sorted(set(trimmed))},
                                                        "prompt_chars": len(prompt)})
                if news_found:
                    # The best round counts: items go from the end of the list, so another round held no others.
                    best = self.news_read.get(agent_id, {}).get("news_read", 0)
                    self.news_read[agent_id] = {"news_found": news_found,
                                                "news_read": max(best, self._news_count(runtime_context))}
                supplied_now = supplied_by_source(runtime_context)
                without_peers = set(evidence_source_ids({
                    key: value for key, value in runtime_context.items()
                    if key not in ("peer_cited_passages", "evidence_passages")}))
                readable = {record["source"] for record in runtime_context.get("peer_cited_passages") or []} - without_peers
                kept = carry_earlier_sources(runtime_context, given.get(agent_id, {}))
                from_peers = sorted(readable.union(carry_earlier_sources(runtime_context, from_finished)))
                for source, records in supplied_now.items():
                    seen = given.setdefault(agent_id, {}).setdefault(source, [])
                    seen.extend(record for record in records if record not in seen)
                if kept:
                    log_event("earlier_sources_kept", {"session_id": session_id, "agent_id": agent_id, "round": number,
                                                       "sources": kept})
                if from_peers:
                    log_event("peer_sources_kept", {"session_id": session_id, "agent_id": agent_id, "round": number,
                                                    "sources": from_peers, "readable": sorted(readable)})
                self._emit(on_event, {"type": "agent_started", "round": number, "phase": phase, "agent_id": agent_id, "context": deepcopy(runtime_context)})
                started = time.perf_counter()
                raw = ""
                try:
                    raw = self.runtime.send_to_agent(agent_id, prompt, runtime_context)
                    if control:
                        control.check()
                    execution = getattr(self.runtime, "last_execution", {}).get(agent_id, {})
                    backend = str(execution.get("backend") or ("mock" if self.simulation else "msty-runtime"))
                    # The runtime kept a corrected answer without its faulty peer responses (owner, 1 Dec 2026).
                    parse_context = ({**runtime_context, KEEP_WITHOUT_BAD_PEER_RESPONSES: True}
                                     if execution.get("peer_responses_dropped") else runtime_context)
                    vote = parse_vote(raw, node, time.perf_counter() - started, backend, parse_context)
                    vote.node_key = agent_id
                    vote.backend = backend
                    vote.model = str(execution.get("model") or vote.model)
                    if getattr(vote, "first_round_replies_ignored", 0):
                        log_event("first_round_replies_ignored", {
                            "session_id": session_id, "agent_id": agent_id, "model": vote.model,
                            "replies": vote.first_round_replies_ignored}, level="WARNING")
                    if not self.simulation and backend in {"mock", "mock-fallback"}:
                        raise RuntimeError("Simulated response cannot count as real-model deliberation")
                except SubmissionCancelled:
                    raise
                except Exception as exc:
                    execution = getattr(self.runtime, "last_execution", {}).get(agent_id, {})
                    log_error("vote_error", exc, {"session_id": session_id, "agent_id": agent_id, "model": node.model, "round": number, "phase": phase})
                    vote = Vote(
                        node_key=agent_id, role=node.role, vote=VoteValue.ABSTAIN, confidence=0.0,
                        reasoning=f"Model call failed during {phase}: {exc}",
                        validation_errors=[f"runtime_failure:{type(exc).__name__}"], model=str(execution.get("model") or node.model),
                        response_time=time.perf_counter() - started, raw_response=raw, backend=str(execution.get("backend") or "failed"),
                    )
                round_votes[agent_id] = vote
                entry = {
                    "round": number, "phase": phase, "agent_id": agent_id,
                    "status": "failed" if vote.validation_errors else ("simulation" if self.simulation else "completed"),
                    "model": vote.model, "requested_model": node.model, "backend": vote.backend,
                    "temperature": node.temperature, "max_output_tokens": node.max_output_tokens,
                    "sampling": node.sampling(),
                    "vote": vote.vote.value, "confidence": vote.confidence, "evidence_quality": vote.evidence_quality,
                    "critical_risk": vote.critical_risk, "low_stakes": vote.low_stakes, "reasoning": vote.reasoning,
                    "argument": deepcopy(vote.argument), "peer_responses": deepcopy(vote.peer_responses),
                    "evidence_audit": deepcopy(vote.evidence_audit),
                    "review_required": vote.review_required, "review_reason": vote.review_reason,
                    "vote_change_reason": vote.vote_change_reason, "unresolved_disagreements": list(vote.unresolved_disagreements),
                    "risks": list(vote.risks), "conditions": list(vote.conditions),
                    "suggestions": list(vote.suggestions),
                    "validation_errors": list(vote.validation_errors), "raw_response": vote.raw_response,
                    "response_time": vote.response_time,
                    "model_fallback": bool(execution.get("model_fallback", False)),
                    "model_fallback_reason": str(execution.get("model_fallback_reason", "")),
                    "model_attempts": deepcopy(execution.get("model_attempts", [])),
                }
                if execution.get("peer_responses_dropped") and not vote.validation_errors:
                    entry["peer_responses_dropped"] = list(execution["peer_responses_dropped"])
                dropped = [audit["source"] for audit in vote.evidence_audit if audit.get("dropped")]
                if dropped and not vote.validation_errors:
                    log_event("earlier_vote_citation_dropped", {"session_id": session_id, "agent_id": agent_id,
                                                                "round": number, "sources": dropped})
                self.transcript.append(entry)
                log_event("deliberation_turn", {"session_id": session_id, **entry}, level="ERROR" if vote.validation_errors else "INFO")
                if phase == "revision":
                    log_event("vote", {"session_id": session_id, **entry}, level="ERROR" if vote.validation_errors else "INFO")
                self._emit(on_event, {"type": "vote_received", "round": number, "phase": phase, "agent_id": agent_id, "vote": vote})
            votes = round_votes
            self._emit(on_event, {"type": "round_completed", "round": number, "phase": phase})
            if any(vote.validation_errors for vote in votes.values()):
                log_event("deliberation_incomplete", {"session_id": session_id, "round": number, "phase": phase}, level="ERROR")
                break
            previous_rounds.append({"round": number, "phase": phase, "assessments": {key: self._discussion_view(vote) for key, vote in votes.items()}})
        else:
            self.complete = True
        return votes

    @staticmethod
    def _discussion_view(vote: Vote) -> Dict[str, Any]:
        # Bound prompt growth; the local audit transcript retains the full response.
        argument = deepcopy(vote.argument)
        for key in ("claim", "strongest_objection", "change_condition"):
            if isinstance(argument.get(key), str):
                argument[key] = argument[key][:320]
        argument["evidence"] = [{"source": item["source"], "detail": item["detail"][:180]} for item in argument.get("evidence", [])[:2]]
        argument["assumptions"] = [item[:120] for item in argument.get("assumptions", [])[:2]]
        peers = [{**item, "claim": item["claim"][:320], "reason": item["reason"][:180]} for item in vote.peer_responses[:2]]
        excerpted = argument != vote.argument or peers != vote.peer_responses or len(vote.review_reason) > 240 or len(vote.vote_change_reason) > 240 or len(vote.unresolved_disagreements) > 2 or any(len(item) > 120 for item in vote.unresolved_disagreements)
        return {
            "vote": vote.vote.value, "confidence": vote.confidence, "evidence_quality": vote.evidence_quality,
            "model": vote.model, "backend": vote.backend,
            "argument": argument, "review_required": vote.review_required, "review_reason": vote.review_reason[:240],
            # A dropped citation is not shown to the others, who would take it for a source (proposal 105).
            "evidence_audit": deepcopy([audit for audit in vote.evidence_audit if not audit.get("dropped")][:2]),
            "peer_responses": peers,
            "vote_change_reason": vote.vote_change_reason[:240],
            "unresolved_disagreements": [item[:120] for item in vote.unresolved_disagreements[:2]],
            "critical_risk": vote.critical_risk, "reasoning": vote.reasoning[:900],
            "risks": [risk[:120] for risk in vote.risks[:2]],
            "conditions": [condition[:120] for condition in vote.conditions[:2]],
            "excerpted": excerpted or len(vote.reasoning) > 900 or len(vote.risks) > 2 or len(vote.conditions) > 2 or any(len(item) > 120 for item in [*vote.risks, *vote.conditions]),
        }

    @staticmethod
    def _emit(callback: Optional[Callable[[Dict[str, Any]], None]], event: Dict[str, Any]) -> None:
        if callback:
            callback(event)

    def attach_audit(self, result: Any) -> None:
        result.deliberation_transcript = deepcopy(self.transcript)
        result.deliberation_complete = self.complete
        result.simulation = self.simulation
        result.owner_answers = deepcopy(self.owner_answers)
        result.lookup_answers = deepcopy(self.lookup_answers)
        result.context_left_out = dict(self.left_out)
        result.context_read = deepcopy(getattr(self, "news_read", {}))
        if any(turn.get("model_fallback") for turn in self.transcript):
            result.review_triggers.append("real_model_fallback")
        final_models = [vote.model for vote in result.votes.values()]
        if not self.simulation and self.complete and len(set(final_models)) < len(final_models):
            result.review_triggers.append("shared_model_roles")
        if self.simulation:
            result.review_triggers.append("simulation_only")
            result.reason = "SIMULATION ONLY: " + result.reason

    @staticmethod
    def _news_count(context: Dict[str, Any]) -> int:
        """How many news items a voter's context holds now; only BELLATOR is given news."""
        news = (context.get("bellator_context_packet") or {}).get("rss_intelligence")
        items = news.get("items") if isinstance(news, dict) else None
        return len(items) if isinstance(items, list) else 0

    @staticmethod
    def _left_out(memory_context: Any, packets: Dict[str, Any]) -> Dict[str, int]:
        """How many background references (core.memory.context) and news items (BELLATOR's news packet) were left
        out as not about the proposal (10.17.0), for the saved report and the cable."""
        counts: Dict[str, int] = {}
        background = memory_context.get("left_out") if isinstance(memory_context, dict) else None
        news = ((packets.get(BELLATOR) or {}).get("bellator_context_packet") or {}).get("rss_intelligence")
        for key, value in (("references", background.get("references") if isinstance(background, dict) else 0),
                           ("news", news.get("left_out") if isinstance(news, dict) else 0)):
            try:
                number = int(value or 0)
            except (TypeError, ValueError):
                number = 0
            if number > 0:
                counts[key] = number
        return counts

    def _build_bellator_context_packet(self, query: str) -> Dict[str, Any]:
        try:
            return build_bellator_context_packet(query)
        except Exception as exc:
            log_error("bellator_context_packet_error", exc, {"query": query[:160]})
            return {
                "label": "BELLATOR CONTEXT PACKET", "version": SYSTEM_VERSION, "mode": "error", "events": [],
                "risk": {"risk_level": "UNKNOWN", "risk_score": 0.0}, "sources": {},
                "anti_fabrication_instruction": ANTI_FABRICATION_INSTRUCTION,
                "operator_note": f"Bellator feed context unavailable: {exc}",
            }
