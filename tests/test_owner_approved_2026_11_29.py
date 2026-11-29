"""10.1.0: the seven proposals of the 2026-11-28 Codex review, approved by the owner on 29 Nov 2026.

One vote lock for the desktop program and background votes; a split vote with a critical risk stops at once;
web API votes run by the API's own settings and hand back their ticket quickly; a late answer is never lost;
a background vote can be cancelled; a worker that never started stops blocking after 10 minutes.
"""
from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from config.runtime import RuntimeConfig
from core import vote_lock
from core.llm.generation import SubmissionCancelled
from core.models import FinalVerdict, Vote, VoteValue
from core.voting.engine import ConsensusEngine
from core.voting.rules import ConsensusRules
from integrations.mcp import tribunal_job as job
from tests.test_tribunal_job import result

QUESTION = "Should the library open on Sundays?"
ASKS = [{"agent": "AETERNUM", "vote": "ABSTAIN", "asks": ["What does it cost?"]}]


@pytest.fixture(autouse=True)
def quiet_alerts(monkeypatch):
    import core.notify
    monkeypatch.setattr(core.notify, "questions_alert", lambda questions: None)


def start(jobs: Path, **kw):
    return job.start(QUESTION, jobs_dir=jobs, launch=lambda ticket: None, check_memory=lambda: None,
                     free_local_ai=lambda: [], **kw)


# Proposal 3 (task note 8): one lock place for the desktop program and background votes.

def test_the_desktop_program_in_dist_locks_the_repositorys_file(tmp_path, monkeypatch):
    (tmp_path / "_ARBITER").mkdir()
    (tmp_path / "dist").mkdir()
    assert vote_lock.shared_root(tmp_path / "dist") == tmp_path
    assert vote_lock.shared_root(tmp_path) == tmp_path
    lonely = tmp_path / "elsewhere" / "dist"
    lonely.mkdir(parents=True)
    assert vote_lock.shared_root(lonely) == lonely  # no repository beside it: its own folder
    monkeypatch.delenv("CONSENSUS_VOTE_LOCK", raising=False)
    import core.paths
    monkeypatch.setattr(core.paths, "SYSTEM_ROOT", tmp_path / "dist")
    desktop = vote_lock.lock_path()
    monkeypatch.setattr(core.paths, "SYSTEM_ROOT", tmp_path)
    assert desktop == vote_lock.lock_path() == tmp_path / "_ARBITER" / "memory" / "vote_in_progress.lock"


# Proposal 2 (task note 7): a split vote that ARBITER would send to the owner stops at once.

def _vote(key, value, confidence, **flags):
    return Vote(node_key=key, role=key, vote=value, confidence=confidence, reasoning="r", evidence_quality=0.8, **flags)


def _settled(votes):
    engine = ConsensusEngine(ConsensusRules(), "eva")
    return engine.rerun_check(QUESTION)(votes), engine.calculate_result(QUESTION, votes, "t").verdict


def test_a_split_with_a_review_request_over_a_critical_risk_stops_at_once():
    votes = {RATIONALIS: _vote(RATIONALIS, VoteValue.APPROVE, 0.9),
             AETERNUM: _vote(AETERNUM, VoteValue.DENY, 0.9),
             BELLATOR: _vote(BELLATOR, VoteValue.ABSTAIN, 0.7, critical_risk=True, review_required=True,
                             review_reason="Fire safety is unknown.")}
    assert _settled(votes) == (True, FinalVerdict.ESCALATE)


def test_an_unresolved_split_with_a_critical_risk_stops_at_once():
    votes = {RATIONALIS: _vote(RATIONALIS, VoteValue.APPROVE, 0.9),
             AETERNUM: _vote(AETERNUM, VoteValue.DENY, 0.9, critical_risk=True),
             BELLATOR: _vote(BELLATOR, VoteValue.ABSTAIN, 0.4)}
    settled, verdict = _settled(votes)
    assert verdict in (FinalVerdict.CAUTION, FinalVerdict.ESCALATE) and settled is True


def test_a_plain_split_still_reruns():
    votes = {RATIONALIS: _vote(RATIONALIS, VoteValue.APPROVE, 0.9), AETERNUM: _vote(AETERNUM, VoteValue.DENY, 0.9),
             BELLATOR: _vote(BELLATOR, VoteValue.ABSTAIN, 0.4)}
    assert _settled(votes)[0] is False


# Proposal 7 (task note 12): a worker that never started stops blocking after 10 minutes.

def _age(jobs: Path, ticket: str, minutes: int):
    path = jobs / f"{ticket}.json"
    record = json.loads(path.read_text())
    record["requested_at"] = (job._now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    path.write_text(json.dumps(record))


def test_a_worker_that_never_started_frees_the_tribunal_after_ten_minutes(tmp_path):
    ticket = start(tmp_path)["ticket"]
    _age(tmp_path, ticket, 5)
    assert start(tmp_path)["status"] == "busy"  # five minutes: it may still be starting
    _age(tmp_path, ticket, 11)
    record = job.status(ticket, jobs_dir=tmp_path)
    assert record["status"] == "failed" and "never started" in record["error"]
    assert start(tmp_path)["status"] == "queued"


# Proposal 5 (task note 10): an answer the API reported as received is never lost.

def test_an_answer_given_at_the_last_moment_still_counts(tmp_path, monkeypatch):
    ticket = start(tmp_path)["ticket"]
    path = tmp_path / f"{ticket}.json"
    record = job._read(path)
    import core.notify
    # The answer arrives after the vote's last look at the ticket: here the wait has no looks at all.
    monkeypatch.setattr(core.notify, "questions_alert",
                        lambda questions: job.answer(ticket, "About 300 euros a month.", jobs_dir=tmp_path))
    ask = job._asker(path, record, wait=timedelta(0), poll=0, sleep=lambda _s: None)
    assert ask(ASKS) == "About 300 euros a month."
    assert job._read(path)["owner_rounds"][0]["outcome"] == "answered"
    with pytest.raises(ValueError, match="not waiting"):  # once the vote moved on, an answer is refused, not lost
        job.answer(ticket, "Too late", jobs_dir=tmp_path)


def test_a_ticket_rename_is_retried_while_windows_reports_it_in_use(tmp_path, monkeypatch):
    target = tmp_path / "abc.json"
    calls = []
    real = Path.replace

    def replace(self, other):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(13, "The process cannot access the file")
        return real(self, other)
    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(job.time, "sleep", lambda _s: None)
    job._write(target, {"status": "running"})
    assert json.loads(target.read_text()) == {"status": "running"} and len(calls) == 3
    assert not list(tmp_path.glob("*.tmp"))


# Proposal 6 (task note 11): the owner can cancel a background vote.

def test_a_queued_vote_is_cancelled_at_once_and_never_runs(tmp_path):
    ticket = start(tmp_path)["ticket"]
    assert job.cancel(ticket, jobs_dir=tmp_path)["status"] == "cancelled"
    ran = []
    record = job.run(ticket, jobs_dir=tmp_path, deliberate=lambda q, ask_owner=None: ran.append(q))
    assert record["status"] == "cancelled" and ran == []
    assert start(tmp_path)["status"] == "queued"  # a cancelled ticket no longer holds the tribunal
    with pytest.raises(ValueError, match="not running"):
        job.cancel(ticket, jobs_dir=tmp_path)


def test_a_running_vote_stops_before_the_next_voter_and_saves_no_verdict(tmp_path):
    ticket = start(tmp_path)["ticket"]
    seen = {"turns": []}

    def deliberate(query, ask_owner=None, on_event=None):
        on_event({"type": "round_started", "round": 1, "phase": "assessment"})
        on_event({"type": "agent_started", "round": 1, "phase": "assessment", "agent_id": "BELLATOR"})
        seen["turns"].append("BELLATOR")
        seen["cancel"] = job.cancel(ticket, jobs_dir=tmp_path)
        # The voter already answering finishes; the worker's own progress write keeps the owner's request.
        on_event({"type": "vote_received", "round": 1, "phase": "assessment", "agent_id": "BELLATOR", "vote": None})
        seen["status"] = job.status(ticket, jobs_dir=tmp_path)
        on_event({"type": "agent_started", "round": 1, "phase": "assessment", "agent_id": "AETERNUM"})
        seen["turns"].append("AETERNUM")
        return result(query)
    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert seen["cancel"]["status"] == "cancelling" and "Cancelling" in seen["status"]["detail"]
    assert seen["turns"] == ["BELLATOR"]  # the next voter never started
    assert record["status"] == "cancelled" and "result" not in record
    assert job._read(tmp_path / f"{ticket}.json")["status"] == "cancelled"


def test_a_vote_waiting_for_answers_can_be_cancelled(tmp_path, monkeypatch):
    ticket = start(tmp_path)["ticket"]
    path = tmp_path / f"{ticket}.json"
    record = job._read(path)
    record["status"] = "running"
    job._write(path, record)
    import core.notify
    monkeypatch.setattr(core.notify, "questions_alert", lambda questions: job.cancel(ticket, jobs_dir=tmp_path))
    ask = job._asker(path, record, wait=timedelta(hours=1), poll=0, sleep=lambda _s: None)
    with pytest.raises(SubmissionCancelled):
        ask(ASKS)
    assert job._read(path)["owner_rounds"][0]["outcome"] == "cancelled"


def test_mcp_offers_the_cancel_tool(tmp_path, monkeypatch):
    from integrations.mcp import consensus_mcp_server as server
    assert "tribunal_cancel" in [tool["name"] for tool in server.TOOLS]
    with pytest.raises(ValueError):
        server.call_tool("tribunal_cancel", {"ticket": "abc", "extra": 1})
    monkeypatch.setattr(job, "cancel", lambda ticket: {"ticket": ticket, "status": "cancelling"})
    assert server.tribunal_cancel({"ticket": "abcdefabcdef"})["status"] == "cancelling"


# Proposals 1 and 4 (task note 6 and 9): web API votes use the API's settings and return the ticket quickly.

def _api(monkeypatch, config, records):
    from fastapi.testclient import TestClient
    from integrations.msty import api
    started = []
    monkeypatch.setattr(api, "API_TICKET_POLL_SECONDS", 0)
    monkeypatch.setattr(api, "API_TICKET_WAIT_SECONDS", 0)
    monkeypatch.setattr(job, "start", lambda query, **kw: started.append(kw) or {"status": "queued", "ticket": "abc123"})
    monkeypatch.setattr(job, "status", lambda ticket, **kw: records[0])
    return TestClient(api.create_api_app(config, DEFAULT_NODES)), started


def test_a_web_api_vote_hands_the_worker_the_apis_own_settings(monkeypatch):
    client, started = _api(monkeypatch, RuntimeConfig(backend="msty-local", majority=3, quorum=3),
                           [{"ticket": "abc123", "status": "running"}])
    client.post("/consensus", json={"query": QUESTION, "backend": "ollama"})
    settings = started[0]["options"]["settings"]
    assert (settings["majority"], settings["quorum"], settings["backend"]) == (3, 3, "ollama")
    config = job.settings_config(settings)
    assert (config.majority, config.quorum, config.backend) == (3, 3, "ollama")


def test_the_worker_votes_by_the_settings_it_was_given(monkeypatch):
    import core.tribunal
    import integrations.msty.runtime
    seen = {}

    class Runtime:
        def __init__(self, config):
            seen["config"] = config

    class Tribunal:
        def __init__(self, nodes, runtime, rules=None, theme_key=None):
            seen["rules"] = rules

        def deliberate(self, query, **kw):
            return "done"
    monkeypatch.setattr(integrations.msty.runtime, "MstyRuntime", Runtime)
    monkeypatch.setattr(core.tribunal, "Tribunal", Tribunal)
    settings = {**RuntimeConfig(majority=3).__dict__, "backend": "ollama"}
    assert job._deliberate(QUESTION, options={"settings": settings}) == "done"
    assert seen["config"].backend == "ollama" and seen["rules"].majority == 3


def test_a_long_web_api_vote_returns_its_ticket_instead_of_waiting(monkeypatch):
    client, _ = _api(monkeypatch, RuntimeConfig(backend="msty-local"), [{"ticket": "abc123", "status": "running"}])
    reply = client.post("/consensus", json={"query": QUESTION})
    assert reply.status_code == 202
    body = reply.json()
    assert body["ticket"] == "abc123" and body["status"] == "running" and "GET /consensus/abc123" in body["detail"]


def test_the_web_api_cancels_a_ticket(monkeypatch):
    client, _ = _api(monkeypatch, RuntimeConfig(backend="msty-local"), [{"ticket": "abc123", "status": "cancelled"}])
    monkeypatch.setattr(job, "cancel", lambda ticket: {"ticket": ticket, "status": "cancelling"})
    assert client.post("/consensus/abc123/cancel").json()["status"] == "cancelling"
    assert client.get("/consensus/abc123").json()["status"] == "cancelled"

    def refuse(ticket):
        raise ValueError("This vote is not running (it is finished)")
    monkeypatch.setattr(job, "cancel", refuse)
    assert client.post("/consensus/abc123/cancel").status_code == 409


# The phone page can cancel its own votes, not the owner's desktop or MCP ones.

from tests.test_phone_page import _sign_in, phone, users  # noqa: E402,F401  (pytest fixtures)


def test_the_phone_cancels_its_own_running_vote(phone) -> None:
    client, jobs_dir, _, _ = phone
    jobs_dir.mkdir(parents=True, exist_ok=True)
    running = {"status": "running", "requested_at": "2026-11-29T10:00:00+00:00", "started_at": "2026-11-29T10:00:05+00:00"}
    (jobs_dir / "aaaaaaaaaaaa.json").write_text(json.dumps({**running, "ticket": "aaaaaaaaaaaa", "query": "Rack?",
                                                             "submitted_by": "Owner"}))
    (jobs_dir / "bbbbbbbbbbbb.json").write_text(json.dumps({**running, "ticket": "bbbbbbbbbbbb", "query": "Desktop?"}))
    for ticket in ("aaaaaaaaaaaa", "bbbbbbbbbbbb"):
        (jobs_dir / f"{ticket}.alive").touch()
    assert client.post("/phone/v1/proposals/aaaaaaaaaaaa/cancel").status_code == 401
    _sign_in(client)
    assert client.post("/phone/v1/proposals/bbbbbbbbbbbb/cancel").status_code == 404
    assert client.post("/phone/v1/proposals/aaaaaaaaaaaa/cancel").json()["status"] == "cancelling"
    assert json.loads((jobs_dir / "aaaaaaaaaaaa.json").read_text())["cancel_requested"] is True
    assert client.get("/phone/v1/proposals").json()["proposals"][0]["cancelling"] is True
    assert "Cancel this vote" in client.get("/").text
