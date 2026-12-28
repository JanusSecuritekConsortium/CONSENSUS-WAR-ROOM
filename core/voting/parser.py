from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from core.models import NodeIdentity, Vote, VoteValue


def _fold_json_fields(raw: str) -> str:
    """Accept complete pretty-printed JSON without relaxing field validation."""
    pattern = re.compile(r"^[ \t]*(ARGUMENT|PEER_RESPONSES|UNRESOLVED_DISAGREEMENTS)\s*:\s*", re.I | re.M)
    normalized = raw
    for match in reversed(list(pattern.finditer(raw))):
        try:
            value, end = json.JSONDecoder().raw_decode(raw[match.end():])
        except ValueError:
            continue
        normalized = normalized[:match.start()] + match.group(1) + ": " + json.dumps(value) + normalized[match.end() + end:]
    return normalized


# A voter's last chance (owner, 1 Dec 2026: "Do all of them"). In the test vote of 1 Dec AETERNUM's first answer
# left out a peer in every round after the first, and in round 6 its corrected answer still quoted a peer's claim
# inexactly, so the whole vote ended after 3 hours 20 minutes. When the corrected answer is wrong only in its peer
# responses, the vote is kept without the faulty ones; the turn records what was dropped.
PEER_RESPONSE_ERRORS = frozenset({
    "invalid peer response identity or round", "peer response must quote a supplied peer claim",
    "invalid peer response stance", "peer response needs reason", "must address each peer in the latest completed round",
})
KEEP_WITHOUT_BAD_PEER_RESPONSES = "keep_vote_without_bad_peer_responses"


def only_peer_response_problems(errors: List[str]) -> bool:
    return bool(errors) and all(error in PEER_RESPONSE_ERRORS for error in errors)


VOTE_FIELDS = ("VOTE", "RESULT", "CONFIDENCE", "EVIDENCE_QUALITY", "CRITICAL_RISK", "LOW_STAKES", "RATIONALE", "REASONING", "RISKS",
               "CONDITIONS", "SUGGESTIONS", "ARGUMENT", "PEER_RESPONSES", "REVIEW_REQUIRED", "REVIEW_REASON", "VOTE_CHANGE_REASON",
               "UNRESOLVED_DISAGREEMENTS")
_ONLY_QUOTES = " \t\r\n\"'`“”‘’«»"


# A closed text, then perhaps a semicolon standing before the next comma or closing bracket.
_STRAY_SEMICOLON = re.compile(r'("(?:[^"\\]|\\.)*")(?:\s*;(?=\s*[,\]}]))?', re.S)


def _json_object(text: str) -> Any:
    """The JSON value `text` starts with; ValueError if it cannot be read.

    Proposal 120 (owner, 26 Dec 2026: "Yes, include them"): the voters are asked to end items with semicolons, and a
    backup wrote `"...";,` inside JSON, so every field was lost. When the text cannot be read, such semicolons are
    taken out and it is tried once more. A semicolon inside a text is never touched."""
    try:
        return json.JSONDecoder().raw_decode(text)[0]
    except ValueError:
        return json.JSONDecoder().raw_decode(_STRAY_SEMICOLON.sub(r"\1", text))[0]


def _from_json_answer(raw: str) -> str:
    """Rewrite an answer given as one JSON object ({"VOTE": ..., "CONFIDENCE": ...}) into the field lines.

    Gemma 3 answers this way; the fields and their checks stay exactly the same.
    """
    if re.search(r"^\s*(VOTE|RESULT)\s*:", raw, re.I | re.M):
        return raw
    start = raw.find("{")
    if start < 0:
        return raw
    try:
        value = _json_object(raw[start:])
    except ValueError:
        return raw
    if not isinstance(value, dict):
        return raw
    fields = {str(key).strip().upper(): item for key, item in value.items()}
    if "VOTE" not in fields and "RESULT" not in fields:
        return raw
    lines = []
    for name in VOTE_FIELDS:
        if name not in fields:
            continue
        item = fields[name]
        if name in {"ARGUMENT", "PEER_RESPONSES", "UNRESOLVED_DISAGREEMENTS"}:
            text = json.dumps(item)
        elif isinstance(item, bool):
            text = "true" if item else "false"
        elif isinstance(item, list) and name in {"RISKS", "CONDITIONS", "SUGGESTIONS"}:
            text = json.dumps([" ".join(str(part).split()) for part in item])  # read back whole by list_items
        else:
            text = " ".join(str(item).split()) if item is not None else ""
        lines.append(f"{name}: {text}")
    return "\n".join(lines)


def drop_unquoted_earlier_votes(argument: Any, audits: List[Dict[str, Any]], context: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Take an earlier vote cited without a quote out of the argument and mark its audit `dropped`; returns the audits.

    Proposal 105 (owner, 23 Dec 2026: "Yes, both parts"): 51 of the 76 failed answers since 10 Dec had this fault, and
    the last three votes without a verdict ended on it. Only when another evidence entry passes every check on its own
    (the proposal counts); otherwise nothing changes and the answer is refused as before. A made-up quote, a missing
    quote from any other source and every other fault are still refused."""
    from core.voting.arguments import DECISION_SOURCE, evidence_source_ids

    evidence = argument.get("evidence") if isinstance(argument, dict) else None
    if not isinstance(evidence, list):
        return audits
    if not any(audit["anchor"] == "missing_quote" for audit in audits):
        return audits
    allowed = set(evidence_source_ids(context))
    entries = [item for item in evidence if isinstance(item, dict)]  # audit_evidence audits exactly these, in order
    sound = {index for index, item in enumerate(entries)
             if isinstance(item.get("detail"), str) and item["detail"].strip()
             and isinstance(item.get("source"), str) and item["source"] in allowed}
    unquoted = {index for index in sound if audits[index]["anchor"] == "missing_quote"
                and entries[index]["source"].startswith(DECISION_SOURCE)}  # the missing quote is its only fault
    if not unquoted or not any(audits[index]["anchor"] in ("matched", "not_quoted") for index in sound):
        return audits
    removed = {id(entries[index]) for index in unquoted}
    argument["evidence"] = [item for item in evidence if id(item) not in removed]
    return [{**audit, "dropped": True} if index in unquoted else audit for index, audit in enumerate(audits)]


def parse_vote(raw: str, node: NodeIdentity, elapsed: float, backend_name: str, context: Optional[Dict[str, Any]] = None) -> Vote:
    vote = VoteValue.ABSTAIN
    confidence = 0.5
    evidence_quality: Optional[float] = None
    critical_risk: Optional[bool] = None
    low_stakes = False
    reasoning_lines: List[str] = []
    risks: List[str] = []
    conditions: List[str] = []
    suggestions: List[str] = []  # optional (10.15.0): a model that leaves the line out is not refused
    validation_errors: List[str] = []
    active_field: Optional[str] = None
    saw_vote = False
    saw_confidence = False
    structured: Dict[str, Any] = {}
    json_fields = {"ARGUMENT": dict, "PEER_RESPONSES": list, "UNRESOLVED_DISAGREEMENTS": list}

    for line in _fold_json_fields(_from_json_answer(raw)).splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("`" * 3):
            continue  # some models wrap the whole answer in a code block; the fence carries no field

        match = re.match(
            r"^(VOTE|RESULT|CONFIDENCE|EVIDENCE_QUALITY|CRITICAL_RISK|LOW_STAKES|RATIONALE|REASONING|RISKS|CONDITIONS|SUGGESTIONS|ARGUMENT|PEER_RESPONSES|REVIEW_REQUIRED|REVIEW_REASON|VOTE_CHANGE_REASON|UNRESOLVED_DISAGREEMENTS)\s*:\s*(.*)$",
            stripped,
            re.I,
        )
        if match:
            active_field = match.group(1).upper()
            value = match.group(2).strip()
        else:
            value = stripped

        if active_field in {"VOTE", "RESULT"}:
            saw_vote = True
            upper = value.upper()
            for candidate in (VoteValue.APPROVE, VoteValue.DENY, VoteValue.ABSTAIN):
                if candidate.value == upper:
                    vote = candidate
                    break
            else:
                validation_errors.append(f"invalid or arbiter-only vote result: {value}")
        elif active_field == "CONFIDENCE":
            saw_confidence = True
            parsed_confidence = parse_unit_float(value)
            if parsed_confidence is None:
                validation_errors.append(f"invalid confidence: {value}")
            else:
                confidence = parsed_confidence
        elif active_field == "EVIDENCE_QUALITY":
            evidence_quality = parse_unit_float(value)
            if evidence_quality is None:
                validation_errors.append(f"invalid evidence_quality: {value}")
        elif active_field == "CRITICAL_RISK":
            critical_risk = parse_bool(value)
            if critical_risk is None:
                validation_errors.append(f"invalid critical_risk: {value}")
        elif active_field == "LOW_STAKES":
            # Optional (10.8.0): a missing or unreadable value only keeps the normal evidence bar.
            low_stakes = parse_bool(value) is True
        elif active_field in {"RATIONALE", "REASONING"}:
            reasoning_lines.append(value)
        elif active_field == "RISKS":
            # "RISKS: none" is no risk (10.49.4), as for the two lists below; it was shown as "Risk: none".
            risks.extend(item for item in list_items(value) if not is_empty_item(item))
        elif active_field == "CONDITIONS":
            # "CONDITIONS: none" is no condition (10.20.0; on 5 Dec it was listed as one for the owner to decide)
            conditions.extend(item for item in list_items(value) if not is_empty_item(item))
        elif active_field == "SUGGESTIONS":
            suggestions.extend(item for item in list_items(value) if not is_empty_item(item))
        elif active_field in json_fields:
            try:
                parsed = json.loads(value)
                if not isinstance(parsed, json_fields[active_field]):
                    raise ValueError("wrong JSON type")
                if active_field == "PEER_RESPONSES" and any(not isinstance(item, dict) for item in parsed):
                    raise ValueError("peer responses must be objects")
                if active_field == "UNRESOLVED_DISAGREEMENTS" and any(not isinstance(item, str) or not item.strip() for item in parsed):
                    raise ValueError("disagreements must be strings")
                structured[active_field] = parsed
            except (ValueError, TypeError):
                validation_errors.append(f"invalid {active_field.lower()} JSON")
        elif active_field == "REVIEW_REQUIRED":
            parsed = parse_bool(value)
            if parsed is None:
                validation_errors.append("invalid review_required")
            else:
                structured[active_field] = parsed
        elif active_field in {"REVIEW_REASON", "VOTE_CHANGE_REASON"}:
            # `REVIEW_REASON: ""` is a voter with nothing to say, not a reason (night vote of 27 Dec 2026).
            structured[active_field] = value if value.strip(_ONLY_QUOTES) else ""

    if not reasoning_lines:
        validation_errors.append("missing rationale")
        reasoning_lines = ["No explicit reasoning was returned by the model."]

    if not saw_vote:
        validation_errors.append("missing vote result")
    if not saw_confidence:
        validation_errors.append("missing confidence")
    if evidence_quality is None:
        validation_errors.append("missing evidence_quality")
    if critical_risk is None:
        validation_errors.append("missing critical_risk")

    argument_fields = {
        "argument": structured.get("ARGUMENT", {}), "peer_responses": structured.get("PEER_RESPONSES", []),
        "review_required": structured.get("REVIEW_REQUIRED", False), "review_reason": structured.get("REVIEW_REASON", ""),
        "vote_change_reason": structured.get("VOTE_CHANGE_REASON", ""), "unresolved_disagreements": structured.get("UNRESOLVED_DISAGREEMENTS", []),
    }
    if context:  # an earlier vote cited by its bare number is read as decision:<id> (10.20.0, proposal 40)
        from core.voting.arguments import name_earlier_votes
        name_earlier_votes(argument_fields["argument"], context)
    ignored_replies = 0
    if (context or {}).get("require_traceable_argument") and (context or {}).get("deliberation", {}).get("phase", "assessment") == "assessment":
        # Round 1 has nobody to reply to, so a reply list means nothing there; it is left out instead of costing the
        # vote (proposal 119, owner 26 Dec 2026: "Yes, include them"). The orchestrator logs it.
        ignored_replies = len(argument_fields["peer_responses"])
        argument_fields["peer_responses"] = []
    from core.voting.evidence import audit_evidence, passage_start
    evidence_audit = audit_evidence(argument_fields["argument"], context or {})
    if (context or {}).get("require_traceable_argument"):
        evidence_audit = drop_unquoted_earlier_votes(argument_fields["argument"], evidence_audit, context or {})
        from core.voting.arguments import validate_argument
        for field in ("ARGUMENT", "PEER_RESPONSES", "REVIEW_REQUIRED", "REVIEW_REASON", "VOTE_CHANGE_REASON", "UNRESOLVED_DISAGREEMENTS"):
            if field not in structured:
                validation_errors.append(f"missing {field.lower()}")
        draft = Vote(node.codename, node.role, vote, confidence, " ".join(reasoning_lines), evidence_quality=evidence_quality or 0.0, critical_risk=bool(critical_risk), **argument_fields)
        validation_errors.extend(validate_argument(draft, context or {}))
    if (context or {}).get("require_traceable_argument"):
        for audit in evidence_audit:
            if audit.get("dropped"):
                continue
            if audit["anchor"] == "mismatch":
                validation_errors.append("evidence quote does not match supplied passage")
            elif audit["anchor"] == "missing_quote":
                # Name the field and show where the passage starts: in the test vote of 3 Dec 2026 both voters told
                # only "needs a short exact quote" put the quote inside detail and were refused again (10.10.2).
                start = passage_start(audit["source"], context or {})
                validation_errors.append(
                    f"evidence from {audit['source']} needs a short exact quote from its supplied passage: copy a few of "
                    "its words exactly into a separate \"quote\" field of that evidence entry"
                    + (f" (its text in evidence_passages begins \"{start}\")" if start else ""))
            elif audit["anchor"] == "passage_unavailable":
                # Owner decision (28 Nov 2026): a quote from a source CONSENSUS never supplied cannot be checked,
                # so it is refused like a wrong quote (one correction, then the answer fails).
                validation_errors.append(f"evidence quotes {audit['source'] or 'an unnamed source'}, but no passage from that "
                                         "source was supplied; quote only supplied passages, or cite without a quote")
    if (context or {}).get(KEEP_WITHOUT_BAD_PEER_RESPONSES) and only_peer_response_problems(validation_errors):
        from core.voting.arguments import valid_peer_responses
        draft = Vote(node.codename, node.role, vote, confidence, "", peer_responses=argument_fields["peer_responses"])
        argument_fields["peer_responses"] = valid_peer_responses(draft, context or {})
        validation_errors = []
    if validation_errors:
        return Vote(
            node_key=node.codename,
            role=node.role,
            vote=VoteValue.ABSTAIN,
            confidence=0.0,
            reasoning="Malformed vote coerced to ABSTAIN: " + "; ".join(validation_errors),
            evidence_quality=0.0,
            critical_risk=False,
            validation_errors=validation_errors,
            risks=risks,
            conditions=conditions,
            suggestions=suggestions,
            model=node.model if backend_name != "mock" else "mock",
            response_time=elapsed,
            raw_response=raw,
            evidence_audit=evidence_audit,
            **{**argument_fields, "argument": {}, "peer_responses": [], "unresolved_disagreements": []},
        )

    accepted = Vote(
        node_key=node.codename,
        role=node.role,
        vote=vote,
        confidence=confidence,
        reasoning=" ".join(reasoning_lines).strip(),
        evidence_quality=evidence_quality,
        critical_risk=critical_risk,
        risks=risks,
        conditions=conditions,
        suggestions=suggestions,
        model=node.model if backend_name != "mock" else "mock",
        response_time=elapsed,
        raw_response=raw,
        evidence_audit=evidence_audit,
        # A step with a critical risk or a request for human review is never low-stakes, whatever the voter wrote.
        low_stakes=low_stakes and not critical_risk and not argument_fields["review_required"],
        **argument_fields,
    )
    accepted.first_round_replies_ignored = ignored_replies  # for the log only, not part of the saved vote
    return accepted


EMPTY_ITEMS = {"none", "n/a", "na", "empty", "nothing", "no conditions", "no condition", "no suggestions",
               "not applicable", "ninguna", "ninguno", "nada", "-"}


def is_empty_item(item: str) -> bool:
    """A list item that only says the list is empty ("none", "N/A.", "Ninguna")."""
    return " ".join(str(item).lower().strip(" .;:-\t").split()) in EMPTY_ITEMS


# Dashes that open a list item. Directly before an amount ("-5 C", "-.5%", "-$5") a dash is a minus sign.
_BULLET = re.compile(r"-+(?!(?:[€$£¥]\s?)?[.,]?\d)")


def _item_text(item: str) -> str:
    """One list item without its bullet and separators. A minus sign stays (10.49.4): "-5 C maximum" was saved as
    "5 C maximum"."""
    item = item.rstrip(" -;\t").lstrip(" ;\t")
    while True:
        bullet = _BULLET.match(item)
        if not bullet:
            return item
        item = item[bullet.end():].lstrip(" ;\t")


def list_items(value: str) -> List[str]:
    """The items of a RISKS, CONDITIONS or SUGGESTIONS value.

    A JSON array keeps each item whole: "If the backup fails, stop deployment" was cut at its comma into an
    unconditional "stop deployment" (10.38.3). Anything else is a list separated by semicolons, or by commas when
    it has no semicolon (split_list).
    """
    try:
        parsed = json.loads(value)
    except ValueError:
        return split_list(value)
    if not isinstance(parsed, list) or any(isinstance(item, bool) or not isinstance(item, (str, int, float)) for item in parsed):
        return split_list(value)
    items = (_item_text(" ".join(str(item).split())) for item in parsed)
    return [item for item in items if item]


def split_list(value: str) -> List[str]:
    """The items of a text list. The prompt asks for a semicolon after each item, so a line with a semicolon is split
    only there and "If the backup fails, stop deployment;" stays one condition (proposal 104, owner 23 Dec 2026:
    "Yes, do 104"). A line without one is an older-style list separated by commas."""
    # A comma between two digits ("1,000", "2,5%") belongs to the number, not the list.
    separator = r";" if ";" in value else r"(?<!\d),|,(?!\d)"
    return [item for item in map(_item_text, re.split(separator, value)) if item]


_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_EXPONENT = re.compile(r"(?<![\w.,])(?:\d+(?:\.\d+)?|\.\d+)[eE][+-]?\d+(?![\w.])")


def parse_unit_float(value: str) -> Optional[float]:
    # "2e-1" was read as its last digit, 1.0, so an unsure voter counted as fully sure (proposal 101, owner 23 Dec
    # 2026: "all of the above"). A number with an exponent is first written out in full.
    value = _EXPONENT.sub(lambda number: format(float(number.group()), ".12f"), value)
    numbers = _NUMBER.findall(value)
    if any("," in number for number in numbers):
        # "CONFIDENCE: 0,85" was read as 0 and accepted, so a confident voter could fall below the quorum
        # (proposal 53, owner: "The first six", 11 Dec 2026). One number written with a decimal comma is read as
        # its value; any other number with a comma between digits is refused, which costs one correction.
        if len(numbers) != 1:
            return None
        value = value.replace(numbers[0], numbers[0].replace(",", "."), 1)
    found = re.search(r"(?<![\w.])([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*(%)?(?!\w|\.\d)", value)
    if not found:
        return None
    token = found.group(1)
    parsed = float(token) / 100.0 if found.group(2) else float(token)
    if parsed < 0.0 or parsed > 1.0:
        return None
    return parsed


def parse_bool(value: str) -> Optional[bool]:
    normalized = value.strip().lower()
    if normalized in {"true", "yes", "y", "1", "critical", "present"}:
        return True
    if normalized in {"false", "no", "n", "0", "none", "absent"}:
        return False
    return None
