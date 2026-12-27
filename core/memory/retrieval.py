from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from core.history import is_real_decision
from core.logging import log_event
from core.paths import HISTORY_PATH, SESSION_MEMORY_PATH
from core.memory.outcomes import OUTCOMES_PATH, describe, load_outcomes, track_record, track_record_line
from core.memory.session import load_session_memory

DECISION_SOURCE = "decision:"  # an earlier vote's source id, as in a rerun's look-up (core.tribunal)
# Proposal 49 (owner: "The first six", 11 Dec 2026): at 500 characters the passage cut most real votes' summaries
# (600 to 700 characters in the desktop's history), while the prompt also printed the whole summary, so a voter
# quoting its later words was refused. The passage now holds a whole summary and is the only copy the voter reads.
DECISION_PASSAGE_CHARS = 1000
DECISION_PROPOSAL_CHARS = 300  # of an earlier proposal inside its passage, so the verdict and summary fit (proposal 60)
DECISION_CONDITIONS_CHARS = 450  # of an earlier approval's conditions inside its passage (proposal 97)


def _earlier_conditions(points: Any) -> str:
    """An earlier approval's saved conditions as one sentence or two, "" when it had none (proposal 97 of the 21 Dec
    review, owner 23 Dec 2026). The voters read only the vote counts, so "approved, if there is a 30-day pilot first"
    reached a later vote as a plain APPROVE. Whole conditions only, and how many did not fit is said."""
    if not isinstance(points, dict):
        return ""
    labelled = [(label, " ".join(str(item).split())) for kind, label in
                (("settled", "Conditions agreed"), ("decide", "Conditions left for the owner to decide"))
                for item in (points.get(kind) if isinstance(points.get(kind), list) else []) if str(item).strip()]
    parts: List[str] = []
    used, previous = 0, ""
    for index, (label, text) in enumerate(labelled):
        room = DECISION_CONDITIONS_CHARS - used - (len(label) + 2 if label != previous else 2)
        if len(text) > room and index:
            left = len(labelled) - index
            parts.append(f" (and {left} more condition{'' if left == 1 else 's'} not shown)")
            break
        if len(text) > room:
            text = text[:room].rsplit(" ", 1)[0] + " [...]"
        piece = f"; {text}" if label == previous else f"{'. ' if previous else ''}{label}: {text}"
        parts.append(piece)
        used += len(piece)
        previous = label
    return "".join(parts).rstrip(".") + "." if parts else ""


def decision_passage(item: Dict[str, Any]) -> str:
    """An earlier vote as a short citable passage: its recorded outcome first, then the proposal, verdict, conditions
    (10.40.0) and summary.
    Proposal 40 of the 4 Dec review (owner's yes, 7 Dec): in the first rounds the earlier votes came only under their
    session id, which is not a citable source, so a voter citing one was refused and spent its correction (24.8 of
    113 minutes in the night vote of 5 Dec)."""
    outcome = f"Recorded outcome: {describe(item['outcome'])}. " if item.get("outcome") else ""
    # A long earlier proposal pushed its verdict and summary past the cut (proposal 60, owner 13 Dec 2026: "Don't ask
    # me unless it's very major"); since 10.24.0 the summary is not printed elsewhere, so its conditions were lost.
    proposal = " ".join(str(item.get("proposal", "")).split())
    if len(proposal) > DECISION_PROPOSAL_CHARS:
        proposal = proposal[:DECISION_PROPOSAL_CHARS].rsplit(" ", 1)[0] + " [...]"
    text = " ".join(f"{outcome}Earlier vote: {proposal} Verdict: {item.get('verdict', '')}. "
                    f"{_earlier_conditions(item.get('decision_points'))} {item.get('summary', '')}".split())
    if len(text) <= DECISION_PASSAGE_CHARS:
        return text
    return text[:DECISION_PASSAGE_CHARS].rsplit(" ", 1)[0]


def keywords(text: str) -> set[str]:
    clean = "".join(char.lower() if char.isalnum() else " " for char in text)
    return {word for word in clean.split() if len(word) >= 4}


def _load_history(path: Path = HISTORY_PATH) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    except (OSError, UnicodeDecodeError) as error:
        # A history file another program holds open, or one with broken text, must not stop the vote before any
        # voter is asked (10.23.3); it is read as no earlier votes, like a corrupt file. Only the error type is logged.
        log_event("history_unreadable", {"error": type(error).__name__}, level="WARNING")
        return []
    return payload if isinstance(payload, list) else []


def retrieve_relevant_context(
    query: str,
    tags: List[str] | None = None,
    limit: int = 3,
    latest: int = 3,
    session_path: Path = SESSION_MEMORY_PATH,
    history_path: Path = HISTORY_PATH,
    outcomes_path: Path = OUTCOMES_PATH,
    exclude: Iterable[str] = (),
    related_only: bool = False,
) -> Dict[str, Any]:
    """The earlier real votes that share the most words with `query`, filled up with the latest ones.

    `exclude` names session ids left out before the best are taken (proposal 23 of the 1 Dec review, owner: "Yes,
    all of them", 4 Dec 2026): a rerun's look-up took the 3 best and only then removed the votes the voters
    already had, so a relevant fourth was never seen.

    `related_only` (the voters' packet; proposal 105, owner 23 Dec 2026: "Yes, both parts") keeps only earlier
    votes about the query, by the rule for references, before the best are taken, with no fill-in: fewer or none
    when fewer are related. Half of the earlier votes the voters got shared only words such as "should" or "team"."""
    from core.voting.relevance import key_words, materially_related  # here: core.voting imports this package

    comparable = related_only and bool(key_words(query))  # without key words every vote would count as related
    excluded = {str(item) for item in exclude}
    query_terms = keywords(query)
    tag_terms = {tag.lower() for tag in (tags or []) if tag}
    # Only decisions real models reached; test, mock and simulation runs would read as precedent otherwise.
    sessions = [item for item in load_session_memory(session_path).get("sessions", [])
                if isinstance(item, dict) and is_real_decision(item)]
    history = [item for item in _load_history(history_path) if isinstance(item, dict) and is_real_decision(item)]

    candidates_by_session: Dict[str, Dict[str, Any]] = {}
    for item in [*sessions, *history]:
        proposal = str(item.get("proposal") or item.get("query") or "")
        summary = str(item.get("synthesis_summary") or item.get("reason") or "")
        item_tags = {str(tag).lower() for tag in item.get("tags", []) if tag} if isinstance(item.get("tags", []), list) else set()
        overlap = query_terms & keywords(f"{proposal} {summary}")
        tag_overlap = tag_terms & item_tags
        score = len(overlap) + (2 * len(tag_overlap))
        related = comparable and materially_related({"text": f"{proposal} {summary}"}, query)
        if related or (score and not comparable):
            session_id = str(item.get("session_id") or f"anonymous-{len(candidates_by_session)}")
            if session_id in excluded:
                continue
            candidate = {
                    "session_id": session_id,
                    "proposal": proposal,
                    "verdict": item.get("verdict"),
                    "summary": summary,
                    "theme": item.get("active_theme") or item.get("theme"),
                    "timestamp": item.get("timestamp"),
                    "score": score,
                    "matched_keywords": sorted(overlap),
                    "matched_tags": sorted(tag_overlap),
                }
            existing = candidates_by_session.get(session_id)
            if existing is None or candidate["score"] >= existing["score"]:
                candidates_by_session[session_id] = candidate
    candidates = list(candidates_by_session.values())
    candidates.sort(key=lambda item: (item["score"], str(item.get("timestamp") or "")), reverse=True)

    # The latest earlier votes, newest first, from both stores merged by session id (Codex review 2026-12-16): the tail
    # of [*sessions, *history] is always the history's tail, so a newer vote held only in session memory (its history
    # write failed) was left out of the fill-in.
    merged: Dict[str, Dict[str, Any]] = {}
    for index, item in enumerate([*sessions, *history]):
        if isinstance(item, dict):
            session_id = str(item.get("session_id") or "")
            if session_id in excluded:
                continue
            merged.setdefault(session_id or f"\0anonymous-{index}", item)
    newest_first = sorted(
        merged.values(),
        key=lambda item: (bool(item.get("timestamp")), str(item.get("timestamp") or "")),
        reverse=True,
    )
    latest_items = []
    for item in (newest_first[:latest] if latest > 0 else []):
        session_id = str(item.get("session_id") or "")
        latest_items.append(
            {
                "session_id": session_id,
                "proposal": str(item.get("proposal") or item.get("query") or ""),
                "verdict": item.get("verdict"),
                "summary": str(item.get("synthesis_summary") or item.get("reason") or ""),
                "theme": item.get("active_theme") or item.get("theme"),
                "timestamp": item.get("timestamp"),
            }
        )

    selected = candidates[:limit]
    if related_only:
        latest_items = []
    seen = {item.get("session_id") for item in selected}
    for item in latest_items:
        if len(selected) >= limit:
            break
        if item.get("session_id") not in seen:
            selected.append({**item, "score": 0, "matched_keywords": [], "matched_tags": []})
    outcomes = load_outcomes(outcomes_path)
    # By session id from both stores: a session record from before 10.40.0 has no conditions, its history entry does.
    points = {str(item.get("session_id")): item["decision_points"] for item in [*sessions, *history]
              if item.get("session_id") and isinstance(item.get("decision_points"), dict)}
    for item in selected:
        item["outcome"] = outcomes.get(str(item.get("session_id")))
        # Citable by its source id with a quote from its text, like a rerun's looked-up earlier vote (proposal 40).
        item["source"] = f"{DECISION_SOURCE}{item.get('session_id')}"
        # The conditions are only in the passage: beside it as well they would be printed twice in every prompt.
        item["text"] = decision_passage({**item, "decision_points": points.get(str(item.get("session_id")))})
    record = track_record(path=outcomes_path, history_path=history_path, session_path=session_path) if outcomes else {}

    return {
        "query": query,
        "retrieval": "keyword_overlap",
        "prior_decisions_used": len(selected),
        "items": selected,
        "track_record": record,
        "summary": summarize_context(selected, record),
    }


def summarize_context(items: List[Dict[str, Any]], record: Dict[str, Dict[str, int]] | None = None) -> str:
    if not items:
        return "No prior decisions retrieved."
    lines = []
    for item in items:
        proposal = str(item.get("proposal", "")).replace("\n", " ")[:120]
        line = f"{item.get('session_id', '--')} | {item.get('verdict', '--')} | {proposal}"
        if "outcome" in item:
            line += f" | {describe(item['outcome'])}"
        lines.append(line)
    if record:
        lines.append(track_record_line(record))
    return "\n".join(lines)


def search_decisions(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    packet = retrieve_relevant_context(query, limit=limit, latest=0)
    return packet["items"]
