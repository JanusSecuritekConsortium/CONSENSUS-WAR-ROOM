"""10.24.1: the three minor fixes of the 11 Dec review.

1. Saving a vote no longer wipes a session-memory file it could not read.
2. The start-up memory warning measures the models on the server the health check reached.
3. Recording an outcome uses a unique temporary file and leaves none behind.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import core.memory.session as session
from core.memory import outcomes


# ---- 1: an unreadable session-memory file is not replaced on save --------------------------------------------------

def test_saving_does_not_replace_an_unreadable_session_file(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(session, "log_event", lambda *args, **kwargs: None)
    path = tmp_path / "session.json"
    original = b'{"version": 1, "sessions": [{"session_id": "old", "note": "\xff\xfe"}]}'
    path.write_bytes(original)
    with pytest.raises(session.SessionMemoryError) as raised:
        session.upsert_session_record({"session_id": "new"}, path)
    assert "UnicodeDecodeError" in str(raised.value)
    assert path.read_bytes() == original
    # Reading for retrieval stays tolerant.
    assert session.load_session_memory(path)["sessions"] == []


def test_saving_a_readable_session_file_still_updates_it(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(session, "log_event", lambda *args, **kwargs: None)
    monkeypatch.setattr(session, "rebuild_context_index", lambda memory, path=None: {})
    path = tmp_path / "session.json"
    path.write_text(json.dumps({"version": 1, "sessions": [{"session_id": "old"}]}), encoding="utf-8")
    session.upsert_session_record({"session_id": "new"}, path)
    ids = [item["session_id"] for item in json.loads(path.read_text(encoding="utf-8"))["sessions"]]
    assert ids == ["old", "new"]


# ---- 2: the start-up memory warning asks the server that answered --------------------------------------------------

def test_voter_models_asks_the_given_server(monkeypatch) -> None:
    from config.runtime import RuntimeConfig
    from integrations.mcp import tribunal_job
    from integrations.msty import api

    asked: list[str] = []
    monkeypatch.setattr(api, "resolve_provider_base_url", lambda config: "http://requested")
    monkeypatch.setattr(api, "model_file_sizes", lambda url: asked.append(url) or {})
    _voters, _sizes, base_url = tribunal_job.voter_models(config=RuntimeConfig(), base_url="http://x")
    assert asked == ["http://x"] and base_url == "http://x"
    tribunal_job.voter_models(config=RuntimeConfig())
    assert asked[-1] == "http://requested"


def test_memory_need_passes_the_health_checks_address(monkeypatch) -> None:
    from integrations.mcp import tribunal_job
    from integrations.msty import api
    from tools import boot

    seen: list = []

    def voter_models(**kwargs):
        seen.append(kwargs.get("base_url"))
        return {"AETERNUM": [("big.gguf", 2**30)]}, {"big.gguf": 2**30}, kwargs.get("base_url")

    monkeypatch.setattr(tribunal_job, "voter_models", voter_models)
    monkeypatch.setattr(api, "loaded_models", lambda url: [])
    need = boot.BootProviderCheck.memory_need({"provider": {"base_url": "http://fallback:9"}})
    assert seen == ["http://fallback:9"] and need["agent"] == "AETERNUM"


# ---- 3: outcomes use a unique temporary file ----------------------------------------------------------------------

def test_recording_outcomes_keeps_both_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    history = tmp_path / "history.json"
    history.write_text(json.dumps([
        {"session_id": sid, "proposal": "Tidy the shelf", "verdict": "APPROVE", "synthesis_summary": "Approved.",
         "timestamp": "2027-03-01T10:00:00", "votes": {"BELLATOR": {"model": "m", "response_time": 1.0}}}
        for sid in ("a1", "b2")]), encoding="utf-8")
    path = tmp_path / "memory" / "outcomes.json"
    outcomes.record_outcome("a1", followed=True, result="good", path=path, history_path=history)
    outcomes.record_outcome("b2", followed=False, result="bad", path=path, history_path=history)
    assert set(outcomes.load_outcomes(path)) == {"a1", "b2"}
    assert not list(path.parent.glob("*.tmp"))
