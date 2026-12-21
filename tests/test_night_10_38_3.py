"""Two minor fixes of the 21 Dec 2026 review (10.38.3)."""
from __future__ import annotations

import json

import pytest

import core.memory.session as session
from core.models import NodeIdentity
from core.voting.parser import parse_vote

NODE = NodeIdentity("Logic", "RATIONALIS", "CORE", "RATIONALIS", "*", "test-model", 0.1, "Test", "Test")
FIELDS = ("CONDITIONS", "RISKS", "SUGGESTIONS")


def _json_vote(**extra):
    answer = {"VOTE": "APPROVE", "CONFIDENCE": 0.8, "EVIDENCE_QUALITY": 0.7, "CRITICAL_RISK": False, "RATIONALE": "Fine.", **extra}
    vote = parse_vote(json.dumps(answer), NODE, 1.0, "mock")
    assert not vote.validation_errors
    assert vote.confidence == 0.8
    return vote


def _text_vote(line):
    return parse_vote("VOTE: APPROVE\nCONFIDENCE: 0.8\nEVIDENCE_QUALITY: 0.7\nCRITICAL_RISK: false\nRATIONALE: Fine.\n" + line, NODE, 1.0, "mock")


@pytest.mark.parametrize("field", FIELDS)
def test_items_of_a_json_answer_stay_whole(field):
    items = ["If the backup fails, stop deployment", "Keep logs; review weekly"]
    assert getattr(_json_vote(**{field: items}), field.lower()) == items


@pytest.mark.parametrize("field", FIELDS)
def test_an_array_in_a_text_answer_stays_whole(field):
    assert getattr(_text_vote(f'{field}: ["If it fails, stop", 5, " "]'), field.lower()) == ["If it fails, stop", "5"]


@pytest.mark.parametrize("items", [["none"], [], ["", " "], [None]])
def test_empty_arrays_give_no_conditions(items):
    vote = _json_vote(CONDITIONS=items, SUGGESTIONS=items)
    assert vote.conditions == [] and vote.suggestions == []


def test_text_lists_are_still_split():
    assert _text_vote("CONDITIONS: audit, rollback").conditions == ["audit", "rollback"]
    assert _text_vote("CONDITIONS: keep 1,000 copies; audit").conditions == ["keep 1,000 copies", "audit"]
    assert _json_vote(CONDITIONS="audit, rollback").conditions == ["audit", "rollback"]
    assert _text_vote("CONDITIONS: 30").conditions == ["30"]


@pytest.fixture
def memory_path(tmp_path, monkeypatch):
    monkeypatch.setattr(session, "CONTEXT_INDEX_PATH", tmp_path / "context_index.json")
    monkeypatch.setattr(session, "log_event", lambda *args, **kwargs: None)
    return tmp_path / "session_memory.json"


@pytest.mark.parametrize("sessions", [{"a": 1}, None, "text"])
def test_a_damaged_session_list_is_backed_up_before_the_save(memory_path, sessions):
    original = json.dumps({"version": 1, "sessions": sessions}).encode()
    memory_path.write_bytes(original)
    session.upsert_session_record({"session_id": "new"}, memory_path)
    assert [item["session_id"] for item in session.load_session_memory(memory_path)["sessions"]] == ["new"]
    backups = list(memory_path.parent.glob("session_memory.corrupt.*.bak"))
    assert [item.read_bytes() for item in backups] == [original]


def test_a_missing_session_list_makes_no_backup(memory_path):
    memory_path.write_text('{"version": 1}', encoding="utf-8")
    assert session.load_session_memory(memory_path)["sessions"] == []
    session.upsert_session_record({"session_id": "new"}, memory_path)
    assert not list(memory_path.parent.glob("*.bak"))
