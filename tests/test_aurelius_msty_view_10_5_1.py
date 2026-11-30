"""10.5.1: what Msty Go shows AURELIUS of the shared memory (owner, 30 Nov 2026: "Fix AURELIUS's memory").

Msty Go puts only the pack's durable_summary (cut at 1,200 characters) and its FIRST 6 current facts into AURELIUS's
prompt. Before 10.5.1 durable_summary was empty and the first 6 facts were simply the oldest, a private one among
them. Now the useful facts come first, private ones last, and durable_summary indexes the rest. No real Msty
database: a stand-in. Example facts are made up.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from integrations.msty import aurelius_memory as memory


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
        state = {'summary': '', 'facts': [], 'constraints': [], 'decisions': [], 'open_tasks': [], 'open_questions': [],
                 'artifacts': [], 'changes_since_last_revision': [], 'evidence_refs': []}
        connection.execute('INSERT INTO memory_packs(id,title,current_revision_id) VALUES(?,?,?)', (memory.PACK_ID, memory.PACK_ID, 'first'))
        connection.execute('INSERT INTO memory_pack_revisions(id,pack_id,revision_number,state_json) VALUES(?,?,?,?)',
                           ('first', memory.PACK_ID, 1, json.dumps(state)))
    return path


def stored(db):
    with sqlite3.connect(db) as connection:
        return memory._load(connection)[0]


def msty_prompt(state):
    """What Msty Go's worker builds from an attached pack (buildMemoryPromptPack, Oct 2026 build)."""
    facts = [f"{fact['key']}: {fact['value']}" for fact in state['facts'] if fact.get('status') == 'current'][:6]
    return (state.get('durable_summary') or '')[:1200], facts


def fill(db):
    memory.remember("allergy", "Pollen", "telegram", private="health", db_path=db)  # oldest fact, private
    for key in ("favourite tea", "pet", "car", "football club", "birthday month", "garden", "chess opening"):
        memory.remember(key, f"Example {key}", "telegram", db_path=db)
    memory.remember("full name", "Sam Example", "telegram", db_path=db)
    memory.remember("reply language", "English", "mobile", db_path=db)
    memory.remember("response style", "Short and direct", "claude", db_path=db)


def test_the_facts_aurelius_needs_come_first_and_private_ones_last(db):
    fill(db)
    keys = [fact["key"] for fact in stored(db)["facts"]]
    assert keys[:3] == ["full_name", "reply_language", "response_style"]
    assert keys[3:6] == ["favourite_tea", "pet", "car"]  # the rest keep their order
    assert keys[-1] == "health.allergy"


def test_msty_never_puts_a_private_fact_in_the_prompt_when_there_are_enough_ordinary_ones(db):
    fill(db)
    summary, facts = msty_prompt(stored(db))
    assert not any(fact.startswith("health.") for fact in facts)
    assert "Pollen" not in summary and "allergy" not in summary


def test_the_summary_tells_aurelius_what_else_it_can_look_up(db):
    fill(db)
    summary, facts = msty_prompt(stored(db))
    assert summary.startswith("AURELIUS shared memory: 10 facts about the owner and 1 private ones")
    assert "aurelius_memory_recall" in summary
    for topic in ("football club", "birthday month", "garden", "chess opening"):
        assert topic in summary  # not among the first 6, so indexed
    assert "full name" not in summary.split("Other topics:")[1]  # already shown in full


def test_a_long_index_stays_within_msty_s_limit(db):
    state = {"facts": [{"key": f"topic_number_{n}_with_a_long_name", "value": "x", "status": "current"} for n in range(200)]}
    memory.arrange(state)
    assert len(state["durable_summary"]) <= memory.MSTY_SUMMARY_CHARS
    assert state["durable_summary"].endswith(" more.")


def test_an_empty_memory_says_so(db):
    state = {"facts": []}
    memory.arrange(state)
    assert state["durable_summary"] == "AURELIUS shared memory is empty."


def test_a_missed_look_up_lists_the_topics_and_the_cloud_never_sees_private_ones(db):
    fill(db)
    local = memory.recall("spaceship", db_path=db)
    assert local["found"] is False and "allergy" in local["topics"] and "football club" in local["topics"]
    cloud = memory.recall("spaceship", include_private=False, db_path=db)
    assert "allergy" not in cloud["topics"] and "garden" in cloud["topics"]
    assert "topics" not in memory.recall("garden", db_path=db)  # a hit needs no list


def test_arranging_the_existing_memory_changes_no_fact(db):
    with sqlite3.connect(db) as connection:
        state = json.loads(connection.execute("SELECT state_json FROM memory_pack_revisions").fetchone()[0])
        state["facts"] = [
            {"id": "1", "key": "health.allergy", "value": "Pollen", "status": "current", "note": "User-confirmed via telegram at 2026-11-01"},
            {"id": "2", "key": "garden", "value": "Roses", "status": "current", "note": "Learned from a telegram chat at 2026-11-02"},
            {"id": "3", "key": "full_name", "value": "Sam Example", "status": "current", "note": "User-confirmed via mobile at 2026-11-03"},
        ]
        connection.execute("UPDATE memory_pack_revisions SET state_json=?", (json.dumps(state),))
    before = {fact["key"]: fact for fact in stored(db)["facts"]}
    report = memory.arrange_for_msty(db_path=db)
    assert report["changed"] is True and report["shown_first"] == ["full_name", "garden"]
    after = stored(db)
    assert [fact["key"] for fact in after["facts"]] == ["full_name", "garden", "health.allergy"]
    assert {fact["key"]: fact for fact in after["facts"]} == before
    assert after["durable_summary"].startswith("AURELIUS shared memory: 2 facts")
    assert memory.arrange_for_msty(db_path=db)["changed"] is False
