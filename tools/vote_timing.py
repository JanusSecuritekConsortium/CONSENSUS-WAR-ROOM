"""Where a real vote's time went, read from the system log (10.18.0). Read-only.

For each answer: round, phase, voter, the model that answered, how long it took, and the time spent on attempts that
were refused (a wrong format, a bad quote) or failed before it. Used by agents and the night run to see where a
vote's time goes before proposing a speed-up.

    python tools/vote_timing.py               # the last real vote
    python tools/vote_timing.py 3             # the last three
    python tools/vote_timing.py d4a7e4062bdf  # one vote by its id
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _seconds(value: Any) -> float:
    try:
        return max(0.0, float(value or 0))
    except (TypeError, ValueError):
        return 0.0


def vote_timings(lines: Iterable[str]) -> List[Dict[str, Any]]:
    """One summary per real vote in the log (mock and simulation turns are left out), oldest first."""
    votes: Dict[str, Dict[str, Any]] = {}
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        kind = record.get("event_type")
        payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
        session = payload.get("session_id")
        if not session:
            continue
        if kind == "proposal":
            votes[session] = {"session_id": session, "started": record.get("timestamp"),
                              "question": " ".join(str(payload.get("query") or "").split())[:100],
                              "answers": [], "verdict": None, "ended": None}
        elif kind == "deliberation_turn" and session in votes:
            attempts = [item for item in payload.get("model_attempts") or [] if isinstance(item, dict)]
            if str(payload.get("backend") or "").startswith("mock") or any(
                    str(item.get("backend") or "").startswith("mock") for item in attempts):
                continue
            # A route skipped as unreachable earlier in the vote (10.20.0) cost no time and was not refused.
            lost = [item for item in attempts if item.get("status") not in {"completed", "skipped"}]
            votes[session]["answers"].append({
                "round": payload.get("round"), "phase": payload.get("phase"), "voter": payload.get("agent_id"),
                "model": str(payload.get("model") or ""), "backend": str(payload.get("backend") or ""),
                "seconds": sum(_seconds(item.get("response_time")) for item in attempts)
                or _seconds(payload.get("response_time")),
                "lost_seconds": sum(_seconds(item.get("response_time")) for item in lost),
                "refused": len(lost), "status": payload.get("status")})
            votes[session]["ended"] = record.get("timestamp")
        elif kind == "verdict" and session in votes:
            votes[session]["verdict"] = payload.get("verdict") or payload.get("final_verdict")
            votes[session]["ended"] = record.get("timestamp")
    real = [vote for vote in votes.values() if vote["answers"]]
    for vote in real:
        try:
            vote["minutes"] = round((datetime.fromisoformat(vote["ended"])
                                     - datetime.fromisoformat(vote["started"])).total_seconds() / 60, 1)
        except (TypeError, ValueError):
            vote["minutes"] = None
        vote["lost_minutes"] = round(sum(answer["lost_seconds"] for answer in vote["answers"]) / 60, 1)
    return real


def report(vote: Dict[str, Any]) -> List[str]:
    lines = [f"{vote['session_id']} {vote['started']} {vote['question']!r}",
             f"  verdict {vote['verdict'] or 'none recorded'}; {vote['minutes']} minutes in all, "
             f"{vote['lost_minutes']} of them on refused or failed attempts"]
    for answer in vote["answers"]:
        extra = (f"; {answer['refused']} refused or failed first ({answer['lost_seconds'] / 60:.1f} min)"
                 if answer["refused"] else "")
        lines.append(f"  round {answer['round']} {answer['phase']}: {answer['voter']} {answer['model'][-48:]} "
                     f"({answer['backend']}) {answer['seconds'] / 60:.1f} min{extra}")
    return lines


def main(argv: List[str]) -> int:
    from core.paths import SYSTEM_LOG_PATH
    with open(SYSTEM_LOG_PATH, encoding="utf-8", errors="replace") as handle:
        votes = vote_timings(handle)
    wanted = argv[0] if argv else "1"
    chosen = votes[-int(wanted):] if wanted.isdigit() else [vote for vote in votes if vote["session_id"] == wanted]
    if not chosen:
        print("No real vote found in the system log.")
        return 1
    for vote in chosen:
        print("\n".join(report(vote)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
