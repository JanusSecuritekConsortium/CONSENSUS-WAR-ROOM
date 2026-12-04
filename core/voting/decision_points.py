"""What an approval settles and what is still the owner's to decide (owner, 4 Dec 2026).

In a demo vote the verdict was APPROVE, but the voters disagreed on whether late reminders should stop at 5% or at
10%. The verdict showed one APPROVE and a list of each voter's conditions, so it was not clear what had been agreed.
ARBITER now separates three things, without inventing a consensus:

- settled: a condition every approving voter set, in the same terms (the same numbers);
- for the owner to decide: a condition only some approving voters set, or one they set with different numbers;
- suggestions: optional ideas a voter offered (SUGGESTIONS), which no vote depends on.

Conditions are matched by their key words (core.voting.relevance); two conditions about the same thing with different
numbers are shown side by side, never merged. Only an APPROVE verdict has decision points: a denial has nothing to
carry out, and NO_CONSENSUS, CAUTION and ESCALATE already list their next steps (core.voting.follow_up).
"""
from __future__ import annotations

import re
from typing import Dict, List

from core.models import FinalVerdict, TribunalResult, VoteValue
from core.public_text import public_text
from core.voting.relevance import key_words

MAX_POINTS = 8         # of each kind, so a long list never buries the verdict
MAX_POINT_CHARS = 220  # of each condition or suggestion shown
NUMBER = re.compile(r"\d+(?:[.,]\d+)?\s*%?")


def _numbers(text: str) -> frozenset:
    return frozenset(value.replace(",", ".").replace(" ", "") for value in NUMBER.findall(text))


def _short(text: str) -> str:
    text = " ".join(public_text(text).split())
    return text if len(text) <= MAX_POINT_CHARS else text[:MAX_POINT_CHARS - 3].rstrip() + "..."


def _about_the_same(first: set, second: set) -> bool:
    """Two conditions are about the same thing when they share two key words (one, when either has only one)."""
    if not first or not second:
        return False
    return len(first & second) >= min(2, len(first), len(second))


def _groups(conditions: List[tuple]) -> List[List[tuple]]:
    """Conditions (voter, text, key words, numbers) grouped by subject; a voter's own conditions are never merged."""
    groups: List[List[tuple]] = []
    for condition in conditions:
        home = next((group for group in groups
                     if all(member[0] != condition[0] for member in group)
                     and any(_about_the_same(member[2], condition[2]) for member in group)), None)
        if home is None:
            groups.append([condition])
        else:
            home.append(condition)
    return groups


def decision_points(result: TribunalResult) -> Dict[str, List[str]]:
    """{"settled": [...], "decide": [...], "suggestions": [...]} for an APPROVE verdict; empty lists otherwise."""
    points: Dict[str, List[str]] = {"settled": [], "decide": [], "suggestions": []}
    if result is None or result.verdict != FinalVerdict.APPROVE:
        return points
    approving = [(key, vote) for key, vote in result.votes.items()
                 if vote.vote == VoteValue.APPROVE and not vote.validation_errors]
    if not approving:
        return points
    conditions = []
    for key, vote in approving:
        for text in dict.fromkeys(_short(item) for item in vote.conditions if _short(item)):
            conditions.append((key, text, key_words(text), _numbers(text)))
    voters = {key for key, _ in approving}
    for group in _groups(conditions):
        named = {member[0] for member in group}
        same_terms = len({member[3] for member in group}) == 1
        if named == voters and same_terms:
            points["settled"].append(group[0][1] + ("" if len(voters) == 1 else " (every approving voter)"))
        elif len(group) > 1 and not same_terms:
            points["decide"].append("Voters differ: " + "; ".join(f"{member[0]}: {member[1]}" for member in group))
        else:
            others = sorted(voters - named)
            points["decide"].append(f"Required by {' and '.join(sorted(named))}"
                                    + (f", not by {' and '.join(others)}" if others else "") + f": {group[0][1]}")
    for key, vote in result.votes.items():
        if vote.validation_errors:
            continue
        for text in dict.fromkeys(_short(item) for item in getattr(vote, "suggestions", []) or [] if _short(item)):
            points["suggestions"].append(f"{key}: {text}")
    return {kind: values[:MAX_POINTS] for kind, values in points.items()}


def decision_lines(points: Dict[str, List[str]]) -> List[str]:
    """Plain lines for a report or a message: what is settled, what the owner decides, optional suggestions."""
    lines: List[str] = []
    for kind, title in (("settled", "Settled"), ("decide", "For you to decide"), ("suggestions", "Suggestions (optional)")):
        if points.get(kind):
            lines.append(f"{title}:")
            lines.extend(f"- {item}" for item in points[kind])
    return lines
