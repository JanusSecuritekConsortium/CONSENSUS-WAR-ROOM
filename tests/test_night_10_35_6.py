"""10.35.6 (night run of 17 Dec, parked until the owner said "Release them"): the three minor fixes of the 2026-12-16 Codex review."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.export.dossier import build_dossier_payload, export_dossier
from core.memory import outcomes
from core.memory.retrieval import retrieve_relevant_context
from core.proposals.store import create_proposal, update_proposal


def _vote(value):
    return {"vote": value, "model": "test-model", "response_time": 4.0}


def _decision(session_id, query, timestamp, verdict="APPROVE"):
    return {
        "session_id": session_id,
        "query": query,
        "proposal": query,
        "verdict": verdict,
        "timestamp": timestamp,
        "votes": {"RATIONALIS": _vote("APPROVE"), "AETERNUM": _vote("APPROVE"), "BELLATOR": _vote("DENY")},
    }


# 1. Saving an outcome never erases the earlier ones.

@pytest.fixture
def outcome_paths(tmp_path):
    history = tmp_path / "history.json"
    history.write_text(json.dumps([_decision("backup", "Move the backups", "2026-10-01T10:00:00")]), encoding="utf-8")
    return tmp_path / "outcomes.json", history


def test_damaged_outcome_store_refuses_and_keeps_its_bytes(outcome_paths):
    store, history = outcome_paths
    damaged = b'{"older": {"followed": true, "result": "good"'
    store.write_bytes(damaged)
    with pytest.raises(RuntimeError, match="Outcome store is unreadable"):
        outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert store.read_bytes() == damaged


def test_outcome_store_that_is_not_a_dict_refuses(outcome_paths):
    store, history = outcome_paths
    store.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Outcome store is unreadable"):
        outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert store.read_text(encoding="utf-8") == "[1, 2]"


def test_locked_outcome_store_refuses_and_keeps_its_bytes(outcome_paths):
    store, history = outcome_paths
    original = json.dumps({"older": {"followed": True, "result": "good"}}).encode("utf-8")
    store.write_bytes(original)
    real_read = Path.read_text

    def read_text(self, *args, **kwargs):
        if self == store:
            raise PermissionError("sharing violation")
        return real_read(self, *args, **kwargs)

    with mock.patch.object(Path, "read_text", read_text):
        with pytest.raises(RuntimeError, match="Outcome store is unreadable"):
            outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert store.read_bytes() == original


def test_missing_outcome_store_records_the_first_outcome(outcome_paths):
    store, history = outcome_paths
    outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history, now="t")
    assert outcomes.load_outcomes(store)["backup"]["result"] == "good"


def test_existing_outcomes_are_kept_when_one_is_added(outcome_paths):
    store, history = outcome_paths
    store.write_text(json.dumps({"older": {"followed": True, "result": "bad"}}), encoding="utf-8")
    outcomes.record_outcome("backup", followed=True, result="good", path=store, history_path=history)
    assert set(outcomes.load_outcomes(store)) == {"older", "backup"}


def test_readers_stay_lenient(tmp_path):
    store = tmp_path / "outcomes.json"
    store.write_text("{broken", encoding="utf-8")
    assert outcomes.load_outcomes(store) == {}


# 2. The latest-votes fill-in takes the newest votes from both stores.

def _stores(tmp_path, sessions, history):
    session_path = tmp_path / "session_memory.json"
    history_path = tmp_path / "decision_history.json"
    session_path.write_text(json.dumps({"version": 1, "sessions": sessions}), encoding="utf-8")
    history_path.write_text(json.dumps(history), encoding="utf-8")
    return dict(session_path=session_path, history_path=history_path, outcomes_path=tmp_path / "outcomes.json")


HISTORY = [
    _decision("h1", "Paint the hallway", "2026-12-01T10:00:00"),
    _decision("h2", "Water the garden", "2026-12-02T10:00:00"),
    _decision("h3", "Sort the bookshelf", "2026-12-03T10:00:00"),
    _decision("h4", "Clean the windows", "2026-12-04T10:00:00"),
]


def _ids(items):
    return {item["session_id"] for item in items["items"]}


def test_newer_session_vote_is_among_the_fill_ins(tmp_path):
    newer = _decision("s-new", "Oil the bicycle chain", "2026-12-10T10:00:00")
    paths = _stores(tmp_path, [newer], HISTORY)
    items = retrieve_relevant_context("zzzz unrelated words", limit=3, latest=3, **paths)
    assert "s-new" in _ids(items)
    assert _ids(items) == {"s-new", "h4", "h3"}


def test_identical_stores_give_the_same_fill_ins_as_before(tmp_path):
    paths = _stores(tmp_path, HISTORY, HISTORY)
    items = retrieve_relevant_context("zzzz unrelated words", limit=3, latest=3, **paths)
    # Before the fix: the tail of [*sessions, *history], i.e. the last three history entries.
    assert _ids(items) == {"h2", "h3", "h4"}


def test_excluded_vote_is_still_left_out(tmp_path):
    newer = _decision("s-new", "Oil the bicycle chain", "2026-12-10T10:00:00")
    paths = _stores(tmp_path, [newer], HISTORY)
    items = retrieve_relevant_context("zzzz unrelated words", limit=3, latest=3, exclude=["s-new"], **paths)
    assert "s-new" not in _ids(items)
    assert _ids(items) == {"h4", "h3", "h2"}


def test_votes_without_a_timestamp_come_last(tmp_path):
    undated = {k: v for k, v in _decision("s-undated", "Fix the gate", "").items() if k != "timestamp"}
    paths = _stores(tmp_path, [undated], HISTORY)
    items = retrieve_relevant_context("zzzz unrelated words", limit=3, latest=3, **paths)
    assert "s-undated" not in _ids(items)


# 3. Dossiers keep next steps and the settled / for-you-to-decide lists.

def _dossier_with(tmp_path, verdict_extra):
    history = tmp_path / "proposal_history.jsonl"
    verdict_path = tmp_path / "verdict.json"
    verdict_path.write_text(json.dumps({"final_verdict": "CONDITIONAL_APPROVAL", **verdict_extra}), encoding="utf-8")
    proposal = create_proposal(title="Briefing", body="Submitted content", source="manual", status="SUBMITTED", path=history)
    update_proposal(proposal["proposal_id"], path=history, linked_verdict_export_json=str(verdict_path))
    payload = build_dossier_payload(proposal["proposal_id"], history_path=history)
    exported = export_dossier(proposal["proposal_id"], output_dir=tmp_path / "dossiers", history_path=history)
    return payload, Path(exported["markdown_path"]).read_text(encoding="utf-8")


def test_dossier_keeps_next_steps_and_decision_points(tmp_path):
    points = {"settled": ["Keep logs for 30 days"], "decide": ["How often to review the logs"]}
    payload, markdown = _dossier_with(tmp_path, {"next_steps": ["Ask the vendor for a quote"], "decision_points": points})
    assert payload["decision"]["next_steps"] == ["Ask the vendor for a quote"]
    assert payload["decision"]["decision_points"] == points
    assert "Next steps before reassessment" in markdown
    assert "- Ask the vendor for a quote" in markdown
    assert "**Settled:**" in markdown and "- Keep logs for 30 days" in markdown
    assert "**For you to decide:**" in markdown and "- How often to review the logs" in markdown
    assert markdown.index("Next steps before reassessment") < markdown.index("## Monolith Votes")


def test_dossier_without_them_prints_neither(tmp_path):
    payload, markdown = _dossier_with(tmp_path, {})
    assert payload["decision"]["next_steps"] == []
    assert payload["decision"]["decision_points"] == {}
    assert "Next steps before reassessment" not in markdown
    assert "Settled and for you to decide" not in markdown
    assert "## Monolith Votes" in markdown
