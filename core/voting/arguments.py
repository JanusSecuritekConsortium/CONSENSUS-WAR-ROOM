from __future__ import annotations

from typing import Any, Dict

from core.models import Vote


def evidence_source_ids(context: Dict[str, Any]) -> list[str]:
    """Only supplied source identities count; peer statements are not new evidence."""
    sources = {"proposal"}
    keys = {"id", "source", "source_id", "record_id", "url", "source_url", "source_path", "source_urls", "source_paths", "document_id", "proposal_id", "decision_id", "path"}
    def collect(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key in {"deliberation", "system_prompt", "evidence_source_ids"}:
                    continue
                if key in keys and isinstance(item, str) and item.strip():
                    sources.add(item)
                if key in keys and isinstance(item, list):
                    sources.update(value for value in item if isinstance(value, str) and value.strip())
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)
    collect(context)
    return sorted(sources)


DECISION_SOURCE = "decision:"


def name_earlier_votes(argument: Any, context: Dict[str, Any]) -> None:
    """An earlier vote cited by its bare session id ("756457d454e2", as the memory summary lists it) is read as its
    source id `decision:<id>` when that vote was supplied (proposal 40, 10.20.0); its quote is then checked as usual.
    Changes the argument in place."""
    evidence = argument.get("evidence") if isinstance(argument, dict) else None
    if not isinstance(evidence, list):
        return
    allowed = None
    for item in evidence:
        source = item.get("source") if isinstance(item, dict) else None
        if not isinstance(source, str) or not source.strip() or source.startswith(DECISION_SOURCE):
            continue
        if allowed is None:
            allowed = set(context.get("evidence_source_ids") or evidence_source_ids(context))
        named = DECISION_SOURCE + source.strip()
        if source not in allowed and named in allowed:
            item["source"] = named


def validate_argument(vote: Vote, context: Dict[str, Any]) -> list[str]:
    errors: list[str] = []
    argument = vote.argument
    for key in ("claim", "strongest_objection", "change_condition"):
        if not isinstance(argument.get(key), str) or not argument[key].strip():
            errors.append(f"missing argument.{key}")
    assumptions = argument.get("assumptions")
    if not isinstance(assumptions, list) or any(not isinstance(item, str) or not item.strip() for item in assumptions):
        errors.append("invalid argument.assumptions")
    evidence = argument.get("evidence")
    if not isinstance(evidence, list):
        errors.append("invalid argument.evidence")
    else:
        allowed = set(evidence_source_ids(context))
        for item in evidence:
            if not isinstance(item, dict) or not isinstance(item.get("detail"), str) or not item["detail"].strip():
                errors.append("invalid argument evidence entry")
            elif not isinstance(item.get("source"), str) or item["source"] not in allowed:
                errors.append("argument evidence source not supplied")
        if not evidence and vote.evidence_quality > 0:
            errors.append("positive evidence quality without supporting evidence")
    if vote.review_required and not vote.review_reason.strip():
        errors.append("review_required needs review_reason")

    deliberation = context.get("deliberation", {})
    phase = deliberation.get("phase", "assessment")
    rounds = deliberation.get("previous_rounds", [])
    if phase == "assessment":
        if vote.peer_responses:
            errors.append("initial assessment cannot reference unseen peers")
        return errors
    if not rounds:
        return [*errors, "peer round unavailable"]
    latest = rounds[-1]
    peers = set(latest.get("assessments", {})) - {vote.node_key}
    addressed = set()
    for response in vote.peer_responses:
        problems, answered = _peer_response_problems(response, rounds, latest, peers)
        errors.extend(problems)
        if answered:
            addressed.add(answered)
    if addressed != peers:
        errors.append("must address each peer in the latest completed round")
    previous = latest.get("assessments", {}).get(vote.node_key, {})
    changed = previous.get("vote") != vote.vote.value
    cleared_risk = previous.get("critical_risk") and not vote.critical_risk
    cleared_review = previous.get("review_required") and not vote.review_required
    if (changed or cleared_risk or cleared_review) and not vote.vote_change_reason.strip():
        errors.append("decision change needs vote_change_reason")
    return errors


def _peer_response_problems(response: Dict[str, Any], rounds: list, latest: Dict[str, Any], peers: set) -> tuple[list[str], str]:
    """What is wrong with one peer response, and the peer it answers in the latest round ("" if none)."""
    peer = response.get("peer")
    target_round = response.get("round")
    if not isinstance(peer, str) or not isinstance(target_round, int) or isinstance(target_round, bool):
        return ["invalid peer response identity or round"], ""
    problems = []
    quoted = _same_words(response.get("claim"))
    target = next((item for item in rounds if item.get("round") == target_round), {})
    claim = _same_words(target.get("assessments", {}).get(peer, {}).get("argument", {}).get("claim"))
    latest_claim = _same_words(latest.get("assessments", {}).get(peer, {}).get("argument", {}).get("claim"))
    if quoted and quoted == latest_claim:
        # The claim is unchanged in the latest round, so a wrong round number still answers it.
        target_round, claim = latest.get("round"), latest_claim
    if peer not in peers or not claim or quoted != claim:
        problems.append("peer response must quote a supplied peer claim")
    if not isinstance(response.get("stance"), str) or response["stance"] not in {"support", "challenge", "accept", "reject"}:
        problems.append("invalid peer response stance")
    if not isinstance(response.get("reason"), str) or not response["reason"].strip():
        problems.append("peer response needs reason")
    return problems, (peer if target_round == latest.get("round") else "")


def valid_peer_responses(vote: Vote, context: Dict[str, Any]) -> list[Dict[str, Any]]:
    """The peer responses that pass every check on their own (used when a vote is kept without the faulty ones)."""
    rounds = context.get("deliberation", {}).get("previous_rounds", [])
    if not rounds:
        return []
    latest = rounds[-1]
    peers = set(latest.get("assessments", {})) - {vote.node_key}
    return [response for response in vote.peer_responses
            if isinstance(response, dict) and not _peer_response_problems(response, rounds, latest, peers)[0]]


def _same_words(text):
    """Compare quoted claims by their words: case, spacing, quotes and final punctuation do not matter."""
    if not isinstance(text, str):
        return ""
    return " ".join(text.casefold().split()).strip(" .!?;:'\"“”‘’")
