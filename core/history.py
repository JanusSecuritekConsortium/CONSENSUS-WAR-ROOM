from __future__ import annotations

import json
import os
import re
import time
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from config.names import LEGACY_ROLE_TO_AGENT_ID
from config.nodes import DEFAULT_NODES
from core.logging import log_error, log_event
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.paths import ARBITER_DIR, HISTORY_PATH, LEGACY_HISTORY_PATH


def result_to_dict(result: TribunalResult) -> Dict[str, Any]:
    from core.voting.follow_up import unresolved_next_steps
    payload = asdict(result)
    payload["next_steps"] = unresolved_next_steps(result)
    from core.voting.decision_points import decision_points
    payload["decision_points"] = decision_points(result)
    payload["verdict"] = result.verdict.value
    payload["votes"] = {key: serialize_vote(vote) for key, vote in result.votes.items()}
    return payload


def serialize_vote(vote: Vote) -> Dict[str, Any]:
    data = asdict(vote)
    data["vote"] = vote.vote.value
    return data


# A real model takes at least this long to answer; stub and mock votes come back in microseconds.
MIN_MODEL_RESPONSE_SECONDS = 0.05
_TEMPLATE_BLANK = re.compile(r"\[[A-Z][A-Z_]{2,}\]")  # an unfilled template field such as [REGION]


def unfilled_template_fields(text: str) -> List[str]:
    """Template fields left blank, such as [REGION]; two or more mean the question was never written."""
    return list(dict.fromkeys(_TEMPLATE_BLANK.findall(str(text or ""))))


def is_real_decision(item: Dict[str, Any]) -> bool:
    """False for simulation runs, questions that are an unfilled template, and votes no real model answered
    (tests, mocks, model calls that failed); records without votes are kept."""
    if item.get("simulation") or len(unfilled_template_fields(item.get("query") or item.get("proposal"))) >= 2:
        return False
    votes = item.get("votes") or item.get("monolith_votes") or {}
    if not isinstance(votes, dict) or not votes:
        return True
    return any(
        isinstance(vote, dict)
        and str(vote.get("model") or "mock") != "mock"
        and float(vote.get("response_time") or 0.0) >= MIN_MODEL_RESPONSE_SECONDS
        and not any(str(error).startswith("runtime_failure") for error in vote.get("validation_errors") or [])
        for vote in votes.values()
    )


def keep_latest(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    """The newest `limit` items, dropping test runs before real decisions so tests never push those out."""
    excess = len(items) - limit
    if excess <= 0:
        return items
    drop = set()
    for index, item in enumerate(items):
        if len(drop) == excess:
            break
        if not is_real_decision(item):
            drop.add(index)
    kept = [item for index, item in enumerate(items) if index not in drop]
    return kept[-limit:]


def _load_history(history_path: Path) -> List[Dict[str, Any]]:
    """The saved votes, [] when there is no file yet. A damaged file is refused, so no caller ever writes over it."""
    if not history_path.exists():
        return []
    try:
        loaded = json.loads(history_path.read_text(encoding="utf-8"))
    except ValueError as exc:  # not JSON, or not even readable text
        log_error("history_load_error", exc, {"path": str(history_path)})
        raise RuntimeError(f"Decision history is corrupt: {history_path}") from exc
    # Valid JSON of the wrong shape is refused like corrupt JSON (Codex review 2026-12-12): before, the
    # file was rewritten with only the new vote and up to 1,000 earlier votes were lost without a word.
    if not isinstance(loaded, list):
        error = ValueError(f"expected a list, found {type(loaded).__name__}")
        log_error("history_load_error", error, {"path": str(history_path)})
        raise RuntimeError(f"Decision history has an unexpected format: {history_path}") from error
    return loaded


def record_result(result: TribunalResult, history_path: Path = HISTORY_PATH) -> None:
    ARBITER_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = history_path.with_name(f"{history_path.name}.lock")
    lock_fd = _acquire_lock(lock_path)
    try:
        history = _load_history(history_path)
        history.append(result_to_dict(result))
        _atomic_write_json(history_path, keep_latest(history, 1000))
        log_event("decision_history_write", {"path": str(history_path), "session_id": result.session_id})
    finally:
        _release_lock(lock_fd, lock_path)


# A save holds the lock for milliseconds. A lock this old was left by a program that stopped while saving
# (proposal 30 of the 2 Dec review): without this, every later verdict was "not saved to history" until someone
# deleted the file by hand.
STALE_LOCK_SECONDS = 120


def _acquire_lock(lock_path: Path, timeout_seconds: float = 10.0) -> int:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_seconds
    cleared = False
    while True:
        try:
            return os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if not cleared:
                cleared = _clear_stale_lock(lock_path)
                if cleared:
                    continue
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Timed out waiting for decision history lock: {lock_path}")
            time.sleep(0.05)


def _clear_stale_lock(lock_path: Path) -> bool:
    """Delete the lock once if it is older than STALE_LOCK_SECONDS; log it. True when it was removed."""
    try:
        modified = lock_path.stat().st_mtime
    except FileNotFoundError:
        return False
    age = time.time() - modified
    if age < STALE_LOCK_SECONDS:
        return False
    try:
        if lock_path.stat().st_mtime != modified:  # another program took a fresh lock meanwhile
            return False
        lock_path.unlink()
    except FileNotFoundError:
        return True
    except OSError as exc:
        log_error("decision_history_lock_stale_remove_failed", exc, {"path": str(lock_path)})
        return False
    log_event("decision_history_lock_stale_removed", {"path": str(lock_path), "age_seconds": round(age)})
    return True


def _release_lock(lock_fd: int, lock_path: Path) -> None:
    try:
        os.close(lock_fd)
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def migrate_legacy_history(
    legacy_path: Path = LEGACY_HISTORY_PATH,
    target_path: Path = HISTORY_PATH,
) -> int:
    """Copy legacy decision records into the Genesis audit log without editing legacy data.

    10.49.1 (Codex's deep review, 27 Dec 2026): a damaged audit log is refused, as when a vote is saved; before, it was
    taken for an empty one and replaced. The same lock is held, so a vote saved meanwhile is not lost, and the old
    records go before the current ones: with a full log, they had pushed out as many real votes."""

    if not legacy_path.exists():
        return 0

    try:
        legacy_records = json.loads(legacy_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0

    if not isinstance(legacy_records, list):
        return 0

    lock_path = target_path.with_name(f"{target_path.name}.lock")
    lock_fd = _acquire_lock(lock_path)
    try:
        existing = _load_history(target_path)
        added = _legacy_records(legacy_records, legacy_path, existing)
        added = added[-(1000 - len(existing)):] if len(existing) < 1000 else []
        if added:
            _atomic_write_json(target_path, added + existing)
        return len(added)
    finally:
        _release_lock(lock_fd, lock_path)


def _legacy_records(legacy_records: List[Any], legacy_path: Path, existing: List[Any]) -> List[Dict[str, Any]]:
    """The legacy records that `existing` does not hold yet, in the audit log's format."""
    seen = {
        (
            item.get("migration", {}).get("source"),
            item.get("migration", {}).get("legacy_session_id"),
            item.get("timestamp"),
            item.get("query"),
        )
        for item in existing
        if isinstance(item, dict) and isinstance(item.get("migration", {}), dict)
    }

    added: List[Dict[str, Any]] = []

    for record in legacy_records:
        if not isinstance(record, dict):
            continue

        marker = (
            str(legacy_path),
            record.get("session_id"),
            record.get("timestamp"),
            record.get("query"),
        )
        if marker in seen:
            continue

        votes: Dict[str, Dict[str, Any]] = {}
        legacy_votes = record.get("votes", {})
        if isinstance(legacy_votes, dict):
            for legacy_name, vote_data in legacy_votes.items():
                key = LEGACY_ROLE_TO_AGENT_ID.get(
                    str(legacy_name).upper(),
                    str(legacy_name).upper(),
                )
                if key is None or key not in DEFAULT_NODES or not isinstance(vote_data, dict):
                    continue
                vote_value = str(vote_data.get("vote", "ERROR")).upper()
                if vote_value not in VoteValue.__members__:
                    vote_value = VoteValue.ERROR.value
                votes[key] = {
                    "node_key": key,
                    "role": DEFAULT_NODES[key].role,
                    "vote": vote_value,
                    "confidence": float(vote_data.get("confidence", 0.0) or 0.0),
                    "reasoning": str(vote_data.get("reasoning", "")),
                    "risks": [],
                    "conditions": [],
                    "model": str(vote_data.get("model", "legacy")),
                    "response_time": float(vote_data.get("response_time", 0.0) or 0.0),
                    "raw_response": "",
                    "timestamp": str(vote_data.get("timestamp", record.get("timestamp", ""))),
                }

        migrated = {
            "query": record.get("query", ""),
            "verdict": record.get("verdict", FinalVerdict.ERROR.value),
            "confidence": float(record.get("confidence", 0.0) or 0.0),
            "reason": "Migrated from legacy CONSENSUS decision history.",
            "votes": votes,
            "vote_distribution": dict(Counter(v.get("vote", "ERROR") for v in votes.values())),
            "quorum_met": False,
            "review_triggers": ["legacy_migration"],
            "session_id": f"legacy-{record.get('session_id', uuid.uuid4().hex[:8])}",
            "theme": "legacy",
            "timestamp": record.get("timestamp", datetime.now().isoformat()),
            "migration": {
                "source": str(legacy_path),
                "legacy_session_id": record.get("session_id"),
                "migrated_at": datetime.now().isoformat(),
            },
        }
        added.append(migrated)
        seen.add(marker)
    return added


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with tmp_path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        last_error: OSError | None = None
        for _ in range(6):
            try:
                os.replace(tmp_path, path)
                last_error = None
                break
            except OSError as exc:
                last_error = exc
                time.sleep(0.05)
        if last_error is not None:
            raise last_error
    except OSError as exc:
        log_error("history_write_error", exc, {"path": str(path), "tmp_path": str(tmp_path)})
        raise RuntimeError(f"Unable to write decision history: {path}") from exc
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
