"""10.4.0: health and financial facts are private (owner, 30 Nov 2026).

AURELIUS reads them; Claude and Codex only through the private look-up, after the owner says yes. Both kinds of
fact also appear in Obsidian, on separate pages that refresh on every save. No real Msty database: a stand-in.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from integrations.mcp import consensus_mcp_server as server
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


def keys(db):
    return sorted(fact["key"] for fact in memory.recall(db_path=db)["facts"])


def test_a_fact_marked_private_is_hidden_from_the_ordinary_look_up(db):
    saved = memory.remember("allergy", "Penicillin", "claude", private="health", db_path=db)
    assert saved["key"] == "health.allergy" and saved["private"] == "health"
    memory.remember("favourite tea", "Earl Grey", "claude", db_path=db)
    cloud = memory.recall(include_private=False, db_path=db)
    assert [fact["value"] for fact in cloud["facts"]] == ["Earl Grey"] and cloud["private_hidden"] == 1
    assert "Penicillin" not in json.dumps(cloud)
    private = memory.recall(only_private=True, db_path=db)
    assert [fact["value"] for fact in private["facts"]] == ["Penicillin"]
    assert len(memory.recall(db_path=db)["facts"]) == 2  # Aurelius sees everything


def test_health_and_money_are_marked_private_even_when_nobody_says_so(db):
    assert memory.remember("medication", "Ibuprofen 400 mg when needed", "codex", db_path=db)["private"] == "health"
    assert memory.remember("cloud storage plan", "Paid 120 € a year", "claude", db_path=db)["private"] == "financial"
    assert "private" not in memory.remember("favourite tea", "Earl Grey", "claude", db_path=db)
    assert keys(db) == ["favourite_tea", "financial.cloud_storage_plan", "health.medication"]


def test_a_private_fact_stays_private_when_corrected_under_its_plain_key(db):
    memory.remember("allergy", "Penicillin", "telegram", private="health", db_path=db)
    memory.remember("allergy", "Penicillin and aspirin", "claude", db_path=db)
    facts = memory.recall(only_private=True, db_path=db)["facts"]
    assert [(fact["key"], fact["value"]) for fact in facts] == [("health.allergy", "Penicillin and aspirin")]


def test_a_plain_fact_that_becomes_health_moves_to_the_private_side(db):
    memory.remember("morning routine", "A walk", "telegram", db_path=db)
    memory.remember("morning routine", "A walk, then 20 mg of vitamin D", "claude", db_path=db)
    assert keys(db) == ["health.morning_routine"]


def test_forgetting_by_the_plain_key_removes_a_private_fact(db):
    memory.remember("allergy", "Penicillin", "telegram", private="health", db_path=db)
    assert memory.forget("allergy", "claude", db_path=db)["forgotten"] is True
    assert keys(db) == []


def test_existing_facts_are_marked_private_and_only_counts_are_reported(db):
    with sqlite3.connect(db) as connection:
        state = json.loads(connection.execute("SELECT state_json FROM memory_pack_revisions").fetchone()[0])
        state["facts"] = [
            {"id": "1", "key": "blood_pressure_pills", "value": "Every morning", "status": "current", "note": "User-confirmed via telegram at 2026-11-01"},
            {"id": "2", "key": "rent", "value": "900 euros a month", "status": "current", "note": "Learned from a telegram chat at 2026-11-02"},
            {"id": "3", "key": "favourite_colour", "value": "Green", "status": "current", "note": "User-confirmed via mobile at 2026-11-03"},
        ]
        connection.execute("UPDATE memory_pack_revisions SET state_json=?", (json.dumps(state),))
    report = memory.mark_private_facts(db_path=db)
    assert report["marked_now"] == {"health": 1, "financial": 1, "beliefs": 0} and report["private_total"] == 2
    assert "Every morning" not in json.dumps(report) and "rent" not in json.dumps(report)
    assert keys(db) == ["favourite_colour", "financial.rent", "health.blood_pressure_pills"]
    learned = next(f for f in memory.recall(only_private=True, db_path=db)["facts"] if f["key"] == "financial.rent")
    assert learned["note"].startswith("Learned")


def test_obsidian_shows_private_facts_only_on_the_private_page(db, tmp_path):
    memory.remember("allergy", "Penicillin", "claude", private="health", db_path=db)
    memory.remember("rent", "900 euros a month", "claude", db_path=db)
    memory.remember("favourite tea", "Earl Grey | strong", "claude", db_path=db)
    with sqlite3.connect(db) as connection:
        state, revision = memory._load(connection)
    vault = tmp_path / "vault"
    vault.mkdir()
    memory.write_obsidian_page(state, revision, vault=vault)
    public = vault.joinpath(*memory.OBSIDIAN_PAGE).read_text(encoding="utf-8")
    private = vault.joinpath(*memory.PRIVATE_OBSIDIAN_PAGE).read_text(encoding="utf-8")
    assert "Earl Grey \\| strong" in public and "Penicillin" not in public and "900 euros" not in public
    assert "2 private fact(s)" in public
    assert "## Health" in private and "Penicillin" in private and "900 euros" in private and "Earl Grey" not in private
    assert "allergy |" in private  # the category prefix is not shown


def test_a_missing_vault_never_fails_a_save(tmp_path):
    assert memory.write_obsidian_page({"facts": []}, 1, vault=tmp_path / "missing") is None


@pytest.fixture
def cloud(db, monkeypatch):
    monkeypatch.setattr(memory, "database_path", lambda: db)
    monkeypatch.setattr(memory, "write_obsidian_page", lambda *a, **kw: None)  # never the real vault
    yield db
    server.configure(None, None)


def call(name, **arguments):
    response = server.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                      "params": {"name": name, "arguments": arguments}})
    return json.loads(response["result"]["content"][0]["text"])


def test_claude_sees_private_facts_only_through_the_private_look_up(cloud):
    server.configure("memory", "claude")
    call("aurelius_memory_remember", key="allergy", value="Penicillin", private="health")
    call("aurelius_memory_remember", key="favourite tea", value="Earl Grey")
    ordinary = call("aurelius_memory_recall")
    assert "Penicillin" not in json.dumps(ordinary) and ordinary["private_hidden"] == 1
    assert [fact["value"] for fact in call("aurelius_memory_recall_private")["facts"]] == ["Penicillin"]
    names = [tool["name"] for tool in server.handle_jsonrpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
    assert "aurelius_memory_recall_private" in names


def test_aurelius_still_sees_everything_in_its_ordinary_look_up(cloud):
    server.configure(None, None)  # the full server Msty Go starts for Aurelius
    memory.remember("allergy", "Penicillin", "telegram", private="health", db_path=cloud)
    assert [fact["value"] for fact in call("aurelius_memory_recall")["facts"]] == ["Penicillin"]
