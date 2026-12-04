"""10.16.0: the phone page and the web API can ask for a proposal-only vote and show what an approval settles.

Example data only; no model is called.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import identity
from core.identity import store
from integrations.mcp import tribunal_job as job
from integrations.phone import page, server

PIN = "1357-fixture"  # a test value, not anyone's real PIN


@pytest.fixture
def phone(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setattr(store, "USERS_PATH", tmp_path / "users.json")
    identity.sign_in(None)
    identity.add_operator("Tester", PIN)
    jobs_dir = tmp_path / "jobs"

    def start(question, *, jobs_dir, submitted_by, options=None):
        return job.start(question, jobs_dir=jobs_dir, launch=lambda ticket: None, check_memory=lambda: None,
                         free_local_ai=lambda: [], submitted_by=submitted_by, options=options)
    app = server.create_app(jobs_dir=jobs_dir, start=start, sleep=lambda seconds: None,
                            sessions=server.Sessions(clock=lambda: 1000.0))
    client = TestClient(app)
    assert client.post("/phone/v1/login", json={"name": "Tester", "pin": PIN}).status_code == 200
    yield client, jobs_dir
    identity.sign_in(None)


def _record(jobs_dir: Path, ticket: str) -> dict:
    return json.loads((jobs_dir / f"{ticket}.json").read_text(encoding="utf-8"))


def test_the_phone_can_ask_for_a_proposal_only_vote(phone):
    client, jobs_dir = phone
    only = client.post("/phone/v1/proposals", json={"question": "Buy a kettle?", "proposal_only": True}).json()
    record = _record(jobs_dir, only["ticket"])
    assert record["options"] == {"proposal_only": True}
    record["status"] = "finished"  # one vote at a time: let the next one start
    (jobs_dir / f"{only['ticket']}.json").write_text(json.dumps(record), encoding="utf-8")
    plain = client.post("/phone/v1/proposals", json={"question": "Buy a teapot?"}).json()
    assert "options" not in _record(jobs_dir, plain["ticket"])  # the default is unchanged


def test_the_phone_shows_what_an_approval_settles(phone):
    client, jobs_dir = phone
    ticket = client.post("/phone/v1/proposals", json={"question": "Buy a kettle?"}).json()["ticket"]
    record = _record(jobs_dir, ticket)
    points = {"settled": ["Descale it monthly (every approving voter)"], "decide": ["Voters differ: A: 1 L; B: 2 L"],
              "suggestions": []}
    record.update(status="finished", result={"verdict": "APPROVE", "confidence": 0.8, "reason": "Majority approves.",
                                             "next_steps": [], "decision_points": points, "votes": {}})
    (jobs_dir / f"{ticket}.json").write_text(json.dumps(record), encoding="utf-8")
    shown = next(item for item in client.get("/phone/v1/proposals").json()["proposals"] if item["ticket"] == ticket)
    assert shown["result"]["decision_points"] == points
    assert "raw_response" not in json.dumps(shown)


def test_the_page_draws_the_lists_and_sends_the_choice():
    html = page.PAGE
    assert 'id="proposalOnly"' in html and "proposal_only" in html
    assert "decision_points" in html and "For you to decide" in html and "Next steps:" in html


def test_the_web_api_passes_proposal_only_to_a_real_vote():
    import inspect
    from integrations.msty import api
    assert api.ConsensusRequest(query="Buy a kettle?").proposal_only is False
    assert api.ConsensusRequest(query="Buy a kettle?", proposal_only=True).proposal_only is True
    source = inspect.getsource(api)
    assert 'proposal_only=request.proposal_only' in source and '{"proposal_only": True} if proposal_only' in source


# ---- numbers written as words; words that say nothing about a subject ------------------------------------------------

def _approve(conditions_by_voter):
    from config.names import AETERNUM, BELLATOR, RATIONALIS
    from config.nodes import DEFAULT_NODES
    from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
    votes = {key: Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Reasoned", conditions=list(items))
             for key, items in zip((RATIONALIS, AETERNUM, BELLATOR), conditions_by_voter)}
    return TribunalResult("Buy a kettle?", FinalVerdict.APPROVE, .9, "Approved.", votes, {}, True, [], "s", "military")


def test_different_numbers_written_as_words_are_never_settled():
    from core.voting.decision_points import decision_points
    points = decision_points(_approve([["Stop reminders after three missed payments"],
                                       ["Stop reminders after five missed payments"],
                                       ["Stop reminders after three missed payments"]]))
    assert not points["settled"]
    assert points["decide"][0].startswith("Voters differ:") and "five" in points["decide"][0]


def test_the_same_number_written_two_ways_is_settled():
    from core.voting.decision_points import decision_points
    points = decision_points(_approve([["Stop reminders at 5% of late bookings"],
                                       ["Stop reminders at five percent of late bookings"],
                                       ["Stop reminders at 5 per cent of late bookings"]]))
    assert len(points["settled"]) == 1 and not points["decide"]


def test_number_words_and_hedges_are_not_subject_words():
    from core.voting.relevance import key_words, materially_related
    question = "Will Houthi attacks on Red Sea shipping resume in the next three months?"
    assert key_words(question) == {"attack", "houthi", "month", "resum", "ship"}
    assert not materially_related({"title": "Agency adds three known exploited flaws after attacks"}, question)
    assert materially_related({"title": "Houthi attacks on shipping in the Red Sea resume"}, question)
    assert {"likely", "given", "recent"}.isdisjoint(key_words("Is it likely, given recent events, that prices rise?"))
