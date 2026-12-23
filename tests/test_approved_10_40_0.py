"""10.40.0: three proposals the owner approved on 23 Dec 2026 ("proceed with proposals 90, 97 and 84 too").

84: a voter is right when it voted with a followed verdict that turned out good, or against one that turned out bad.
90: with personal sharing off, a vote with an online voter gives no voter the owner's earlier votes.
97: an earlier approval is recalled with its conditions. Example decisions are made up.
"""
from __future__ import annotations

import json

import pytest

from config.names import RATIONALIS
from config.nodes import DEFAULT_NODES
from core.llm import online
from core.memory import outcomes
from core.memory.retrieval import DECISION_CONDITIONS_CHARS, DECISION_PASSAGE_CHARS, decision_passage, retrieve_relevant_context
from core.voting.orchestrator import VotingOrchestrator
from integrations.msty import api
from integrations.msty.runtime import MstyRuntime, RuntimeConfig
from tests.test_online_models import KEY, _local_provider, _vote

EARLIER = "Should the greenhouse be painted green?"


# ---- 84: the track record --------------------------------------------------------------------------------------

def _voted(value):
    return {"vote": value, "model": "real-model", "response_time": 60.0}


def _record(tmp_path, verdict, result, followed=True):
    history, store = tmp_path / "history.json", tmp_path / "outcomes.json"
    history.write_text(json.dumps([{"session_id": "s1", "query": EARLIER, "verdict": verdict,
                                    "timestamp": "2026-12-01T10:00:00",
                                    "votes": {"RATIONALIS": _voted("DENY"), "AETERNUM": _voted("DENY"),
                                              "BELLATOR": _voted("APPROVE")}}]), encoding="utf-8")
    outcomes.record_outcome("s1", followed=followed, result=result, path=store, history_path=history)
    return outcomes.track_record(path=store, history_path=history)


@pytest.mark.parametrize("verdict, result, denier_right", [
    ("DENY", "good", True), ("DENY", "bad", False), ("DENIED", "good", True),
    ("APPROVE", "good", False), ("APPROVE", "bad", True), ("CONDITIONAL_APPROVAL", "good", False)])
def test_84_right_means_with_a_good_verdict_or_against_a_bad_one(tmp_path, verdict, result, denier_right):
    record = _record(tmp_path, verdict, result)
    right, wrong = {"right": 1, "wrong": 0}, {"right": 0, "wrong": 1}
    assert record["RATIONALIS"] == record["AETERNUM"] == (right if denier_right else wrong)
    assert record["BELLATOR"] == (wrong if denier_right else right)


@pytest.mark.parametrize("verdict, result, followed", [
    ("NO_CONSENSUS", "good", True), ("ESCALATE", "bad", True), ("DENY", "mixed", True), ("DENY", "good", False)])
def test_84_what_has_no_clear_side_is_not_counted(tmp_path, verdict, result, followed):
    assert _record(tmp_path, verdict, result, followed) == {}


def test_84_the_tool_explains_the_same_rule():
    from integrations.mcp import consensus_mcp_server as server
    text = next(tool["description"] for tool in server.TOOLS if tool["name"] == "tribunal_track_record")
    assert "voting with one that turned out good, or against one that turned out bad" in text


# ---- 97: an earlier approval keeps its conditions --------------------------------------------------------------

POINTS = {"settled": ["run a 30-day pilot first (every approving voter)"],
          "decide": ["Required by BELLATOR, not by AETERNUM and RATIONALIS: use outdoor paint"], "suggestions": ["AETERNUM: ask twice"]}
VOTE = {"proposal": EARLIER, "verdict": "APPROVE", "summary": "APPROVE received 3 qualified votes."}


def test_97_the_passage_holds_the_conditions_before_the_vote_counts():
    text = decision_passage({**VOTE, "decision_points": POINTS})
    assert text == (f"Earlier vote: {EARLIER} Verdict: APPROVE. Conditions agreed: run a 30-day pilot first (every "
                    "approving voter). Conditions left for the owner to decide: Required by BELLATOR, not by AETERNUM and "
                    "RATIONALIS: use outdoor paint. APPROVE received 3 qualified votes.")
    assert "ask twice" not in text  # a suggestion binds nobody


@pytest.mark.parametrize("points", [None, {}, {"settled": [], "decide": [], "suggestions": ["x: y"]}, "damaged",
                                    {"settled": None, "decide": "damaged"}])
def test_97_a_vote_without_conditions_reads_as_before(points):
    assert decision_passage({**VOTE, "decision_points": points}) == \
        f"Earlier vote: {EARLIER} Verdict: APPROVE. APPROVE received 3 qualified votes."


def test_97_conditions_that_do_not_fit_are_counted_never_cut_in_silence():
    many = {"settled": [], "decide": [f"condition {number} " + "about the paint " * 9 for number in range(6)]}
    text = decision_passage({**VOTE, "decision_points": many})
    assert "condition 0 " in text and "condition 5 " not in text
    shown = sum(f"condition {number} " in text for number in range(6))
    assert f"(and {6 - shown} more conditions not shown)" in text and "3 qualified votes" in text
    assert len(text) <= DECISION_PASSAGE_CHARS
    one = decision_passage({**VOTE, "decision_points": {"settled": ["paint " * 200], "decide": []}})
    assert "[...]" in one and len(one) < DECISION_CONDITIONS_CHARS + 250


def _stores(tmp_path, session, history):
    (tmp_path / "sessions.json").write_text(json.dumps({"version": 1, "sessions": session}), encoding="utf-8")
    (tmp_path / "history.json").write_text(json.dumps(history), encoding="utf-8")
    return dict(session_path=tmp_path / "sessions.json", history_path=tmp_path / "history.json",
                outcomes_path=tmp_path / "outcomes.json")


@pytest.mark.parametrize("query", ["Should the greenhouse be painted again?", "zzzz unrelated words"])
@pytest.mark.parametrize("where", ["history", "session"])
def test_97_the_conditions_are_found_in_either_store_and_printed_once(tmp_path, where, query):
    base = {"session_id": "s1", "proposal": EARLIER, "verdict": "APPROVE", "synthesis_summary": "Agreed.",
            "timestamp": "2026-12-01T10:00:00", "votes": {"BELLATOR": _voted("APPROVE")}}
    full = {**base, "decision_points": POINTS}
    paths = _stores(tmp_path, [full if where == "session" else base], [full if where == "history" else base])
    item = retrieve_relevant_context(query, **paths)["items"][0]
    assert "run a 30-day pilot first" in item["text"]
    assert "decision_points" not in item and "pilot" not in item["summary"]


def test_97_a_reruns_look_up_and_the_saved_session_keep_them(monkeypatch):
    from core import tribunal
    from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
    monkeypatch.setattr("core.memory.retrieval.retrieve_relevant_context", lambda text, limit=3, exclude=(): {"items": [
        {**VOTE, "session_id": "s1", "score": 2, "text": decision_passage({**VOTE, "decision_points": POINTS})}]})
    monkeypatch.setattr("core.knowledge.ghostnotes.search", lambda text, limit=2: {"matches": []})
    found = tribunal.look_up_questions([{"asks": ["Which paint?"]}], {"items": []})
    assert "run a 30-day pilot first" in found[0]["text"]

    saved = {}
    monkeypatch.setattr(tribunal, "upsert_session_record", lambda record: saved.update(record))
    vote = Vote(node_key=RATIONALIS, role="r", vote=VoteValue.APPROVE, confidence=0.9, reasoning="x", conditions=["run a pilot"])
    result = TribunalResult(query=EARLIER, theme="military", votes={RATIONALIS: vote}, verdict=FinalVerdict.APPROVE,
                            confidence=0.9, quorum_met=True, reason="Agreed.", session_id="s2",
                            vote_distribution={"APPROVE": 1}, review_triggers=[])
    tribunal.Tribunal(DEFAULT_NODES, MstyRuntime(RuntimeConfig(backend="mock")))._record_session_memory(result, {}, {})
    assert saved["decision_points"]["settled"] == ["run a pilot"]


# ---- 90: earlier votes stay away from online models -----------------------------------------------------------

def _memory():
    return {"prior_decisions_used": 1, "summary": f"s1 | APPROVE | {EARLIER}", "track_record": {"BELLATOR": {"right": 1, "wrong": 0}},
            "items": [{"session_id": "s1", "source": "decision:s1", "proposal": EARLIER, "verdict": "APPROVE",
                       "text": f"Earlier vote: {EARLIER} Verdict: APPROVE."}]}


def _run(monkeypatch, *, sharing=False, online_voter=True, **options):
    monkeypatch.setenv("CONSENSUS_ONLINE_SHARE_PERSONAL", "1" if sharing else "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    if online_voter:
        monkeypatch.setenv(online.ENV_PREFIX + RATIONALIS, "anthropic:claude-sonnet-5-5")
    calls = []
    _local_provider(monkeypatch, calls)

    def complete(route, system, prompt, **kwargs):
        context = json.JSONDecoder().raw_decode(prompt.split("Shared machine context:\n", 1)[1])[0]
        calls.append(("online", route.agent_id, prompt))
        return online.OnlineResult(_vote(route.agent_id, context), 3000, 200)
    monkeypatch.setattr(online, "complete", complete)
    memory = _memory()
    orchestrator = VotingOrchestrator(DEFAULT_NODES, MstyRuntime(RuntimeConfig(base_model="base")))
    # No data packets: they are slow to build, and a long one can push the earlier votes out of a prompt.
    orchestrator.cast_votes("Review a prototype", "privacy-test", "military", memory_context=memory,
                            include_enrichment=False, **options)
    assert memory == _memory()  # the caller's own copy is never changed
    return orchestrator, calls


@pytest.mark.parametrize("sharing, online_voter, given", [
    (False, True, False), (True, True, True), (False, False, True)])
def test_90_earlier_votes_reach_the_voters_only_when_nothing_private_goes_online(monkeypatch, sharing, online_voter, given):
    orchestrator, calls = _run(monkeypatch, sharing=sharing, online_voter=online_voter)
    assert len(calls) == 9 and orchestrator.earlier_votes_withheld is (not given)
    for _where, _agent, prompt in calls:
        assert (EARLIER in prompt) == given and ("decision:s1" in prompt) == given


def test_90_a_local_vote_with_earlier_votes_stays_local_when_a_route_appears(monkeypatch):
    monkeypatch.setenv("CONSENSUS_ONLINE_SHARE_PERSONAL", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    calls = []
    _local_provider(monkeypatch, calls)
    local_send = api.send_prompt

    def enable_after_start(*args, **kwargs):
        monkeypatch.setenv(online.ENV_PREFIX + RATIONALIS, "anthropic:claude-sonnet-5-5")
        return local_send(*args, **kwargs)
    monkeypatch.setattr(api, "send_prompt", enable_after_start)
    monkeypatch.setattr(online, "complete", lambda *a, **kw: pytest.fail("an earlier vote reached an online model"))
    VotingOrchestrator(DEFAULT_NODES, MstyRuntime(RuntimeConfig(base_model="base"))).cast_votes(
        "Review a prototype", "privacy-test", "military", memory_context=_memory(), include_enrichment=False)
    assert len(calls) == 9


@pytest.mark.parametrize("online_voter", [True, False])
def test_90_a_reruns_look_up_gives_an_online_vote_the_archive_but_no_earlier_vote(monkeypatch, online_voter):
    looked_up = [{"source": "decision:s9", "text": "Earlier vote: Review the prototype shed? Verdict: APPROVE."},
                 {"source": "https://example.test/a", "title": "Archive", "text": "How to review a prototype in steps."}]
    orchestrator, calls = _run(monkeypatch, online_voter=online_voter, consensus_check=lambda votes: False,
                               extra_rounds=1, look_up=lambda questions: looked_up)
    sources = [item["source"] for entry in orchestrator.lookup_answers for item in entry["passages"]]
    assert "https://example.test/a" in sources and ("decision:s9" in sources) == (not online_voter)
    assert any("prototype shed" in prompt for _, _, prompt in calls) == (not online_voter)


def test_90_the_brief_is_still_withheld_and_a_vote_without_either_is_untouched():
    context = {"memory_context": {**_memory(), "second_brain": {"brief": "PRIVATE"}, "external_reference_context": {"matches": [1]}}}
    assert online.strip_personal_context(context)
    memory = context["memory_context"]
    assert memory["items"] == [] and memory["prior_decisions_used"] == 0 and "track_record" not in memory
    assert "PRIVATE" not in json.dumps(memory) and EARLIER not in json.dumps(memory)
    assert memory["external_reference_context"] == {"matches": [1]}  # public references still go
    plain = {"memory_context": {"items": [], "summary": "No prior decisions retrieved.", "prior_decisions_used": 0}}
    assert not online.strip_personal_context(plain) and plain["memory_context"]["summary"] == "No prior decisions retrieved."


def test_90_the_saved_record_says_what_the_voters_were_given(monkeypatch):
    from core import tribunal
    saved = {}
    monkeypatch.setattr(tribunal, "build_context_packet", lambda query, **kw: _memory())
    monkeypatch.setattr(tribunal, "upsert_session_record", lambda record: saved.update(record))
    vote = tribunal.Tribunal(DEFAULT_NODES, MstyRuntime(RuntimeConfig(backend="mock")))
    vote.deliberate("Review a prototype")
    assert saved["context"]["prior_decisions_used"] == 1  # a simulated vote sends nothing anywhere
    cast = vote.orchestrator.cast_votes

    def online_vote(*args, **kwargs):
        votes = cast(*args, **kwargs)
        vote.orchestrator.earlier_votes_withheld = True
        return votes
    monkeypatch.setattr(vote.orchestrator, "cast_votes", online_vote)
    vote.deliberate("Review a prototype")
    assert saved["context"]["prior_decisions_used"] == 0 and saved["context"]["items"] == []


@pytest.mark.parametrize("withheld", [True, False])
def test_90_the_window_shows_and_saves_what_the_voters_were_given(monkeypatch, withheld):
    from tests.test_directorate import make_state, result_fixture
    from ui import flet_app as gui
    state, saved, vote = make_state(), {}, result_fixture().votes["BELLATOR"]
    state.config.backend = "mock"
    orchestrator = type("O", (), {"cast_votes": lambda self, *a, **kw: {"BELLATOR": vote},
                                  "attach_audit": lambda self, r: None, "earlier_votes_withheld": withheld})()
    for name, stand_in in {"create_proposal": lambda **kw: {"proposal_id": "fixture"},
                           "build_context_packet": lambda query: _memory(), "VotingOrchestrator": lambda *a: orchestrator,
                           "record_result": lambda result: None, "log_decision_trace": lambda result: None,
                           "link_decision_trace_to_proposal": lambda *a, **kw: {}, "read_latest_trace": lambda: {},
                           "upsert_session_record": saved.update, "read_recent_log_events": lambda: [],
                           "read_recent_decisions": lambda: [], "reveal_text_with_cursor_sync": lambda text, **kw: None,
                           "log_event": lambda *a, **kw: None}.items():
        monkeypatch.setattr(gui, name, stand_in)
    gui.submit_proposal_live_for_gui(state, "Evaluate operation.", skip_animations=True)
    given = 0 if withheld else 1
    assert state.prior_decisions_used == saved["context"]["prior_decisions_used"] == len(saved["context"]["items"]) == given
    assert (EARLIER in state.context_summary) == (not withheld)
    assert set(saved["decision_points"]) == {"settled", "decide", "suggestions"}
