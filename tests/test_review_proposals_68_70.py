"""Proposals 68, 69 and 70 of the Codex review of 2026-12-13 (owner, 14 Dec 2026: "proceed with the proposals").
Example data only; no model is called and no real request leaves the machine."""
from __future__ import annotations

import asyncio
import json
import threading
import time
from pathlib import Path

import httpx
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.llm import online
from core.llm.generation import SubmissionCancelled
from core.models import FinalVerdict, Vote, VoteValue
from integrations.mcp import tribunal_job as job

QUESTION = "Should the team label the spare USB cables by length?"


def start(jobs: Path):
    return job.start(QUESTION, jobs_dir=jobs, launch=lambda ticket: None, check_memory=lambda: None,
                     free_local_ai=lambda: [])


# ---- 68: a cancel either stops the save or is refused ----------------------------------------------------------

def test_68_a_cancel_before_the_save_stops_it(tmp_path):
    ticket = start(tmp_path)["ticket"]
    saved = []

    def deliberate(query, ask_owner=None, on_event=None):
        on_event({"type": "round_completed", "round": 3, "phase": "final"})
        job.cancel(ticket, jobs_dir=tmp_path)  # arrives after the last round's check
        on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        saved.append(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "cancelled" and saved == []


def test_68_a_cancel_while_the_verdict_is_saved_is_refused(tmp_path):
    from tests.test_tribunal_job import result
    ticket = start(tmp_path)["ticket"]
    seen = {}

    def deliberate(query, ask_owner=None, on_event=None):
        on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        with pytest.raises(ValueError, match="Too late to cancel"):
            job.cancel(ticket, jobs_dir=tmp_path)
        seen["step"] = json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))["progress"]["step"]
        return result(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "finished" and not record.get("cancel_requested")
    assert seen["step"] == "saving the verdict"


def test_68_the_tribunal_asks_just_before_saving_and_a_cancel_saves_nothing(monkeypatch):
    from core import tribunal as tribunal_module
    monkeypatch.setattr(tribunal_module, "build_context_packet", lambda query, proposal_only=False:
                        {"prior_decisions_used": 0, "items": [], "summary": "None."})
    monkeypatch.setattr(tribunal_module, "log_event", lambda *a, **kw: None)
    court = tribunal_module.Tribunal(DEFAULT_NODES, runtime=object())
    monkeypatch.setattr(court.orchestrator, "cast_votes", lambda *a, **kw: {})
    monkeypatch.setattr(court.orchestrator, "attach_audit", lambda result: None)
    order = []
    monkeypatch.setattr(court, "_save_verdict", lambda result: order.append("saved"))
    for name in ("_announce_verdict", "_queue_verdict_note"):
        monkeypatch.setattr(court, name, lambda result: None)
    monkeypatch.setattr(court, "_record_session_memory", lambda *a: None)

    court.deliberate(QUESTION, on_event=lambda event: order.append(event["type"]))
    assert order[-2:] == ["verdict_saving", "saved"]

    order.clear()

    def cancel(event):
        if event["type"] == "verdict_saving":
            raise SubmissionCancelled("cancelled")

    with pytest.raises(SubmissionCancelled):
        court.deliberate(QUESTION, on_event=cancel)
    assert order == []
    court.deliberate(QUESTION, guest=True, on_event=cancel)  # a guest vote saves nothing and is not asked


# ---- 69: a cancelled online request is stopped -------------------------------------------------------------------

class _SlowTransport(httpx.AsyncBaseTransport):
    def __init__(self):
        self.started = threading.Event()
        self.stopped = threading.Event()

    async def handle_async_request(self, request):
        self.started.set()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            self.stopped.set()
            raise
        return httpx.Response(200, json={})


def test_69_cancel_stops_the_request_and_no_new_one_starts():
    transport = _SlowTransport()
    sender = online._CancellablePost(transport)
    outcome = {}

    def worker():
        try:
            sender("https://example.invalid/v1/chat", {}, {}, 60)
        except BaseException as exc:  # CancelledError is a BaseException
            outcome["error"] = exc

    thread = threading.Thread(target=worker)
    thread.start()
    assert transport.started.wait(5)
    began = time.monotonic()
    sender.cancel()
    thread.join(5)
    assert not thread.is_alive() and time.monotonic() - began < 5
    assert transport.stopped.is_set() and isinstance(outcome["error"], asyncio.CancelledError)
    with pytest.raises(asyncio.CancelledError):  # e.g. the retry without a temperature never goes out
        sender("https://example.invalid/v1/chat", {}, {}, 60)


def test_69_an_answer_still_comes_back_normally():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": True}))
    response = online._CancellablePost(transport)("https://example.invalid/v1/chat", {"a": "b"}, {"x": 1}, 10)
    assert response.status_code == 200 and response.json() == {"ok": True}


def test_69_complete_cancels_its_request_before_returning(monkeypatch):
    stopped = []

    class Sender:
        def __init__(self):
            self.cancelled = threading.Event()

        def __call__(self, url, headers, body, timeout):
            self.cancelled.wait(10)
            stopped.append(time.monotonic())
            raise asyncio.CancelledError()

        def cancel(self):
            self.cancelled.set()

    monkeypatch.setattr(online, "_CancellablePost", Sender)
    monkeypatch.setattr(online, "_api_key", lambda provider: "test-key")

    class Control:
        calls = 0

        def check(self):
            Control.calls += 1
            if Control.calls > 3:
                raise SubmissionCancelled("cancelled")

        def progress(self, *a, **kw):
            pass

    route = online.parse_route(BELLATOR, "openai:gpt-5")
    with pytest.raises(SubmissionCancelled):
        online.complete(route, "system", "prompt", control=Control())
    assert stopped  # the request had ended when complete() gave the cancel back


# ---- 70: amounts in one unit for the "Settled" lists -------------------------------------------------------------

def test_70_equal_amounts_in_other_units_agree_and_near_ones_differ():
    from core.voting.decision_points import _amounts
    assert _amounts("keep logs 1 month") == _amounts("keep logs 30 days")
    assert _amounts("keep logs 1 year") == _amounts("keep logs 12 months") == _amounts("keep logs 365 days")
    assert _amounts("retry after 1 day") == _amounts("retry after 24 hours")
    assert _amounts("cap at 1 GB") == _amounts("cap at 1024 MB")
    assert _amounts("keep logs 1 year") != _amounts("keep logs 360 days")
    assert _amounts("keep logs 1 month") != _amounts("keep logs 4 weeks")
    assert _amounts("keep logs 30 days") != _amounts("keep logs 31 days")
    assert _amounts("pay 40 euros") != _amounts("pay 40 dollars")
    assert _amounts("below 5%") != _amounts("below 5")
    assert _amounts("retry 3 times") == _amounts("retry 3 retries")


def _vote(key, condition):
    return Vote(node_key=key, role=key, vote=VoteValue.APPROVE, confidence=0.9, reasoning="ok",
                conditions=[condition], model="m")


def _points(*conditions):
    from core.voting.decision_points import decision_points
    keys = (RATIONALIS, AETERNUM, BELLATOR)
    result = type("Result", (), {"verdict": FinalVerdict.APPROVE,
                                 "votes": {key: _vote(key, text) for key, text in zip(keys, conditions)}})()
    return decision_points(result)


def test_70_one_month_and_thirty_days_are_settled_with_each_wording():
    points = _points("Keep the audit logs 1 month", "Keep the audit logs 30 days", "Keep the audit logs 30 days")
    assert points["settled"] and points["settled"][0].startswith("Every approving voter, in their own words")
    assert not any(item.startswith("Voters differ") for item in points["decide"])


def test_70_years_against_days_still_differ():
    points = _points("Keep the audit logs 30 days", "Keep the audit logs 30 years", "Keep the audit logs 30 days")
    assert not points["settled"]
    assert any(item.startswith("Voters differ") for item in points["decide"])
