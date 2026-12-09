"""10.23.3: the three minor fixes of the 9 Dec review.

1. "At least" and "at most" include the limit, so "at least 5%" and "above 5%" are different conditions.
2. A history file that cannot be read (in use by another program, broken text) no longer stops the vote.
3. The boot screen counts only real votes: an attempt no real model answered is not a vote.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

import core.memory.retrieval as retrieval
import tools.eva_boot_dummy as dummy
from core.voting.decision_points import _comparisons, decision_points
from tests.test_night_10_20_2 import _approve
from ui.boot import editions


# ---- 1: "at least" and "at most" include the limit ---------------------------------------------------------------

@pytest.mark.parametrize("first, second", [
    ("Keep refund rate at least 5%", "Keep refund rate above 5%"),
    ("Keep refund rate at most 5%", "Keep refund rate below 5%"),
    ("Keep refund rate al menos 5%", "Keep refund rate más de 5%"),
])
def test_an_inclusive_limit_differs_from_a_strict_one(first, second):
    points = decision_points(_approve([first], [second], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")


@pytest.mark.parametrize("first, second", [
    ("Keep refund rate at least 5%", "Keep refund rate >= 5%"),
    ("Keep refund rate at most 5%", "Keep refund rate ≤ 5%"),
    ("Keep refund rate al menos 5%", "Keep refund rate ≥ 5%"),
])
def test_an_inclusive_limit_matches_its_sign(first, second):
    points = decision_points(_approve([first], [second], [first]))
    assert len(points["settled"]) == 1 and not points["decide"]


def test_the_words_map_to_inclusive_signs():
    assert _comparisons("at least 2, at most 3") == (">=", "<=")


# ---- 2: an unreadable history file --------------------------------------------------------------------------------

def _logged(monkeypatch) -> list:
    events: list = []
    monkeypatch.setattr(retrieval, "log_event", lambda kind, payload=None, level="INFO": events.append((kind, payload)))
    return events


def test_a_history_file_in_use_gives_no_earlier_votes(monkeypatch, tmp_path: Path) -> None:
    history = tmp_path / "history.json"
    history.write_text("[]", encoding="utf-8")
    original = Path.read_text

    def refuse(self, *args, **kwargs):
        if self == history:
            raise PermissionError("in use")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", refuse)
    events = _logged(monkeypatch)
    result = retrieval.retrieve_relevant_context("Add a backup drive", history_path=history,
                                                 session_path=tmp_path / "s.json", outcomes_path=tmp_path / "o.json")
    assert not result.get("items")
    assert ("history_unreadable", {"error": "PermissionError"}) in events


def test_a_history_file_with_broken_text_gives_no_earlier_votes(monkeypatch, tmp_path: Path) -> None:
    history = tmp_path / "history.json"
    history.write_bytes(b'[{"proposal": "\xff\xfe broken"}]')
    events = _logged(monkeypatch)
    result = retrieval.retrieve_relevant_context("Add a backup drive", history_path=history,
                                                 session_path=tmp_path / "s.json", outcomes_path=tmp_path / "o.json")
    assert not result.get("items")
    assert ("history_unreadable", {"error": "UnicodeDecodeError"}) in events


# ---- 3: only real votes on the boot screen -------------------------------------------------------------------------

REAL = {"verdict": "APPROVE", "timestamp": "2027-03-01T10:00:00",
        "votes": {"BELLATOR": {"model": "mistral", "response_time": 40.0, "validation_errors": []}}}
FAILED = {"verdict": "NO_CONSENSUS", "timestamp": "2027-03-03T10:00:00",
          "votes": {"BELLATOR": {"model": "mistral", "response_time": 2.0,
                                 "validation_errors": ["runtime_failure: unreachable"]}}}


def test_the_vote_record_skips_an_attempt_no_model_answered(tmp_path: Path) -> None:
    history = tmp_path / "history.json"
    history.write_text(json.dumps([REAL, FAILED]), encoding="utf-8")
    record = dummy.capture_vote_record(history, today=date(2027, 3, 5))
    assert record.recent_votes == 1 and record.last_verdict == "APPROVE" and record.last_day == date(2027, 3, 1)


def test_the_editions_skip_an_attempt_no_model_answered() -> None:
    assert editions._real_votes([REAL, FAILED]) == [(date(2027, 3, 1), "APPROVE")]
