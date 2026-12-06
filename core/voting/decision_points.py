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
# Numbers written as words (10.16.0): "after three missed payments" and "after five missed payments" have the same
# key words, and with only digits compared they counted as the same condition, an invented agreement. "One", "un"
# and "una" are left out: they are mostly articles or pronouns.
NUMBER_WORDS = {
    "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40",
    "fifty": "50", "hundred": "100", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7",
    "ocho": "8", "nueve": "9", "diez": "10", "once": "11", "doce": "12", "quince": "15", "veinte": "20",
    "treinta": "30", "cincuenta": "50", "cien": "100",
}
_NUMBER_WORD = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.I)
_PERCENT_WORD = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:percent|per cent|por ciento)\b", re.I)


def _numbers(text: str) -> frozenset:
    """The numbers a condition sets: digits or number words, with "percent" read as %."""
    text = _NUMBER_WORD.sub(lambda match: NUMBER_WORDS[match.group(1).lower()], text)
    text = _PERCENT_WORD.sub(lambda match: match.group(1) + "%", text)
    return frozenset(value.replace(",", ".").replace(" ", "") for value in NUMBER.findall(text))


def _full(text: str) -> str:
    """The whole public text on one line: compared in full, so a difference past the shown part still counts."""
    return " ".join(public_text(text).split())


def _short(text: str) -> str:
    text = _full(text)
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
        for full in dict.fromkeys(_full(item) for item in vote.conditions if _full(item)):
            conditions.append((key, _short(full), key_words(full), _numbers(full)))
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
        for full in dict.fromkeys(_full(item) for item in getattr(vote, "suggestions", []) or [] if _full(item)):
            points["suggestions"].append(f"{key}: {_short(full)}")
    return {kind: values[:MAX_POINTS] for kind, values in points.items()}


def decision_lines(points: Dict[str, List[str]]) -> List[str]:
    """Plain lines for a report or a message: what is settled, what the owner decides, optional suggestions."""
    lines: List[str] = []
    for kind, title in (("settled", "Settled"), ("decide", "For you to decide"), ("suggestions", "Suggestions (optional)")):
        if points.get(kind):
            lines.append(f"{title}:")
            lines.extend(f"- {item}" for item in points[kind])
    return lines
