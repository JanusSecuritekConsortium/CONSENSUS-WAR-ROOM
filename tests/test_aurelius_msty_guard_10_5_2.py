"""10.5.2: the guard against Msty Go's own saves (owner, 30 Nov 2026: "Yes, add the guard").

When Msty Go saves the shared pack itself (its save_conversation_memory tool, "Save to memory" in a chat, or a tag
edit), it keeps only the first 32 facts and cuts every value at 400 characters. The guard puts back what our last own
revision had. No real Msty database: a stand-in, and msty_saves() imitates normalizeMemoryPackState from Msty Go's
worker (Oct 2026 build). Example facts are made up.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from integrations.msty import aurelius_memory as memory
from integrations.msty import memory_learning as learning

LONG = ' '.join(['A long example note about weekend walking routes.'] * 15)  # about 750 characters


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


def fill(db):
    memory.remember("walking routes", LONG, "telegram", db_path=db)
    for number in range(1, 40):
        memory.remember(f"example topic {number}", f"Example value {number}", "telegram", db_path=db)
    memory.remember("allergy", "Pollen", "telegram", private="health", db_path=db)  # private: always last


def stored(db):
    with sqlite3.connect(db) as connection:
        return memory._load(connection)[0]


def reasons(db):
    with sqlite3.connect(db) as connection:
        return [row[0] for row in connection.execute('SELECT revision_reason FROM memory_pack_revisions ORDER BY revision_number')]


def msty_saves(db, reason="update-memory", change=None):
    """What Msty Go stores when it saves the pack itself: its own fields only, 32 facts, values cut at 400."""
    with sqlite3.connect(db) as connection:
        state = memory._load(connection)[0]
        facts = [{'id': f['id'], 'key': f['key'][:120], 'value': ' '.join(f['value'].split())[:400].strip(),
                  'status': f.get('status', 'current'), 'note': f.get('note', '')} for f in state['facts']]
        if change:
            change(facts)
        new = {'durable_summary': 'A summary written by Msty Go', 'facts': facts[:32], 'constraints': [], 'decisions': [],
               'open_tasks': [], 'artifacts': [], 'tags': [], 'evidence_refs': []}
        number = connection.execute('SELECT MAX(revision_number)+1 FROM memory_pack_revisions').fetchone()[0]
        connection.execute('INSERT INTO memory_pack_revisions(id,pack_id,revision_number,state_json,revision_reason) VALUES(?,?,?,?,?)',
                           (f'msty{number}', memory.PACK_ID, number, json.dumps(new), reason))
        connection.execute('UPDATE memory_packs SET current_revision_id=?', (f'msty{number}',))


def current(db):
    return {fact['key']: fact['value'] for fact in stored(db)['facts'] if fact.get('status', 'current') == 'current'}


def test_a_save_by_msty_is_put_back_at_the_next_look_up(db):
    fill(db)
    before = current(db)
    msty_saves(db, change=lambda facts: facts.insert(0, {'id': 'm1', 'key': 'favourite colour', 'value': 'Green',
                                                         'status': 'current', 'note': ''}))
    assert len(current(db)) == 32 and "health.allergy" not in current(db)  # what Msty left
    found = memory.recall("pollen", db_path=db)
    assert found["found"] and found["facts"][0]["value"] == "Pollen"
    after = current(db)
    assert {key: after[key] for key in before} == before  # every fact back, the long value in full
    assert after["favourite colour"] == "Green"  # Msty's own new fact stays
    assert reasons(db)[-1] == "repair"
    assert stored(db)["durable_summary"].startswith("AURELIUS shared memory: 41 facts")  # the index again


def test_the_next_save_never_builds_on_a_cut_memory(db):
    fill(db)
    msty_saves(db, reason="edit-tags")
    result = memory.remember("garden", "Roses", "mobile", db_path=db)
    assert result["saved"] and result["restored_after_msty"] == 10  # 9 dropped facts and the cut value
    assert len(current(db)) == 42 and current(db)["walking_routes"] == LONG
    assert reasons(db)[-2:] == ["repair", "remember:garden"]


def test_what_msty_changed_on_purpose_stays_as_msty_left_it(db):
    fill(db)

    def change(facts):
        facts[1]['status'] = 'superseded'
        facts[2]['value'] = 'Changed by Msty'
    msty_saves(db, change=change)
    old = stored(db)['facts']
    superseded, changed = old[1]['key'], old[2]['key']
    report = memory.arrange_for_msty(db_path=db)
    assert report["msty_saved"] and report["restored"] == 10
    assert superseded not in current(db) and current(db)[changed] == 'Changed by Msty'


def test_forgetting_a_fact_msty_dropped_still_forgets_it(db):
    fill(db)
    msty_saves(db)
    assert memory.forget("health.allergy", "telegram", db_path=db)["forgotten"]
    assert "health.allergy" not in current(db)
    memory.recall("", db_path=db)
    assert "health.allergy" not in current(db)  # never brought back by the guard afterwards


def test_our_own_saves_are_never_repaired(db):
    fill(db)
    count = len(reasons(db))
    memory.recall("", db_path=db)
    assert memory.repair_after_msty(db_path=db) == {"revision": count, "msty_saved": False, "restored": 0}
    assert memory.arrange_for_msty(db_path=db)["changed"] is False
    assert len(reasons(db)) == count


def test_a_save_by_msty_that_lost_nothing_is_only_arranged_again(db):
    memory.remember("garden", "Roses", "mobile", db_path=db)
    msty_saves(db, reason="save-to-memory")
    report = memory.repair_after_msty(db_path=db)
    assert report["msty_saved"] and report["restored"] == 0
    assert reasons(db)[-1] == "repair" and stored(db)["durable_summary"].startswith("AURELIUS shared memory: 1 facts")
    assert memory.repair_after_msty(db_path=db)["msty_saved"] is False


def test_the_night_run_repairs_too(db, tmp_path, monkeypatch):
    with sqlite3.connect(db) as connection:
        connection.executescript('CREATE TABLE bots(id PRIMARY KEY, name); CREATE TABLE conversations(id PRIMARY KEY, bot_id);'
                                 'CREATE TABLE messages(id PRIMARY KEY, conversation_id, role, content, created_at);')
    monkeypatch.setattr(learning, 'state_path', lambda: tmp_path / 'memory-learning.json')
    fill(db)
    msty_saves(db)
    result = learning.run(chat=lambda m, s: {'facts': []}, send=lambda *a: pytest.fail('nothing learned'), db_path=db)
    assert result["restored_after_msty"] == 10 and len(current(db)) == 41
