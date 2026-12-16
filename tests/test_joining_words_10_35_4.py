"""10.35.4 (owner 16 Dec 2026: "Fix it here"): a small joining word after a number is not a unit.

10.35.1 made every unknown word after a number an unsupported ("literal") unit, which then needs the same
wording from every voter. Joining words such as "of" counted too, so "5% of late bookings" and "five percent of
late bookings" stopped agreeing, against the behaviour approved in 10.16.0. Real unknown units stay literal.
"""

from __future__ import annotations

import pytest

from core.models import FinalVerdict, Vote, VoteValue
from core.voting.decision_points import _NOT_UNITS, _units, decision_points


def _points(*conditions):
    keys = ("RATIONALIS", "AETERNUM", "BELLATOR")
    votes = {key: Vote(node_key=key, role=key, vote=VoteValue.APPROVE, confidence=0.9, reasoning="synthetic",
                       conditions=[text]) for key, text in zip(keys, conditions)}
    return decision_points(type("Result", (), {"verdict": FinalVerdict.APPROVE, "votes": votes})())


@pytest.mark.parametrize("word", ["of", "for", "at", "to", "in", "and", "or", "each", "before", "than"])
def test_a_joining_word_after_a_number_is_no_unit(word):
    assert _units(f"Stop reminders at 5% {word} late bookings") == ("",)
    assert _units(f"Pause the queue after 3 {word} the alerts") == ("",)


def test_the_same_percentage_written_three_ways_is_settled_again():
    points = _points("Stop reminders at 5% of late bookings", "Stop reminders at five percent of late bookings",
                     "Stop reminders at 5 per cent of late bookings")
    assert len(points["settled"]) == 1 and not points["decide"]


@pytest.mark.parametrize("first,second", [
    ("Hire 3 analysts for the desk", "Hire 3 engineers for the desk"),
    ("Keep fuel at 5 fluid ounces", "Keep fuel at 5 fluid gallons"),
    ("Stop reminders at 5% of late bookings", "Stop reminders at 6% of late bookings"),
])
def test_real_differences_are_still_for_the_owner(first, second):
    points = _points(first, second, first)
    assert not points["settled"] and points["decide"]


def test_a_joining_word_never_hides_a_unit_or_a_currency():
    assert _units("Keep 20 degrees for an hour") == ("degree",)
    assert _units("Spend $100 for staff") == ("dollar",)
    assert _units("Keep logs for 30 days") == ("day",)
    assert _units("Keep 5 of the 10 GB free") == ("", "gb")


def test_joining_words_are_not_known_units():
    from core.voting.decision_points import _unit_of
    assert not [word for word in _NOT_UNITS if _unit_of(word)]
