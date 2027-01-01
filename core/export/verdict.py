from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from config.version import SYSTEM_VERSION
from core.decision_trace import read_latest_trace
from core.paths import RECORDS_REPORTS_DIR, SYSTEM_LOG_PATH


VERDICT_DIR = RECORDS_REPORTS_DIR / "verdicts"


def _safe_proposal_id(value: Any) -> str:
    text = str(value or "unknown").strip() or "unknown"
    return "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in text)[:96]


def _votes_from_trace(trace: Dict[str, Any]) -> Any:
    votes = trace.get("votes")
    if votes is None:
        votes = trace.get("monolith_votes")
    return votes if votes is not None else {}


def _verdict_payload(trace: Dict[str, Any], source_trace_path: Path = SYSTEM_LOG_PATH) -> Dict[str, Any]:
    proposal_id = trace.get("proposal_id") or trace.get("session_id") or "unknown"
    return {
        "version": SYSTEM_VERSION,
        "proposal_id": proposal_id,
        "timestamp": trace.get("timestamp") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "query": trace.get("query") or "",
        "reason": trace.get("reason") or "",
        "taxonomy": trace.get("taxonomy") or trace.get("proposal_taxonomy") or trace.get("proposal_classification", {}).get("taxonomy"),
        "votes": _votes_from_trace(trace),
        "confidence": trace.get("confidence"),
        "final_verdict": trace.get("final_verdict") or trace.get("verdict"),
        "terminal_branch": trace.get("terminal_branch"),
        "review_triggers": trace.get("review_triggers", []),
        "next_steps": trace.get("next_steps", []),
        "decision_points": trace.get("decision_points", {}),
        "context_left_out": trace.get("context_left_out", {}),
        "context_read": trace.get("context_read", {}),
        "deliberation_transcript": trace.get("deliberation_transcript", []),
        "deliberation_complete": trace.get("deliberation_complete", False),
        "simulation": trace.get("simulation", False),
        "source_trace_path": str(source_trace_path),
    }


def deliberation_markdown(payload: Dict[str, Any]) -> str:
    entries = payload.get("deliberation_transcript", [])
    if not entries:
        return ""
    lines = ["\n\n## Deliberation exchange\n", f"Simulation: {bool(payload.get('simulation'))}. Completed: {bool(payload.get('deliberation_complete'))}.\n"]
    for entry in entries:
        lines.extend([
            f"\n### Round {entry['round']}: {entry['phase']} — {entry['agent_id']}\n",
            f"Model: {entry.get('model')}; backend: {entry.get('backend')}; temperature: {entry.get('temperature')}; vote: {entry.get('vote')}.\n",
            f"Preferred model: {entry.get('requested_model')}; fallback: {bool(entry.get('model_fallback'))}; reason: {entry.get('model_fallback_reason', '')}.\n",
            str(entry.get("reasoning", "")) + "\n",
            "Risks: " + "; ".join(entry.get("risks", [])) + "\n",
            "Conditions: " + "; ".join(entry.get("conditions", [])) + "\n",
        ])
        if entry.get("suggestions"):
            lines.append("Suggestions (optional): " + "; ".join(entry["suggestions"]) + "\n")
        argument = entry.get("argument", {})
        if argument:
            lines.extend([
                "Claim: " + str(argument.get("claim", "")) + "\n",
                "Assumptions: " + "; ".join(argument.get("assumptions", [])) + "\n",
                "Strongest objection: " + str(argument.get("strongest_objection", "")) + "\n",
                "Decision-change condition: " + str(argument.get("change_condition", "")) + "\n",
            ])
            for evidence in argument.get("evidence", []):
                lines.append(f"Evidence ({evidence.get('source')}): {evidence.get('detail')}\n")
                quote = " ".join(str(evidence.get("quote") or "").split())
                if quote:
                    lines.append(f'Quote: "{quote}"\n')
        for response in entry.get("peer_responses", []):
            lines.append(f"Peer {response.get('peer')}, round {response.get('round')}, {response.get('stance')}: {response.get('claim')} — {response.get('reason')}\n")
        lines.extend([
            f"Review required: {bool(entry.get('review_required'))}; reason: {entry.get('review_reason', '')}.\n",
            "Vote/risk change reason: " + str(entry.get("vote_change_reason", "")) + "\n",
            "Unresolved disagreements: " + "; ".join(entry.get("unresolved_disagreements", [])) + "\n",
        ])
        for attempt in entry.get("model_attempts", []):
            lines.append(f"Model attempt: {attempt.get('model')}; status: {attempt.get('status')}; error: {attempt.get('error', '')}.\n")
    return "\n".join(lines)


def _decision_markdown(points: Dict[str, Any]) -> str:
    """What the approval settles and what is still the owner's to decide (10.15.0); empty when there is nothing."""
    from core.voting.decision_points import decision_lines
    lines = decision_lines(points)
    if not lines:
        return ""
    return ("\n## Settled and for you to decide\n\n"
            + "\n".join(line if line.startswith("- ") else f"\n**{line}**\n" for line in lines).lstrip("\n")
            + "\n\nOnly what every approving voter required, in the same terms, is settled; nothing was merged.\n")


def _next_steps_markdown(steps: Any) -> str:
    """The proposed steps before a reassessment; empty when there are none (shared with the dossier, 2026-12-16)."""
    if not steps:
        return ""
    return ("\n## Next steps before reassessment\n\n" + "\n".join(f"- {step}" for step in steps)
            + "\n\nProposed steps only; no action has been scheduled.\n")


def _left_out_markdown(counts: Any, read: Any = None) -> str:
    """A line on what was kept from the voters as not about the proposal (10.17.0) and one on the news that did not fit
    in a voter's prompt (10.50.0); empty when nothing was."""
    from core.voting.relevance import left_out_sentence, news_read_sentence
    return "".join(f"- {sentence}\n" for sentence in (left_out_sentence(counts), news_read_sentence(read)) if sentence)


def _question_markdown(question: Any) -> str:
    """The question as it was asked, in a text block whose fence no row of backticks in it can close; empty for a
    trace saved before 10.49.7, which has none."""
    text = str(question or "").strip()
    if not text:
        return ""
    fence = "`" * max(3, 1 + max((len(row) for row in re.findall("`+", text)), default=0))
    return f"\n## Question\n\n{fence}text\n{text}\n{fence}\n"


def _reason_markdown(reason: Any) -> str:
    """ARBITER's reason on one line; empty when there is none."""
    text = " ".join(str(reason or "").split())
    return f"- Reason: {text}\n" if text else ""


def _markdown(payload: Dict[str, Any]) -> str:
    votes = payload.get("votes", {})
    if isinstance(votes, dict):
        vote_lines = [f"- `{key}`: `{value.get('vote', value) if isinstance(value, dict) else value}`" for key, value in votes.items()]
    else:
        vote_lines = [f"- `{votes}`"]
    return (
        f"# Latest Verdict: {payload.get('proposal_id')}\n\n"
        f"- Version: `{payload.get('version')}`\n"
        f"- Timestamp: `{payload.get('timestamp')}`\n"
        f"- Taxonomy: `{payload.get('taxonomy')}`\n"
        f"- Confidence: `{payload.get('confidence')}`\n"
        f"- Final verdict: `{payload.get('final_verdict')}`\n"
        + _reason_markdown(payload.get("reason")) +
        f"- Terminal branch: `{payload.get('terminal_branch')}`\n"
        f"- Review triggers: `{payload.get('review_triggers')}`\n"
        f"- Source trace: `{payload.get('source_trace_path')}`\n"
        + _left_out_markdown(payload.get("context_left_out"), payload.get("context_read"))
        + _question_markdown(payload.get("query"))
        + "\n## Votes\n\n"
        + "\n".join(vote_lines)
        + "\n"
        + _next_steps_markdown(payload.get("next_steps"))
        + _decision_markdown(payload.get("decision_points") or {})
        + deliberation_markdown(payload)
    )


def export_latest_verdict(
    trace: Dict[str, Any] | None = None,
    *,
    output_dir: Path = VERDICT_DIR,
    source_trace_path: Path = SYSTEM_LOG_PATH,
) -> Dict[str, Any]:
    latest_trace = trace or read_latest_trace(source_trace_path)
    if not isinstance(latest_trace, dict) or not latest_trace:
        raise RuntimeError("No decision trace available for verdict export.")
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = _verdict_payload(latest_trace, source_trace_path)
    proposal_id = _safe_proposal_id(payload.get("proposal_id"))
    json_path = output_dir / f"latest_verdict_{proposal_id}.json"
    markdown_path = output_dir / f"latest_verdict_{proposal_id}.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    markdown_path.write_text(_markdown(payload), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path), "payload": payload}


def latest_verdict_export_status(output_dir: Path = VERDICT_DIR) -> Dict[str, Any]:
    if not output_dir.exists():
        return {"path": str(output_dir), "latest_json": None, "latest_markdown": None}
    json_files = list(output_dir.glob("latest_verdict_*.json"))
    md_files = list(output_dir.glob("latest_verdict_*.md"))
    latest_json = max(json_files, key=lambda path: path.stat().st_mtime) if json_files else None
    latest_md = max(md_files, key=lambda path: path.stat().st_mtime) if md_files else None
    return {
        "path": str(output_dir),
        "latest_json": str(latest_json) if latest_json else None,
        "latest_markdown": str(latest_md) if latest_md else None,
    }


__all__ = ["VERDICT_DIR", "export_latest_verdict", "latest_verdict_export_status"]
