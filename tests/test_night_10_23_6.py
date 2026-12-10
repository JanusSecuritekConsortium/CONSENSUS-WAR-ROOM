"""10.23.6: the four minor fixes of the 10 Dec review.

1. A session-memory file that cannot be read (in use by another program, broken text) no longer stops the vote.
2. A damaged data-source cache file (broken text, or not an object) is a cache miss, not an error.
3. "Search decisions" returns nothing when nothing matches, instead of unrelated latest votes.
4. A log write that fails after the verdict no longer loses a finished vote.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import core.memory.retrieval as retrieval
import core.memory.session as session
from config.nodes import DEFAULT_NODES
from core.data_sources.cache import DataSourceCache


def _vote(session_id: str, proposal: str, day: int) -> dict:
    return {"session_id": session_id, "proposal": proposal, "verdict": "APPROVE",
            "synthesis_summary": "Approved.", "timestamp": f"2027-03-0{day}T10:00:00",
            "votes": {"BELLATOR": {"model": "mistral", "response_time": 40.0, "validation_errors": []}}}


HISTORY = [_vote("v1", "Label the spare USB cables by length", 1),
           _vote("v2", "Move the printer to the hallway shelf", 2)]


def _history(tmp_path: Path) -> Path:
    path = tmp_path / "history.json"
    path.write_text(json.dumps(HISTORY), encoding="utf-8")
    return path


# ---- 1: an unreadable session-memory file --------------------------------------------------------------------------

def _logged(monkeypatch) -> list:
    events: list = []
    monkeypatch.setattr(session, "log_event",
                        lambda kind, payload=None, level="INFO": events.append((kind, payload)))
    return events


def test_a_session_file_in_use_gives_the_history_votes(monkeypatch, tmp_path: Path) -> None:
    session_path = tmp_path / "session.json"
    session_path.write_text('{"version": 1, "sessions": []}', encoding="utf-8")
    original = Path.read_text

    def refuse(self, *args, **kwargs):
        if self == session_path:
            raise PermissionError("in use")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", refuse)
    events = _logged(monkeypatch)
    packet = retrieval.retrieve_relevant_context("Label the USB cables", session_path=session_path,
                                                 history_path=_history(tmp_path), outcomes_path=tmp_path / "o.json")
    assert [item["session_id"] for item in packet["items"]][:1] == ["v1"]
    assert session_path.exists()
    assert ("session_memory_unreadable", {"path": str(session_path), "error": "PermissionError"}) in events


def test_a_session_file_with_broken_text_stays_in_place(monkeypatch, tmp_path: Path) -> None:
    session_path = tmp_path / "session.json"
    session_path.write_bytes(b'{"sessions": ["\xff\xfe broken"]}')
    events = _logged(monkeypatch)
    packet = retrieval.retrieve_relevant_context("Label the USB cables", session_path=session_path,
                                                 history_path=_history(tmp_path), outcomes_path=tmp_path / "o.json")
    assert packet["items"] and session_path.exists()
    assert not list(tmp_path.glob("*.corrupt.*"))
    assert ("session_memory_unreadable", {"path": str(session_path), "error": "UnicodeDecodeError"}) in events


# ---- 2: a damaged data-source cache file ---------------------------------------------------------------------------

def test_a_cache_file_with_broken_text_or_no_object_is_a_miss(tmp_path: Path) -> None:
    cache = DataSourceCache(tmp_path)
    path = cache.write("gdelt", "taiwan", [{"title": "x"}])
    path.write_bytes(b'{"fetched_at": "\xff\xfe"}')
    assert cache.read("gdelt", "taiwan") is None
    path.write_text("[]", encoding="utf-8")
    assert cache.read("gdelt", "taiwan") is None
    cache.write("gdelt", "taiwan", [{"title": "x"}])
    assert cache.read("gdelt", "taiwan")["items"] == [{"title": "x"}]


# ---- 3: "search decisions" with no match ---------------------------------------------------------------------------

def test_search_decisions_returns_only_matches(monkeypatch, tmp_path: Path) -> None:
    history = _history(tmp_path)
    bound = functools.partial(retrieval.retrieve_relevant_context, session_path=tmp_path / "s.json",
                              history_path=history, outcomes_path=tmp_path / "o.json")
    monkeypatch.setattr(retrieval, "retrieve_relevant_context", bound)
    assert retrieval.search_decisions("Quarterly sourdough baking rota") == []
    assert [item["session_id"] for item in retrieval.search_decisions("printer hallway")] == ["v2"]
    filled = bound("Quarterly sourdough baking rota", latest=3)
    assert {item["session_id"] for item in filled["items"]} == {"v1", "v2"}


# ---- 4: a failed log write after the verdict -----------------------------------------------------------------------

def test_a_failed_verdict_log_keeps_the_verdict_and_the_history(monkeypatch) -> None:
    from core import tribunal as tribunal_module

    def log(kind, payload=None, level="INFO"):
        if kind in ("verdict", "session_memory_write_failed"):
            raise OSError("disk full")

    def broken_upsert(record):
        raise RuntimeError("session memory locked")

    saved: list = []
    monkeypatch.setattr(tribunal_module, "build_context_packet", lambda query, proposal_only=False:
                        {"prior_decisions_used": 0, "items": [], "summary": "None."})
    monkeypatch.setattr(tribunal_module, "log_event", log)
    monkeypatch.setattr(tribunal_module, "record_result", saved.append)
    monkeypatch.setattr(tribunal_module, "log_decision_trace", lambda result: None)
    monkeypatch.setattr(tribunal_module, "upsert_session_record", broken_upsert)
    court = tribunal_module.Tribunal(DEFAULT_NODES, runtime=object())
    monkeypatch.setattr(court.orchestrator, "cast_votes", lambda *a, **kw: {})
    monkeypatch.setattr(court.orchestrator, "attach_audit", lambda result: None)
    for name in ("_announce_verdict", "_queue_verdict_note"):
        monkeypatch.setattr(court, name, lambda result: None)
    result = court.deliberate("Should the team label the spare USB cables by length?")
    assert result is not None and result.verdict is not None
    assert saved == [result]
