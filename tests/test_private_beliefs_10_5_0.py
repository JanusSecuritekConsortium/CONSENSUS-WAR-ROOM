"""10.5.0: political views and activity, religion and memberships are private too (owner, 30 Nov 2026:
"Yes, make them private"), as a third category, "beliefs", beside health and money.

The owner analyses geopolitics for work, so work facts must stay ordinary. No real Msty database: a stand-in.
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


def test_beliefs_is_a_private_category_hidden_from_the_ordinary_look_up(db):
    saved = memory.remember("chess club", "Member of the town chess club", "claude", private="beliefs", db_path=db)
    assert saved["key"] == "beliefs.chess_club" and saved["private"] == "beliefs"
    cloud = memory.recall(include_private=False, db_path=db)
    assert cloud["facts"] == [] and cloud["private_hidden"] == 1 and "chess" not in json.dumps(cloud)
    assert [fact["key"] for fact in memory.recall(only_private=True, db_path=db)["facts"]] == ["beliefs.chess_club"]


@pytest.mark.parametrize("key, value", [
    ("lodge", "Belongs to a Freemason lodge in Lisbon"),
    ("lodge", "Membre d'una lògia de la maçoneria a Girona"),
    ("politics", "Political outlook: green and federalist"),
    ("council", "Former spokesperson of a municipal group in Porto"),
    ("partit", "Fa anys va ser d'un partit polític a Lleida"),
    ("faith", "Religious beliefs: none"),
])
def test_clear_political_religious_and_membership_facts_are_marked_private_by_themselves(db, key, value):
    assert memory.remember(key, value, "claude", db_path=db)["private"] == "beliefs"


@pytest.mark.parametrize("key, value", [
    ("occupation", "Intelligence analyst; geopolitical risk consulting"),
    ("interests", "Geopolitics, international relations and history"),
    ("nationstates", "Leads a nation in a browser game with a state-planned economy"),
    ("image_work", "Print-ready religious-card-style art"),
    ("tribunal", "Each voter gives a verdict and ARBITER aggregates them"),
])
def test_work_and_hobby_facts_stay_ordinary(db, key, value):
    assert "private" not in memory.remember(key, value, "claude", db_path=db)


def test_an_ordinary_fact_moved_to_beliefs_keeps_who_said_it_and_when(db):
    memory.remember("club", "Joined a debating society", "telegram", db_path=db)
    note = memory.recall(db_path=db)["facts"][0]["note"]
    memory.remember("club", "Joined a debating society", "claude", private="beliefs", db_path=db)
    facts = memory.recall(only_private=True, db_path=db)["facts"]
    assert [(fact["key"], fact["note"]) for fact in facts] == [("beliefs.club", note)]
    assert keys(db) == ["beliefs.club"]


def test_the_private_page_has_a_politics_and_beliefs_section(db, tmp_path):
    memory.remember("club", "Joined a debating society", "claude", private="beliefs", db_path=db)
    memory.remember("favourite tea", "Earl Grey", "claude", db_path=db)
    with sqlite3.connect(db) as connection:
        state, revision = memory._load(connection)
    vault = tmp_path / "vault"
    vault.mkdir()
    memory.write_obsidian_page(state, revision, vault=vault)
    public = vault.joinpath(*memory.OBSIDIAN_PAGE).read_text(encoding="utf-8")
    private = vault.joinpath(*memory.PRIVATE_OBSIDIAN_PAGE).read_text(encoding="utf-8")
    assert "debating" not in public and "1 private fact(s)" in public
    assert "## Politics and beliefs" in private and "debating society" in private and "Earl Grey" not in private


def test_an_unknown_private_category_is_refused(db):
    with pytest.raises(ValueError, match="health, financial or beliefs"):
        memory.remember("x", "y", "claude", private="hobbies", db_path=db)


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


def test_claude_can_mark_a_beliefs_fact_and_only_sees_it_through_the_private_look_up(cloud):
    server.configure("memory", "claude")
    tools = server.handle_jsonrpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    remember = next(tool for tool in tools if tool["name"] == "aurelius_memory_remember")
    assert remember["inputSchema"]["properties"]["private"]["enum"] == ["health", "financial", "beliefs"]
    call("aurelius_memory_remember", key="club", value="Joined a debating society", private="beliefs")
    ordinary = call("aurelius_memory_recall")
    assert "debating" not in json.dumps(ordinary) and ordinary["private_hidden"] == 1
    assert [fact["key"] for fact in call("aurelius_memory_recall_private")["facts"]] == ["beliefs.club"]
