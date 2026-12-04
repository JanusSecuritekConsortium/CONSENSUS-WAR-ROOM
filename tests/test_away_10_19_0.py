"""10.19.0: background-vote results (MCP, the phone) say what was kept from the voters; consensus_status names a
failed scheduled job; tests never touch the live model cache. Example data only; no model is called.
"""
from __future__ import annotations

import json
from pathlib import Path

LEFT_OUT = "Left out as not about the proposal: 2 background references and 40 news items."


def test_a_background_vote_result_says_what_was_left_out():
    from integrations.mcp.tribunal_job import summary
    shown = summary({"session_id": "s1", "verdict": "APPROVE", "context_left_out": {"references": 2, "news": 40}})
    assert shown["left_out"] == LEFT_OUT
    assert "left_out" not in summary({"session_id": "s1", "verdict": "APPROVE"})  # older results keep their shape
    assert "context_left_out" not in json.dumps(shown)


def test_the_phone_shows_the_line():
    from integrations.phone import page, server
    record = {"ticket": "0123456789ab", "status": "finished", "query": "Buy a kettle?",
              "result": {"verdict": "APPROVE", "confidence": 0.8, "reason": "Majority approves.", "next_steps": [],
                         "left_out": LEFT_OUT}}
    assert server._view(record)["result"]["left_out"] == LEFT_OUT
    del record["result"]["left_out"]
    assert "left_out" not in server._view(record)["result"]
    assert "item.result.left_out" in page.PAGE


def test_consensus_status_names_a_failed_job(monkeypatch):
    from core import scheduled_jobs
    from integrations.mcp import consensus_mcp_server as mcp
    monkeypatch.setattr(mcp, "msty_health", lambda arguments: {"reachable": True})
    monkeypatch.setattr(scheduled_jobs, "scheduled_jobs_check",
                        lambda: ("DEGRADED", "1 of 9 last runs failed: News feeds refresh failed at 4 Dec 16:29"))
    status = mcp.consensus_status({})
    assert status["scheduled_jobs"] == {"status": "DEGRADED",
                                        "summary": "1 of 9 last runs failed: News feeds refresh failed at 4 Dec 16:29"}

    def broken():
        raise RuntimeError("no scheduler")
    monkeypatch.setattr(scheduled_jobs, "scheduled_jobs_check", broken)
    assert mcp.consensus_status({})["scheduled_jobs"]["status"] == "DEGRADED"  # the status itself still answers


def test_tests_use_a_throwaway_model_cache():
    from core.paths import ARBITER_DIR
    from integrations.msty import api
    assert Path(ARBITER_DIR) not in Path(api.MODEL_CACHE_PATH).parents


def test_two_saves_in_the_same_clock_tick_use_different_temporary_files(tmp_path, monkeypatch):
    # On Windows time.time_ns() can return the same value twice in a row; the names must still differ.
    from integrations.msty import api, aurelius_memory as memory
    monkeypatch.setattr(memory.time, "time_ns", lambda: 1)
    monkeypatch.setattr(api.time, "time_ns", lambda: 1)
    seen = []
    real_replace = memory.os.replace
    monkeypatch.setattr(memory.os, "replace", lambda src, dst: (seen.append(src.name), real_replace(src, dst)))
    page = tmp_path / "Shared Memory.md"
    memory._replace_file(page, "a")
    memory._replace_file(page, "b")
    assert len(set(seen)) == 2 and page.read_text(encoding="utf-8") == "b"
    names = []
    real_path_replace = Path.replace
    monkeypatch.setattr(Path, "replace", lambda self, target: (names.append(self.name), real_path_replace(self, target))[1])
    api._save_model_cache({"one": 1})
    api._save_model_cache({"two": 2})
    assert len(set(names)) == 2 and json.loads(api.MODEL_CACHE_PATH.read_text(encoding="utf-8")) == {"two": 2}
