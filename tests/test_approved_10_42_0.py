"""10.42.0: proposals 100 (b), 105 and 106 (owner, 23 Dec 2026) and a fix of the 23 Dec review. Examples are made up."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import shutil
import subprocess

import pytest

from config.names import BELLATOR
from config.nodes import DEFAULT_NODES
from core.llm.backends import ProviderRequestError
from core.memory import context as memory_context
from core.memory import outcomes
from core.memory.retrieval import retrieve_relevant_context
from core.models import VoteValue
from core.voting.arguments import evidence_source_ids
from core.voting.evidence import supplied_passages
from core.voting.orchestrator import VotingOrchestrator
from core.voting.parser import parse_vote
from integrations.mcp import consensus_mcp_server as server
from integrations.mcp import tribunal_job as job
from integrations.phone import page
from integrations.phone.server import _view
from tests.test_cut_off_retry import BACKUP, CUT, GOOD, MAIN, local  # noqa: F401 (a fixture)
from tests.test_night_10_38_4 import FAKE_PAGE, _load_tickets


def _voted(value):
    return {"vote": value, "model": "real-model", "response_time": 60.0}


# ---- 23 Dec review, fix 1: CAUTION decided neither way --------------------------------------------------

@pytest.mark.parametrize("result", ["good", "bad"])
def test_a_followed_caution_scores_nobody_but_still_waits_for_an_outcome(tmp_path, result):
    history, store = tmp_path / "history.json", tmp_path / "outcomes.json"
    history.write_text(json.dumps([{"session_id": "s1", "query": "Paint the greenhouse?", "verdict": "CAUTION",
                                    "timestamp": "2026-12-01T10:00:00",
                                    "votes": {"RATIONALIS": _voted("APPROVE"), "AETERNUM": _voted("DENY"),
                                              "BELLATOR": _voted("ABSTAIN")}}]), encoding="utf-8")
    now = datetime(2026, 12, 23, tzinfo=timezone.utc)
    assert [i["session_id"] for i in outcomes.pending_outcomes(path=store, history_path=history, now=now)] == ["s1"]
    outcomes.record_outcome("s1", followed=True, result=result, path=store, history_path=history)
    assert outcomes.track_record(path=store, history_path=history) == {}


# ---- 100 (b): each model gets its own one correction ----------------------------------------------------

def test_the_backup_gets_its_own_correction(local):  # noqa: F811
    run, calls = local
    text, execution = run(["no format", "no format", "no format", GOOD])
    assert text == GOOD
    assert [model for model, _ in calls] == [MAIN, MAIN, BACKUP, BACKUP]
    assert "PREVIOUS ANSWER WAS REJECTED" in calls[3][1] and "PREVIOUS ANSWER WAS REJECTED" not in calls[2][1]
    assert [bool(attempt.get("correction")) for attempt in execution["model_attempts"]] == [False, True, False, True]


def test_a_model_never_gets_a_second_correction(local):  # noqa: F811
    run, calls = local
    with pytest.raises(ProviderRequestError):
        run(["no format", ProviderRequestError(CUT), "no format", ProviderRequestError(CUT), GOOD])
    assert [model for model, _ in calls] == [MAIN, MAIN, BACKUP, BACKUP]


# ---- 105 (a): the voters get only earlier votes about the proposal --------------------------------------

QUESTION = "Should the team replace the greenhouse heating with a pellet stove?"


def _history(tmp_path, *proposals):
    path = tmp_path / "history.json"
    path.write_text(json.dumps([
        {"session_id": f"s{n}", "query": text, "verdict": "APPROVE", "reason": "Three voters agreed.",
         "timestamp": f"2026-12-{n + 1:02d}T10:00:00", "votes": {"BELLATOR": _voted("APPROVE")}}
        for n, text in enumerate(proposals)]), encoding="utf-8")
    return {"history_path": path, "session_path": tmp_path / "none.json", "outcomes_path": tmp_path / "outcomes.json"}


def test_only_related_earlier_votes_and_no_fill_in(tmp_path):
    # Three newer votes share more common words with the question than the related one does.
    noise = "Should the team replace the {} with a small one, should the team wait?"
    stores = _history(tmp_path, "Insulate the greenhouse before buying a stove?", *(noise.format(x) for x in ("van", "sign", "desk")))
    assert [i["session_id"] for i in retrieve_relevant_context(QUESTION, related_only=True, **stores)["items"]] == ["s0"]
    assert "s0" not in [i["session_id"] for i in retrieve_relevant_context(QUESTION, **stores)["items"]]  # as before
    nothing = retrieve_relevant_context("Buy a sailing boat in Valencia?", related_only=True, **stores)
    assert (nothing["items"], nothing["prior_decisions_used"]) == ([], 0)
    assert len(retrieve_relevant_context("Buy a sailing boat in Valencia?", **stores)["items"]) == 3


def test_a_question_without_key_words_gets_no_unrelated_votes(tmp_path):
    stores = _history(tmp_path, "Insulate the greenhouse?", "Buy a van?")
    assert retrieve_relevant_context("Do it?", related_only=True, **stores)["items"] == []


def test_the_voters_packet_asks_for_related_votes_only(monkeypatch):
    seen = {}
    monkeypatch.setattr(memory_context, "retrieve_relevant_context", lambda query, **kw: seen.update(kw) or {"items": []})
    monkeypatch.setattr(memory_context, "shared_brain_context", lambda: {})
    monkeypatch.setattr(memory_context, "_reference_search", lambda query: (None, 0))
    memory_context.build_context_packet(QUESTION)
    assert seen["related_only"] is True


# ---- 105 (b): an earlier vote cited without a quote is dropped, the answer kept -------------------------

EARLIER = "Earlier vote: Insulate the greenhouse? Verdict: APPROVE. Three voters agreed."


def _context():
    context = {"require_traceable_argument": True, "deliberation": {"phase": "assessment"}, "memory_context": {"items": [
        {"source": "decision:s1", "text": EARLIER}, {"source": "https://example.org/stoves", "text": "Pellet stoves need a flue."}]}}
    context["evidence_passages"] = supplied_passages(QUESTION, context)
    context["evidence_source_ids"] = evidence_source_ids(context)
    return context


def _answer(*evidence, vote="APPROVE"):
    argument = {"claim": "It works.", "strongest_objection": "Cost.", "change_condition": "A quote.",
                "assumptions": ["Pellets stay available"], "evidence": list(evidence)}
    raw = (f"VOTE: {vote}\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.6\nCRITICAL_RISK: false\nRATIONALE: fine\nRISKS: none\n"
           f"CONDITIONS: none\nARGUMENT: {json.dumps(argument)}\nPEER_RESPONSES: []\nREVIEW_REQUIRED: false\n"
           "REVIEW_REASON:\nVOTE_CHANGE_REASON:\nUNRESOLVED_DISAGREEMENTS: []")
    return parse_vote(raw, DEFAULT_NODES[BELLATOR], 0.1, "fixture", _context())


PROPOSAL = {"source": "proposal", "detail": "what is asked"}
UNQUOTED = {"source": "decision:s1", "detail": "a similar case"}


@pytest.mark.parametrize("cited", [UNQUOTED, {**UNQUOTED, "source": "s1"}])
def test_the_citation_is_dropped_and_the_vote_kept(cited):
    vote = _answer(cited, PROPOSAL)
    assert (vote.validation_errors, vote.vote, vote.evidence_quality) == ([], VoteValue.APPROVE, 0.6)
    assert vote.argument["evidence"] == [PROPOSAL]
    assert [(a["source"], a.get("dropped", False)) for a in vote.evidence_audit] == [("decision:s1", True), ("proposal", False)]
    shown = VotingOrchestrator._discussion_view(vote)
    assert "decision:s1" not in json.dumps(shown) and len(shown["evidence_audit"]) == 1


@pytest.mark.parametrize("evidence, problem", [
    ([UNQUOTED], "needs a short exact quote"),
    ([{**UNQUOTED, "quote": "Four voters agreed"}, PROPOSAL], "does not match"),
    ([{"source": "https://example.org/stoves", "detail": "a flue"}, PROPOSAL], "needs a short exact quote"),
    ([UNQUOTED, {"source": "https://example.org/stoves", "detail": "a flue"}], "needs a short exact quote"),
    ([{**UNQUOTED, "detail": " "}, PROPOSAL], "invalid argument evidence entry"),
    ([UNQUOTED, PROPOSAL, {"source": "made-up", "detail": "x"}], "source not supplied"),
])
def test_every_other_fault_is_still_refused(evidence, problem):
    vote = _answer(*evidence)
    assert vote.vote == VoteValue.ABSTAIN and any(problem in error for error in vote.validation_errors)


def test_a_quoted_earlier_vote_stays():
    vote = _answer({**UNQUOTED, "quote": "Three voters agreed"}, PROPOSAL)
    assert len(vote.argument["evidence"]) == 2 and not any(a.get("dropped") for a in vote.evidence_audit)


# ---- 106: an answer belongs to the questions it was written for -----------------------------------------

ASKS = [{"agent": "RATIONALIS", "vote": "ABSTAIN", "asks": ["How large is it?"]}]


def _two_waits(tmp_path, monkeypatch, second):
    """Two sets of questions on one ticket; `second(ticket, old id, new id)` acts at the second."""
    import core.notify
    monkeypatch.setattr(core.notify, "questions_alert", lambda questions: None)
    ticket = "aaaaaaaaaaaa"
    path = tmp_path / f"{ticket}.json"
    record = {"ticket": ticket, "status": "running", "query": "q", "requested_at": job._now().isoformat()}
    job._write(path, record)
    path.with_suffix(".alive").touch()
    ids = []

    def owner(_seconds):
        shown = job.status(ticket, jobs_dir=tmp_path)
        if shown["status"] != "awaiting_answers":
            return
        ids.append(shown["question_set"])
        if len(ids) == 1:
            job.answer(ticket, "first", question_set=ids[0], jobs_dir=tmp_path)
        else:
            second(ticket, *ids)
    ask = job._asker(path, record, wait=timedelta(seconds=30), poll=0, sleep=owner)
    replies = [ask(ASKS)]
    assert "question_set" not in job._read(path)
    return [*replies, ask(ASKS)]


@pytest.mark.parametrize("number", [True, False])
def test_an_old_answer_is_refused_and_a_new_one_taken(tmp_path, monkeypatch, number):
    def second(ticket, old, new):
        assert old != new
        for kind in ({"text": "late"}, {"stop": True}):
            with pytest.raises(ValueError, match="already answered; press Refresh"):
                job.answer(ticket, question_set=old, jobs_dir=tmp_path, **kind)
        job.answer(ticket, "second", jobs_dir=tmp_path, **({"question_set": new} if number else {}))
    assert _two_waits(tmp_path, monkeypatch, second) == ["first", "second"]


def test_claude_and_codex_may_send_the_number(monkeypatch):
    calls = []
    monkeypatch.setattr(job, "answer", lambda ticket, text, **kw: calls.append(kw) or {})
    server.tribunal_answer({"ticket": "a" * 12, "answer": "x", "question_set": "q1"})
    server.tribunal_answer({"ticket": "a" * 12, "answer": "x"})
    assert [call["question_set"] for call in calls] == ["q1", None]
    with pytest.raises(ValueError):
        server.tribunal_answer({"ticket": "a" * 12, "question_set": 3})


def test_the_phone_gets_and_returns_the_number():
    waiting = {"ticket": "a", "status": "awaiting_answers", "questions": ASKS, "question_set": "q1"}
    assert _view(waiting)["question_set"] == "q1"
    assert "question_set" not in _view({**waiting, "status": "running"})
    assert "{...body, question_set: item.question_set}" in page.PAGE
    assert "box.dataset.questionSet = item.question_set || ''" in page.PAGE


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_typed_text_returns_only_under_the_same_questions(tmp_path):
    setup, _, _ = FAKE_PAGE.partition("(async () => {")
    script = tmp_path / "page.js"
    script.write_text(_load_tickets() + setup + """
(async () => {
  const same = boxFor('a', 'mine'), other = boxFor('b', 'old text');
  same.dataset.questionSet = 'q1'; other.dataset.questionSet = 'q1';
  list.boxes = [same, other];
  reply = {ok: true, status: 200, data: {proposals: [{ticket: 'a', asks: true, question_set: 'q1'}, {ticket: 'b', asks: true, question_set: 'q2'}]}};
  await loadTickets(); console.log(JSON.stringify(shown()));
})();
""", encoding="utf-8")
    run = subprocess.run([shutil.which("node"), str(script)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout) == [["a", "mine"], ["b", ""]]
