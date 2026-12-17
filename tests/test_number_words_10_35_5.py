"""10.35.5: a number written as a word still agrees when the unit is one the program does not know.

10.35.1 compares conditions with an unknown unit ("amps", "analysts") word for word. "5 amps" and "five amps" then
differed, though they said the same. The wording is now compared with numbers written as digits, as in Codex's
unpublished 10.35.4. Different unknown units still go to the owner.
"""

from __future__ import annotations

import pytest

from core.models import FinalVerdict, Vote, VoteValue
from core.voting.decision_points import decision_points


def _points(first, second):
    keys = ("RATIONALIS", "AETERNUM", "BELLATOR")
    votes = {key: Vote(node_key=key, role=key, vote=VoteValue.APPROVE, confidence=0.9, reasoning="synthetic",
                       conditions=[text]) for key, text in zip(keys, (first, second, first))}
    return decision_points(type("Result", (), {"verdict": FinalVerdict.APPROVE, "votes": votes})())


@pytest.mark.parametrize("first,second", [
    ("Hold current at 5 amps", "Hold current at five amps"),
    ("Hire 3 analysts for the desk", "Hire three analysts for the desk"),
    ("Keep 2 spare drives", "Keep two spare drives"),
    ("Stop reminders at 5% of late bookings", "Stop reminders at five percent of late bookings"),
])
def test_the_same_amount_in_words_or_digits_is_settled(first, second):
    points = _points(first, second)
    assert points["settled"] and not points["decide"]


@pytest.mark.parametrize("first,second", [
    ("Hire 3 analysts for the desk", "Hire 3 engineers for the desk"),
    ("Hire 3 analysts for the desk", "Hire four analysts for the desk"),
    ("Keep fuel at 5 fluid ounces", "Keep fuel at five fluid gallons"),
    ("Hold current at 5 amps", "Hold current at 5 milliamps"),
])
def test_different_unknown_units_or_amounts_still_go_to_the_owner(first, second):
    points = _points(first, second)
    assert not points["settled"] and points["decide"]
