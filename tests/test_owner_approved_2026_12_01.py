"""10.6.0: the owner approved all of the 1 Dec proposals ("Do all of them").

Votes: each voter is shown the peers it must answer, with their exact claims; a corrected answer wrong only in its
peer responses is kept without them; with nobody to ask, the voters' open questions are looked up in CONSENSUS's
own records before a rerun, and nothing new ends the reruns; a stricter majority is never decided by the priority
voter. Memory (Codex review 30 Nov): the briefing only reaches AURELIUS's own look-up; facts Msty Go saves itself and
facts the night run learns can be private; the night run never overwrites a correction made meanwhile.
Example facts are made up.
"""
from __future__ import annotations

from copy import deepcopy
import json
import sqlite3

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.llm.prompts import build_node_prompt
from core.models import FinalVerdict, VoteValue
from core.tribunal import look_up_questions
from core.voting.orchestrator import VotingOrchestrator
from core.voting.parser import KEEP_WITHOUT_BAD_PEER_RESPONSES
from core.voting.rules import ConsensusRules
from integrations.msty import api
from integrations.msty import aurelius_memory as memory
from integrations.msty import memory_learning as learning
from integrations.msty.runtime import MstyRuntime
from tests.test_aurelius_msty_guard_10_5_2 import msty_saves
from tests.test_memory_learning import TELEGRAM, add, world  # noqa: F401 (world is a fixture)
from tests.test_traceable_arguments_and_review import _ScriptedRuntime, decide, parsed, prior_context, raw_vote, replace_field, votes

KEEP = {KEEP_WITHOUT_BAD_PEER_RESPONSES: True}


def peers_of(raw):
    return json.loads(next(line for line in raw.splitlines() if line.startswith("PEER_RESPONSES:")).split(":", 1)[1])


# ---- votes -------------------------------------------------------------------------------------------------------

def test_the_prompt_lists_each_peer_to_answer_with_its_exact_claim():
    prompt = build_node_prompt(DEFAULT_NODES[AETERNUM], "Buy a kettle", prior_context("revision"))
    assert "PEERS TO ANSWER" in prompt
    assert '- BELLATOR, round 2: "BELLATOR requires a verified audit"' in prompt
    assert '- RATIONALIS, round 2: "RATIONALIS requires a verified audit"' in prompt
    assert "- AETERNUM, round" not in prompt
    first = build_node_prompt(DEFAULT_NODES[AETERNUM], "Buy a kettle", {"deliberation": {"round": 1, "phase": "assessment"}})
    assert "PEERS TO ANSWER" not in first


def test_a_last_chance_answer_wrong_only_in_its_peer_responses_keeps_its_vote():
    context = prior_context("revision")
    raw = raw_vote(context=context)
    peers = peers_of(raw)
    peers[1]["claim"] = "A claim this peer never made"
    misquoted = replace_field(raw, "PEER_RESPONSES", json.dumps(peers))
    assert parsed(misquoted, context).validation_errors  # the normal check still refuses it
    kept = parsed(misquoted, {**context, **KEEP})
    assert not kept.validation_errors and kept.vote == VoteValue.APPROVE
    assert [peer["peer"] for peer in kept.peer_responses] == [peers[0]["peer"]]
    one_missing = replace_field(raw, "PEER_RESPONSES", json.dumps(peers[:1]))
    assert not parsed(one_missing, {**context, **KEEP}).validation_errors


def test_any_other_fault_still_fails_the_answer():
    context = prior_context("revision")
    raw = replace_field(raw_vote(context=context), "PEER_RESPONSES", "[]")
    invented = {"claim": "c", "evidence": [{"source": "an-invented-source", "detail": "d"}], "assumptions": ["a"],
                "strongest_objection": "o", "change_condition": "x"}
    assert parsed(replace_field(raw, "ARGUMENT", json.dumps(invented)), {**context, **KEEP}).validation_errors
    no_rationale = "\n".join(line for line in raw.splitlines() if not line.startswith("RATIONALE:"))
    assert parsed(no_rationale, {**context, **KEEP}).validation_errors


def test_the_runtime_keeps_the_corrected_answer_and_records_what_was_dropped(monkeypatch):
    context = prior_context("revision")
    raw = raw_vote(context=context)
    bad = replace_field(raw, "PEER_RESPONSES", json.dumps(peers_of(raw)[:1]))
    monkeypatch.setattr(api, "health_check", lambda *a, **kw: {"status": "ready", "models": ["preferred"], "base_url": "http://localhost:1"})
    prompts = []

    def send(model, prompt, *a, **kw):
        prompts.append(prompt)
        return bad
    monkeypatch.setattr(api, "send_prompt", send)
    from config.runtime import RuntimeConfig
    runtime = MstyRuntime(RuntimeConfig(base_model="preferred"))
    answer = runtime.send_to_agent(BELLATOR, "Review prototype", {"model": "preferred", "require_real_model": True,
                                                                  "require_traceable_argument": True, **context})
    assert answer == bad and len(prompts) == 2  # the first answer got its correction, the second was kept
    assert runtime.last_execution[BELLATOR]["peer_responses_dropped"] == ["must address each peer in the latest completed round"]


class _DroppingRuntime(_ScriptedRuntime):
    """AETERNUM's round-2 answer leaves out a peer, and the runtime says it kept it."""

    def __init__(self):
        super().__init__(agree_from=1)
        self.last_execution = {}

    def send_to_agent(self, agent_id, prompt, context):
        raw = super().send_to_agent(agent_id, prompt, context)
        self.last_execution[agent_id] = {}
        if agent_id == AETERNUM and context["deliberation"]["round"] == 2:
            raw = replace_field(raw, "PEER_RESPONSES", json.dumps(peers_of(raw)[:1]))
            self.last_execution[agent_id] = {"peer_responses_dropped": ["must address each peer in the latest completed round"]}
        return raw


def test_a_kept_vote_counts_and_the_turn_says_what_was_dropped():
    orchestrator = VotingOrchestrator(DEFAULT_NODES, _DroppingRuntime())
    orchestrator.cast_votes("Buy a kettle", "s1", "military", include_enrichment=False)
    assert orchestrator.complete
    turn = next(t for t in orchestrator.transcript if t["agent_id"] == AETERNUM and t["round"] == 2)
    assert turn["status"] != "failed" and turn["peer_responses_dropped"]


class _LookingRuntime(_ScriptedRuntime):
    """The abstainers approve once a looked-up passage is in their context."""

    def send_to_agent(self, agent_id, prompt, context):
        if context.get("lookup_answers"):
            assert "decision:earlier" in context["evidence_source_ids"]
            assert "Nobody could be asked during this vote" in prompt
            self.agree_from = context["deliberation"]["round"]
        return super().send_to_agent(agent_id, prompt, context)


def _deliberate_looking_up(runtime, look_up):
    rules = ConsensusRules(consensus_reruns=3)
    orchestrator = VotingOrchestrator(DEFAULT_NODES, runtime)
    asked = []

    def wrapped(questions):
        asked.append(questions)
        return look_up(questions)
    found = orchestrator.cast_votes("Buy a kettle", "s1", "military", include_enrichment=False,
                                    consensus_check=rules.consensus_reached, extra_rounds=3, look_up=wrapped)
    return orchestrator, found, asked


def test_with_nobody_to_ask_a_rerun_uses_what_consensus_found():
    # About the proposal: since 10.8.2 an unrelated passage is not used.
    passage = {"source": "decision:earlier", "text": "Earlier vote: Buy a kettle. Verdict: APPROVE. The kettle is descaled weekly."}
    runtime = _LookingRuntime(agree_from=99)
    orchestrator, found, asked = _deliberate_looking_up(runtime, lambda questions: [passage])
    assert len(asked) == 1 and {item["agent"] for item in asked[0]} == {AETERNUM, RATIONALIS}
    assert max(runtime.rounds_seen) == 4 and all(vote.vote == VoteValue.APPROVE for vote in found.values())
    assert orchestrator.lookup_answers[0]["passages"] == [passage]


def test_with_nothing_new_found_the_reruns_end_instead_of_repeating():
    runtime = _ScriptedRuntime(agree_from=99)
    _, _, asked = _deliberate_looking_up(runtime, lambda questions: [])
    assert len(asked) == 1 and max(runtime.rounds_seen) == 3
    runtime = _ScriptedRuntime(agree_from=99)
    already = {"source": "proposal", "text": "Buy a kettle"}  # the voters have it already
    _deliberate_looking_up(runtime, lambda questions: [already])
    assert max(runtime.rounds_seen) == 3


def test_the_look_up_reads_earlier_votes_and_the_archive_only(monkeypatch):
    items = [{"session_id": "a", "score": 2, "proposal": "Buy a NAS", "verdict": "APPROVE", "summary": "Weekly checks."},
             {"session_id": "b", "score": 0, "proposal": "Unrelated", "verdict": "DENY", "summary": ""},
             {"session_id": "known", "score": 3, "proposal": "Already shown", "verdict": "APPROVE", "summary": ""}]
    monkeypatch.setattr("core.memory.retrieval.retrieve_relevant_context", lambda text, limit=3, exclude=(): {"items": items})
    monkeypatch.setattr("core.knowledge.ghostnotes.search", lambda text, limit=2: {"matches": [
        {"source_url": "https://example.org/note", "excerpt": "Drive monitoring", "title": "t", "retrieved_at": "2026"}]})
    passages = look_up_questions([{"agent": AETERNUM, "asks": ["Is the drive monitored already?"]}],
                                 {"items": [{"session_id": "known"}]})
    assert [p["source"] for p in passages] == ["decision:a", "https://example.org/note"]
    assert look_up_questions([], {}) == []


def test_a_stricter_majority_is_never_decided_by_the_priority_voter():
    items = votes()
    items[AETERNUM].vote, items[RATIONALIS].vote = VoteValue.DENY, VoteValue.ABSTAIN
    strict = decide(deepcopy(items), majority=3)
    assert strict.verdict == FinalVerdict.NO_CONSENSUS and strict.terminal_branch == "configured_majority_no_consensus"
    assert decide(deepcopy(items)).terminal_branch == "tie_break_priority"  # the usual majority of 2: unchanged


# ---- memory ------------------------------------------------------------------------------------------------------

@pytest.fixture
def db(tmp_path):
    path = tmp_path / "msty.db"
    with sqlite3.connect(path) as connection:
        connection.executescript('''
        CREATE TABLE memory_packs(id PRIMARY KEY,title,archived DEFAULT 0,current_revision_id,updated_at);
        CREATE TABLE memory_pack_revisions(id PRIMARY KEY,pack_id,revision_number,state_json,revision_reason,created_at,UNIQUE(pack_id,revision_number));
        CREATE TABLE memory_pack_search_docs(id INTEGER PRIMARY KEY,pack_id UNIQUE,revision_id,title,summary,tags_json,content_text,updated_at);
        CREATE VIRTUAL TABLE memory_pack_fts USING fts5(title,summary,tags,content_text);
        ''')
        connection.execute('INSERT INTO memory_packs(id,title,current_revision_id) VALUES(?,?,?)', (memory.PACK_ID, memory.PACK_ID, 'first'))
        connection.execute('INSERT INTO memory_pack_revisions(id,pack_id,revision_number,state_json) VALUES(?,?,?,?)',
                           ('first', memory.PACK_ID, 1, json.dumps({'summary': '', 'facts': []})))
    return path


def test_the_briefing_reaches_only_aurelius_s_own_look_up(db, monkeypatch):
    from integrations.msty.personal import publication
    monkeypatch.setattr(publication, "recall", lambda: {"text": "Example briefing"})
    assert "briefing_snapshot" in memory.recall("briefing", db_path=db)
    assert "briefing_snapshot" not in memory.recall("briefing", include_private=False, db_path=db)
    assert "briefing_snapshot" not in memory.recall("briefing", only_private=True, db_path=db)


def test_a_fact_msty_saved_itself_is_marked_private_when_it_looks_private(db):
    memory.remember("garden", "Roses", "mobile", db_path=db)
    msty_saves(db, change=lambda facts: facts.append({"id": "m1", "key": "Medication", "value": "One example tablet a day",
                                                      "status": "current", "note": ""}))
    cloud = memory.recall("tablet", include_private=False, db_path=db)
    assert not cloud["facts"] and cloud["private_hidden"] == 1
    assert memory.recall("tablet", db_path=db)["facts"][0]["key"] == "health.medication"


@pytest.mark.parametrize("key, value, expected", [
    ("condition", "Has mild asthma", "health"), ("religion", "Catholic", "beliefs"), ("outlook", "I am an atheist", "beliefs"),
    ("creencias", "Soy agnóstico", "beliefs"), ("work", "Writes on Catholic church relations with Beijing", None),
    ("friend", "His name is Christian", None), ("art", "Religious-card-style art and backs", None),
])
def test_the_word_lists_know_a_few_more_words_and_keep_work_ordinary(key, value, expected):
    assert memory.detect_category(key, value) == expected


def test_a_save_based_on_an_older_reading_is_skipped(db):
    memory.remember("briefing_format", "Text", "telegram", db_path=db)
    known = memory.current_values(db_path=db)
    memory.remember("briefing_format", "Audio", "claude", db_path=db)  # the owner's correction meanwhile
    skipped = memory.remember("briefing_format", "Text, not audio", "telegram", learned=True, known=known, db_path=db)
    assert skipped["saved"] is False and skipped["skipped"]
    assert memory.current_values(db_path=db)["briefing_format"] == "Audio"
    fresh = memory.current_values(db_path=db)
    assert memory.remember("briefing_format", "Audio, short", "telegram", known=fresh, db_path=db)["saved"]


def test_the_night_run_marks_private_facts_and_keeps_newer_corrections(world):
    memory.remember("briefing_format", "Text", "telegram", db_path=world)
    add(world, "c1", "user", TELEGRAM.format("I see a physio every Friday and I want the briefing as text again."))

    def chat(messages, schema):
        memory.remember("briefing_format", "Audio", "claude", db_path=world)  # corrected while the model works
        return {"facts": [{"key": "briefing_format", "value": "Text, not audio."},
                          {"key": "weekly_routine", "value": "Sees a physio every Friday.", "private": "health"}]}
    result = learning.run(chat=chat, send=lambda *a: None, db_path=world)
    assert result["kept_newer"] == 1 and [fact["key"] for fact in result["learned"]] == ["health.weekly_routine"]
    assert memory.current_values(db_path=world)["briefing_format"] == "Audio"
    assert "private" in learning.SCHEMA["properties"]["facts"]["items"]["properties"]
