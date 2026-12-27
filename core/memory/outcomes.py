"""What happened after a verdict: whether it was followed and how it turned out.

The owner records an outcome per decision; retrieval shows it beside the past decision, so later deliberations
cite a track record rather than only what was decided. A member's track record counts only decisions that were
followed and turned out clearly good or bad: voting with a verdict that turned out good, or against one that turned
out bad, is right (proposal 84 of the 18 Dec review, 10.40.0).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
import uuid

from core.history import _acquire_lock, _release_lock, is_real_decision
from core.paths import DECISION_STORE_DIR, HISTORY_PATH, SESSION_MEMORY_PATH

# Beside the shared decision history (proposal 58, 10.24.0), so the desktop and phone votes share their outcomes.
OUTCOMES_PATH = DECISION_STORE_DIR / "memory" / "outcomes.json"
RESULTS = ("good", "mixed", "bad")
DECIDED = ("APPROVE", "APPROVED", "CONDITIONAL_APPROVAL", "CAUTION", "DENY", "DENIED")
DENIED = ("DENY", "DENIED")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_outcomes(path: Path = OUTCOMES_PATH) -> Dict[str, Dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _load_for_update(path: Path) -> Dict[str, Dict[str, Any]]:
    """Read the store strictly before rewriting it (Codex review 2026-12-16).

    `load_outcomes` reads a damaged or briefly unreadable file as empty, which is right for readers but would let one
    new outcome wipe every earlier one. Only a missing file is an empty store here; anything else refuses, leaving
    the file as it was, as the decision history does.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise RuntimeError(f"Outcome store is unreadable: {path}") from exc
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise RuntimeError(f"Outcome store is unreadable: {path}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"Outcome store is unreadable: {path}")
    return payload


def _decisions(history_path: Path) -> List[Dict[str, Any]]:
    try:
        payload = json.loads(history_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in payload if isinstance(item, dict) and is_real_decision(item)] if isinstance(payload, list) else []


def _decisions_strict(history_path: Path) -> List[Dict[str, Any]]:
    """Real decisions, read strictly (Codex review 2026-12-17).

    A history file held by another program or damaged must not read as "no such decision": only a missing file means
    no decisions; anything else is reported as unreadable. `_decisions` stays lenient for other callers.
    """
    try:
        text = history_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise RuntimeError(f"Decision history is unreadable: {history_path}") from exc
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise RuntimeError(f"Decision history is unreadable: {history_path}") from exc
    if not isinstance(payload, list):
        raise RuntimeError(f"Decision history is unreadable: {history_path}")
    return [item for item in payload if isinstance(item, dict) and is_real_decision(item)]


def _session_decisions(history_path: Path, session_path: Optional[Path]) -> List[Dict[str, Any]]:
    """Real decisions of session memory in the history's layout (proposal 83, owner 26 Dec 2026: "Yes, include them").

    A vote whose history save failed lives only there; the voters are shown it as an earlier vote, so its outcome can
    be recorded and counts too. The default session file belongs to the default history only."""
    if session_path is None:
        if history_path != HISTORY_PATH:
            return []
        session_path = SESSION_MEMORY_PATH
    from core.memory.session import load_session_memory
    return [{**item, "query": item.get("query") or item.get("proposal"),
             "votes": item.get("votes") or item.get("monolith_votes") or {}}
            for item in load_session_memory(session_path).get("sessions", [])
            if isinstance(item, dict) and item.get("session_id") and is_real_decision(item)]


def _all_decisions(history_path: Path, session_path: Optional[Path]) -> List[Dict[str, Any]]:
    """The history's real decisions, plus those that only session memory holds."""
    history = _decisions(history_path)
    known = {str(item.get("session_id")) for item in history}
    return history + [item for item in _session_decisions(history_path, session_path)
                      if str(item["session_id"]) not in known]


def record_outcome(session_id: str, *, followed: bool, result: str, note: str = "",
                   path: Path = OUTCOMES_PATH, history_path: Path = HISTORY_PATH, now: Optional[str] = None,
                   session_path: Optional[Path] = None) -> Dict[str, Any]:
    if result not in RESULTS:
        raise ValueError(f"Result must be one of: {', '.join(RESULTS)}")
    if (not any(str(item["session_id"]) == session_id for item in _session_decisions(history_path, session_path))
            and not any(str(item.get("session_id")) == session_id for item in _decisions_strict(history_path))):
        raise ValueError(f"No real decision with session id {session_id}")
    outcome = {"followed": bool(followed), "result": result, "note": " ".join(note.split())[:500], "recorded_at": now or _now()}
    path.parent.mkdir(parents=True, exist_ok=True)
    # Read, change and write under one lock shared between programs (proposal 61, owner 13 Dec 2026: "Don't ask me
    # unless it's very major"): two outcomes recorded at the same moment, one on the desktop and one on the phone,
    # could each rewrite the file without the other's. The decision history's lock, with its stale-lock cleanup.
    lock_path = path.with_name(f"{path.name}.lock")
    lock = _acquire_lock(lock_path)
    try:
        outcomes = _load_for_update(path)
        outcomes[session_id] = outcome
        _write(path, outcomes)
    finally:
        _release_lock(lock, lock_path)
    return outcome


def _write(path: Path, outcomes: Dict[str, Dict[str, Any]]) -> None:
    # A unique temporary name: the desktop and the phone share this file since 10.24.0.
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(outcomes, indent=2, ensure_ascii=False), encoding="utf-8")
        # Windows refuses the replace while another program (the phone or the desktop) has the file open: a short
        # retry, as for the decision history (Codex review 2026-12-12).
        for attempt in range(6):
            try:
                os.replace(temporary, path)
                break
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.05)
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


def describe(outcome: Optional[Dict[str, Any]]) -> str:
    if not outcome:
        return "outcome not recorded"
    text = ("followed" if outcome.get("followed") else "not followed") + f", turned out {outcome.get('result')}"
    return text + (f" ({outcome['note']})" if outcome.get("note") else "")


def pending_outcomes(min_age_days: int = 7, *, path: Path = OUTCOMES_PATH, history_path: Path = HISTORY_PATH,
                     now: Optional[datetime] = None, session_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Real decided verdicts at least `min_age_days` old with no outcome yet, oldest first."""
    outcomes = load_outcomes(path)
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=min_age_days)
    pending = []
    for item in _all_decisions(history_path, session_path):
        if str(item.get("verdict") or "").upper() not in DECIDED or str(item.get("session_id")) in outcomes:
            continue
        try:
            stamp = datetime.fromisoformat(str(item.get("timestamp")))
        except ValueError:
            continue
        if (stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)) <= cutoff:
            pending.append(item)
    return pending


def track_record(*, path: Path = OUTCOMES_PATH, history_path: Path = HISTORY_PATH,
                 session_path: Optional[Path] = None) -> Dict[str, Dict[str, int]]:
    """Each member's right and wrong votes on followed decisions with a clear good or bad result.

    Proposal 84 (owner, 23 Dec 2026): "good" was read as "approving was right", so after a followed DENY that turned
    out good the members who had voted DENY were counted wrong. The result is about the verdict that was followed, so
    a member is right when it voted with a verdict that turned out good or against one that turned out bad. A verdict
    that decided neither way (no consensus, escalated, caution) has no side to be right about and is not counted."""
    outcomes = load_outcomes(path)
    record: Dict[str, Dict[str, int]] = {}
    for item in _all_decisions(history_path, session_path):
        outcome = outcomes.get(str(item.get("session_id")))
        if not outcome or not outcome.get("followed") or outcome.get("result") not in ("good", "bad"):
            continue
        verdict = str(item.get("verdict") or "").upper()
        if verdict not in DECIDED or verdict == "CAUTION":  # no majority and a critical risk (23 Dec review)
            continue
        for agent, vote in (item.get("votes") or {}).items():
            value = str((vote or {}).get("vote") or "").upper()
            if value not in ("APPROVE", "DENY"):
                continue
            with_verdict = (value == "DENY") == (verdict in DENIED)
            right = with_verdict == (outcome["result"] == "good")
            counts = record.setdefault(agent, {"right": 0, "wrong": 0})
            counts["right" if right else "wrong"] += 1
    return record


def overview(limit: int = 10, *, path: Path = OUTCOMES_PATH, history_path: Path = HISTORY_PATH,
             now: Optional[datetime] = None, session_path: Optional[Path] = None) -> Dict[str, Any]:
    """Recent real decisions with their outcomes, the ones still waiting for an outcome, and the track record."""
    outcomes = load_outcomes(path)

    def brief(item: Dict[str, Any]) -> Dict[str, Any]:
        query = " ".join(str(item.get("query") or "").split())
        return {"session_id": str(item.get("session_id")), "timestamp": item.get("timestamp"),
                "question": query[:200] + ("..." if len(query) > 200 else ""), "verdict": item.get("verdict"),
                "outcome": describe(outcomes.get(str(item.get("session_id"))))}

    decisions = sorted(_all_decisions(history_path, session_path), key=lambda item: str(item.get("timestamp") or ""), reverse=True)
    record = track_record(path=path, history_path=history_path, session_path=session_path)
    return {
        "recent": [brief(item) for item in decisions[:limit]],
        "awaiting_outcome": [brief(item) for item in pending_outcomes(path=path, history_path=history_path, now=now,
                                                                    session_path=session_path)],
        "track_record": record,
        "summary": track_record_line(record) or "No followed decision has a clear good or bad outcome yet.",
        "recorded_outcomes": len(outcomes),
    }


def track_record_line(record: Dict[str, Dict[str, int]]) -> str:
    if not record:
        return ""
    parts = [f"{agent} {counts['right']} right, {counts['wrong']} wrong" for agent, counts in sorted(record.items())]
    return "Track record on decisions with recorded outcomes: " + "; ".join(parts) + "."
