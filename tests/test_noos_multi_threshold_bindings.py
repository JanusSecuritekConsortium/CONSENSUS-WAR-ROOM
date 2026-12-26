"""Synthetic regression: equal numeric sequences must not hide different threshold subjects."""
from types import SimpleNamespace

import pytest
from core.models import FinalVerdict, VoteValue
from core.voting.decision_points import decision_points


def points(*conditions):
    votes = {key: SimpleNamespace(vote=VoteValue.APPROVE, validation_errors=[],
                                 conditions=[condition], suggestions=[])
             for key, condition in zip(("RATIONALIS", "AETERNUM", "BELLATOR"), conditions)}
    return decision_points(SimpleNamespace(verdict=FinalVerdict.APPROVE, votes=votes))


@pytest.mark.parametrize("first,second", [
    ("Keep refund rate below 5% and complaint rate below 10%",
     "Keep complaint rate below 5% and refund rate below 10%"),
    ("Keep archive backups for 7 days and audit logs for 30 days",
     "Keep audit logs for 7 days and archive backups for 30 days"),
    ("Mantener las copias durante 7 dias y los registros durante 30 dias",
     "Mantener los registros durante 7 dias y las copias durante 30 dias"),
    ("Keep refunds below 5% and complaints at most 10%",
     "Keep complaints below 5% and refunds at most 10%"),
])
def test_equal_amounts_assigned_to_different_subjects_are_not_settled(first, second):
    answer = points(first, second, first)
    assert not answer["settled"]
    assert len(answer["decide"]) == 1 and "Voters differ:" in answer["decide"][0]
    assert first in answer["decide"][0] and second in answer["decide"][0]


def test_same_bindings_and_number_words_still_agree():
    first = "Keep refund rate below 5% and complaint rate below 10%"
    second = "Keep refund rate below five percent and complaint rate below ten percent."
    answer = points(first, second, first)
    assert len(answer["settled"]) == 1 and not answer["decide"]


def test_same_multi_amount_condition_remains_settled():
    item = "Retry 2 times, pause 5 seconds, cool down 2 seconds"
    answer = points(item, item, item)
    assert len(answer["settled"]) == 1 and not answer["decide"]


def test_existing_single_amount_equivalence_remains_settled():
    answer = points("Keep refund rate < 5%", "Keep refund rate below 5%", "Keep refund rate < 5%")
    assert len(answer["settled"]) == 1 and not answer["decide"]


def test_comparison_attached_to_a_different_threshold_is_not_settled():
    first = "Keep refund rate below 5% and complaint rate 10%"
    second = "Keep refund rate 5% and complaint rate below 10%"
    answer = points(first, second, first)
    assert not answer["settled"] and answer["decide"]


def test_equivalent_comparison_symbols_and_words_still_agree():
    answer = points("Keep refund rate < 5% and complaint rate <= 10%",
                    "Keep refund rate below five percent and complaint rate at most ten percent",
                    "Keep refund rate < 5% and complaint rate <= 10%")
    assert len(answer["settled"]) == 1 and not answer["decide"]
