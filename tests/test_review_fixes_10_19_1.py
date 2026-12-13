"""10.19.1: the five minor fixes of the Codex review of 2026-12-04. Example data only; no model is called."""
from __future__ import annotations

import json
import time

import pytest

from config.names import BELLATOR
from config.nodes import DEFAULT_NODES
from config.runtime import RuntimeConfig
from core.llm import online
from integrations.mcp import tribunal_job as job
from integrations.msty.runtime import MstyRuntime
from tests.test_online_models import KEY, _deliberate, _local_provider, clean  # noqa: F401  (autouse fixture)

LEFT_OUT = "Left out as not about the proposal: 2 background references and 40 news items."


def test_msty_live_context_carries_the_decision_lists(monkeypatch):
    from fastapi.testclient import TestClient
    from integrations.msty import api
    monkeypatch.setattr(api, "API_TICKET_POLL_SECONDS", 0)
    monkeypatch.setattr(api, "API_TICKET_WAIT_SECONDS", 0)
    result = {"session_id": "s1", "verdict": "APPROVE", "confidence": 0.8, "reason": "Majority approves.",
              "votes": {}, "review_triggers": [], "next_steps": ["Check the warranty"],
              "decision_points": {"settled": ["Under 50 euros"], "for_you": ["Colour"]}, "left_out": LEFT_OUT}
    record = {"ticket": "abc123", "status": "finished", "result": result}
    monkeypatch.setattr(job, "start", lambda query, **kw: {"status": "queued", "ticket": "abc123"})
    monkeypatch.setattr(job, "status", lambda ticket, **kw: record)
    client = TestClient(api.create_api_app(RuntimeConfig(backend="msty-local"), DEFAULT_NODES))
    reply = client.post("/msty/live-context", json={"query": "Buy a kettle?", "backend": "msty-local"}).json()
    assert reply["verdict"] == "APPROVE"
    assert reply["next_steps"] == ["Check the warranty"]
    assert reply["decision_points"] == result["decision_points"]
    assert reply["left_out"] == LEFT_OUT
    del result["left_out"]
    assert "left_out" not in client.post("/msty/live-context", json={"query": "Buy a kettle?",
                                                                     "backend": "msty-local"}).json()


@pytest.mark.parametrize("requested", [True, False])
def test_a_cancel_during_the_last_answer_stops_before_the_verdict(tmp_path, requested):
    from core.llm.generation import SubmissionCancelled
    path = tmp_path / "abcdefabcdef.json"
    record = {"ticket": "abcdefabcdef", "status": "running", **({"cancel_requested": True} if requested else {})}
    path.write_text(json.dumps(record), encoding="utf-8")
    note = job._progress(path, dict(record))
    event = {"type": "round_completed", "round": 3, "phase": "final"}
    if requested:
        with pytest.raises(SubmissionCancelled):
            note(event)
    else:
        note(event)
        assert json.loads(path.read_text(encoding="utf-8"))["progress"]["step"] == "round completed"


def test_a_scheduled_job_that_cannot_be_read_is_not_shown_as_fine():
    from core import scheduled_jobs
    assert "Get-ScheduledTaskInfo -ErrorAction Stop" in scheduled_jobs._SCRIPT
    # A missing job set still gives no error; since 10.29.0 (proposal 50) only "not found" is quiet.
    assert "Get-ScheduledTask -TaskPath '\\CONSENSUS\\' -ErrorAction Stop" in scheduled_jobs._SCRIPT
    assert "ObjectNotFound" in scheduled_jobs._SCRIPT


def test_a_failed_online_route_records_the_time_it_lost(monkeypatch):
    monkeypatch.setenv(online.ENV_PREFIX + BELLATOR, "deepseek:deepseek-chat")
    monkeypatch.setenv("DEEPSEEK_API_KEY", KEY)
    _local_provider(monkeypatch, [])

    def slow_failure(*args, **kwargs):
        time.sleep(0.03)
        raise online.OnlineModelError("DeepSeek could not be reached")
    monkeypatch.setattr(online, "complete", slow_failure)
    transcript = _deliberate(MstyRuntime(RuntimeConfig(base_model="base")))
    first = next(turn for turn in transcript if turn["agent_id"] == BELLATOR)["model_attempts"][0]
    assert first["status"] == "failed" and first["model"] == "deepseek:deepseek-chat"
    assert first["response_time"] >= 0.02


def test_vote_timing_counts_a_failed_online_route_as_lost_time():
    from tools.vote_timing import vote_timings

    def line(kind, ts, **payload):
        return json.dumps({"timestamp": ts, "event_type": kind, "payload": payload})
    log = [line("proposal", "2026-12-05T01:00:00", session_id="v1", query="Buy a kettle?"),
           line("deliberation_turn", "2026-12-05T01:20:00", session_id="v1", round=1, phase="assessment",
                agent_id="BELLATOR", model="local-24b", backend="msty-llama-cpp", status="completed",
                model_attempts=[{"model": "deepseek:deepseek-chat", "backend": "online", "status": "failed",
                                 "response_time": 900},
                                {"model": "local-24b", "backend": "msty-llama-cpp", "status": "completed",
                                 "response_time": 300}]),
           line("verdict", "2026-12-05T01:30:00", session_id="v1", verdict="APPROVE")]
    vote = vote_timings(log)[0]
    assert vote["lost_minutes"] == 15.0 and vote["answers"][0]["refused"] == 1


def test_the_phone_page_recovers_from_a_lost_connection():
    from integrations.phone import page
    script = page.PAGE.split("const api = async", 1)[1].split("const note =", 1)[0]
    assert "try {" in script and "} catch (error) {" in script
    assert "No connection to the PC. Press Refresh to see whether the vote started." in script
    assert "status: 0" in script
