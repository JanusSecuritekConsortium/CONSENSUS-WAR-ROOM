"""Read-only projections of recorded public assessments. No retrieval or inference."""
from __future__ import annotations

import math
from typing import Any

from config.names import TRIBUNAL_AGENT_IDS
from core.public_text import public_text

KINDS = {"reasoning", "claim", "evidence", "objection", "change_condition", "assumption",
         "peer", "revision", "review", "risk", "condition", "suggestion", "unresolved", "unavailable"}


def text(value: Any) -> str:
    return public_text(value) if isinstance(value, str) else ""


def sequence(value: Any) -> list:
    return value if isinstance(value, list) else []


def fraction(value: Any):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    return min(1.0, max(0.0, number)) if math.isfinite(number) else None


def records_from(entries: Any) -> list[dict]:
    """Allowlist live cards and saved transcripts; never expose raw responses/prompts."""
    records = []
    for raw in sequence(entries):
        if not isinstance(raw, dict):
            continue
        agent = text(raw.get("agent_id") or raw.get("node_key")).upper()
        if agent not in TRIBUNAL_AGENT_IDS:
            continue
        valid = raw.get("valid", True) is not False and not raw.get("validation_errors")
        parts = []
        if valid:
            def add(kind, value, **extra):
                value = text(value)
                if value:
                    parts.append({"kind": kind, "text": value, **{k: text(v) for k, v in extra.items()}})
            if isinstance(raw.get("parts"), list):
                for part in raw["parts"]:
                    if isinstance(part, dict) and isinstance(part.get("kind"), str) and part["kind"] in KINDS:
                        add(part["kind"], part.get("text"), source=part.get("source"),
                            quote=part.get("quote"), peer=part.get("peer"), stance=part.get("stance"))
            else:
                add("reasoning", raw.get("reasoning") or raw.get("body"))
                argument = raw.get("argument") if isinstance(raw.get("argument"), dict) else {}
                for key, kind in (("claim", "claim"), ("strongest_objection", "objection"),
                                  ("change_condition", "change_condition")):
                    add(kind, argument.get(key))
                for item in sequence(argument.get("evidence")):
                    if isinstance(item, dict):
                        add("evidence", item.get("detail") or item.get("quote"),
                            source=item.get("source"), quote=item.get("quote"))
                for item in sequence(argument.get("assumptions")):
                    add("assumption", item)
                for peer in sequence(raw.get("peer_responses")):
                    if isinstance(peer, dict):
                        add("peer", peer.get("reason") or peer.get("stance"),
                            peer=peer.get("peer"), stance=peer.get("stance"))
                for key, kind in (("conditions", "condition"), ("risks", "risk"),
                                  ("suggestions", "suggestion"), ("unresolved_disagreements", "unresolved")):
                    for item in sequence(raw.get(key)):
                        add(kind, item)
                add("revision", raw.get("vote_change_reason"))
                add("review", raw.get("review_reason"))
        else:
            parts = [{"kind": "unavailable", "text": "Assessment failed validation; its content is unavailable."}]
        round_value = raw.get("round")
        round_value = str(round_value) if isinstance(round_value, (str, int)) and not isinstance(round_value, bool) else "?"
        records.append({"agent_id": agent, "round": text(round_value),
                        "phase": text(raw.get("phase")) or "assessment", "parts": parts,
                        "vote": text(raw.get("vote")) if valid else "INVALID", "valid": valid,
                        "model": text(raw.get("model")), "backend": text(raw.get("backend")),
                        "confidence": fraction(raw.get("confidence")),
                        "timestamp": text(raw.get("timestamp")), "simulation": bool(raw.get("simulation")) or raw.get("status") == "simulation",
                        "record_id": text(raw.get("record_id")), "index": len(records)})
    return records


def snapshot(records: list[dict], index: int = -1) -> dict:
    """Reconstruct only what had arrived at this point; later evidence never leaks back."""
    end = len(records) - 1 if index < 0 else min(index, len(records) - 1)
    past = records[:end + 1]
    latest, last_valid, changes, sources = {}, {}, [], {}
    for record in past:
        agent = record["agent_id"]
        previous = last_valid.get(agent)
        if previous and previous["valid"] and record["valid"] and previous["vote"] != record["vote"]:
            changes.append({"agent": agent, "before": previous["vote"], "after": record["vote"],
                            "index": record["index"], "reason": next((p["text"] for p in record["parts"]
                                                                     if p["kind"] == "revision"), "")})
        latest[agent] = record
        if record["valid"]:
            last_valid[agent] = record
    # This graph describes the selected snapshot, not superseded source links.
    for agent, record in latest.items():
        for part in record["parts"]:
            if part["kind"] != "evidence":
                continue
            source = part.get("source") or "Unnamed source"
            sources.setdefault(source, []).append({"agent": agent, "index": record["index"], **part})
    ballots = [r["vote"] for r in latest.values() if r["valid"]]
    agreement = max((ballots.count(v) for v in set(ballots)), default=0)
    return {"index": end, "latest": latest, "sources": sources, "changes": changes,
            "answered": len(ballots), "agreement": agreement,
            "at_latest": end == len(records) - 1, "past": past}


def decision_summary(payload: Any) -> dict:
    """An archived summary is authoritative; missing legacy fields remain missing."""
    payload = payload if isinstance(payload, dict) else {}
    points = payload.get("decision_points") if isinstance(payload.get("decision_points"), dict) else {}
    return {"verdict": text(payload.get("final_verdict") or payload.get("verdict")),
            "reason": text(payload.get("reason") or payload.get("summary")),
            "confidence": fraction(payload.get("confidence")),
            **{key: [text(x) for x in sequence(points.get(key)) if text(x)]
               for key in ("settled", "decide", "suggestions")},
            "next_steps": [text(x) for x in sequence(payload.get("next_steps")) if text(x)],
            "terminal_branch": text(payload.get("terminal_branch")),
            "review_triggers": [text(x) for x in sequence(payload.get("review_triggers")) if text(x)]}
