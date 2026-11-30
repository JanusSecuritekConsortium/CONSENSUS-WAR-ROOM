"""10.3.0: one shared memory for AURELIUS, Claude and Codex (owner, 30 Nov 2026: "Share everything").

Claude and Codex start the CONSENSUS MCP server with "--only memory --origin claude|codex": they get the three
shared-memory tools and nothing else, and their saves say who made them. No real Msty database: a stand-in.
"""
from __future__ import annotations

import json

import pytest

from integrations.mcp import consensus_mcp_server as server
from integrations.msty import aurelius_memory as memory


@pytest.fixture(autouse=True)
def reset_server():
    yield
    server.configure(None, None)


def call(method, **params):
    return server.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})


def test_memory_only_offers_the_three_memory_tools():
    server.configure("memory", "claude")
    names = [tool["name"] for tool in call("tools/list")["result"]["tools"]]
    assert sorted(names) == sorted(server.MEMORY_TOOLS)
    assert call("initialize")["result"]["serverInfo"]["name"] == "AURELIUS shared memory"
    # The origin is fixed by the server, so the client is not asked for one.
    remember = next(tool for tool in call("tools/list")["result"]["tools"] if tool["name"] == "aurelius_memory_remember")
    assert "origin" not in remember["inputSchema"]["properties"]


def test_memory_only_refuses_every_other_tool():
    server.configure("memory", "codex")
    for name in ("aurelius_publish_briefing", "tribunal_deliberate", "read_project_file", "consensus_status"):
        response = call("tools/call", name=name, arguments={})
        assert "error" in response and "Unknown tool" in response["error"]["message"]


def test_saves_are_labelled_with_the_assistant_that_made_them(monkeypatch):
    seen = []

    class Memory:
        def remember(self, key, value, origin, private=None):
            seen.append(("remember", key, origin))
            return {"saved": True}

        def forget(self, key, origin):
            seen.append(("forget", key, origin))
            return {"forgotten": True}
    monkeypatch.setattr(server, "_shared_memory", lambda: Memory())
    server.configure("memory", "claude")
    # Even if the client claims another origin, the server's own label wins.
    call("tools/call", name="aurelius_memory_remember", arguments={"key": "favourite tea", "value": "Earl Grey", "origin": "telegram"})
    call("tools/call", name="aurelius_memory_forget", arguments={"key": "favourite tea"})
    assert seen == [("remember", "favourite tea", "claude"), ("forget", "favourite tea", "claude")]


def test_without_options_the_server_is_unchanged():
    server.configure(None, None)
    names = {tool["name"] for tool in call("tools/list")["result"]["tools"]}
    assert set(server.MEMORY_TOOLS) <= names and "tribunal_deliberate" in names
    assert call("initialize")["result"]["serverInfo"]["name"] == "CONSENSUS MCP"


def test_an_unknown_tool_name_in_only_is_refused():
    with pytest.raises(ValueError, match="Unknown tools for --only"):
        server.configure("aurelius_memory_recall,not_a_tool", None)


def test_the_memory_accepts_claude_and_codex_as_origins():
    assert {"claude", "codex"} <= set(memory.ORIGINS)
    with pytest.raises(ValueError, match="Origin must be one of"):
        memory.remember("tea", "Earl Grey", "somewhere-else", db_path=None)


def test_a_claude_save_says_so_in_its_note(tmp_path):
    import sqlite3
    path = tmp_path / "msty.db"
    with sqlite3.connect(path) as db:
        db.executescript('''
        CREATE TABLE memory_packs(id PRIMARY KEY,title,archived DEFAULT 0,current_revision_id,updated_at);
        CREATE TABLE memory_pack_revisions(id PRIMARY KEY,pack_id,revision_number,state_json,revision_reason,created_at,UNIQUE(pack_id,revision_number));
        CREATE TABLE memory_pack_search_docs(id INTEGER PRIMARY KEY,pack_id UNIQUE,revision_id,title,summary,tags_json,content_text,updated_at);
        CREATE VIRTUAL TABLE memory_pack_fts USING fts5(title,summary,tags,content_text);
        ''')
        state = {'summary': '', 'facts': [], 'constraints': [], 'decisions': [], 'open_tasks': [], 'open_questions': [],
                 'artifacts': [], 'changes_since_last_revision': [], 'evidence_refs': []}
        db.execute('INSERT INTO memory_packs(id,title,current_revision_id) VALUES(?,?,?)', (memory.PACK_ID, memory.PACK_ID, 'first'))
        db.execute('INSERT INTO memory_pack_revisions(id,pack_id,revision_number,state_json) VALUES(?,?,?,?)',
                   ('first', memory.PACK_ID, 1, json.dumps(state)))
    assert memory.remember("favourite tea", "Earl Grey", "claude", db_path=path)["saved"]
    fact = memory.recall("favourite tea", db_path=path)["facts"][0]
    assert fact["value"] == "Earl Grey" and "via claude" in json.dumps(fact)
