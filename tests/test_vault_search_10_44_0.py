"""10.44.0: a read-only search of the owner's working notes, and Lumo's own entry point. Only a made-up vault."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from core.knowledge import vault_search as vault
from integrations.mcp import consensus_mcp_server as server

NOTES = {
    "20 Projects/Kite.md": "---\nupdated: 2026-01-01\n---\n# Kite\n\n## Colours\n\nThe zebra kite is blue. Café colour.\n\n"
                           "The zebra medication is on the shelf.\n\n## Contact\n\nWrite to someone@example.com about zebra string.",
    "50 Agents/Task.md": "# Task\n\nzebra password: hunter2hunter2\n\nA plain zebra line.",
    "50 Agents/Marked.md": "---\nsensitivity: \"sensitive\"\n---\nzebra marked",
    "50 Agents/Coordination/Locks/a/owner.md": "zebra lock",
    "20 Projects/data.txt": "zebra text file",
    "10 Personal/Profile.md": "zebra profile",
    "10 Personal/Private/Health and Money.md": "zebra private",
    "10 Personal/Health and Support.md": "zebra support",
    "40 Sources/Personal Documents.md": "zebra documents",
    "40 Sources/PsiCorpus Context/Personal_Context_Notes.md": "zebra context",
    "40 Sources/Wiki/Old chat.md": "zebra old chat",
}


@pytest.fixture(autouse=True)
def made_up_vault(tmp_path, monkeypatch):
    root = tmp_path / "vault"
    for name, text in NOTES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (tmp_path / "outside.md").write_text("zebra outside", encoding="utf-8")
    monkeypatch.setenv("CONSENSUS_SECOND_BRAIN", str(root))
    monkeypatch.delenv(vault.FOLDERS_ENV, raising=False)
    monkeypatch.setattr(server, "MCP_LOG_PATH", tmp_path / "mcp.log")
    yield root
    server.configure(None, None)


def found(query="zebra"):
    return vault.search(query, 10)


def test_only_working_notes_are_searched():
    result = found()
    assert {match["note"] for match in result["matches"]} == {"20 Projects/Kite.md", "50 Agents/Task.md"}
    texts = " ".join(match["text"] for match in result["matches"])
    assert not any("zebra " + word in texts for word in ("private", "support", "documents", "context", "marked", "lock", "old"))


def test_private_looking_paragraphs_and_secrets_are_left_out_and_counted():
    result = found()
    text = " ".join(match["text"] for match in result["matches"])
    assert "medication" not in text and "hunter2" not in text
    assert result["private_paragraphs_left_out"] == 2
    assert "someone@example.com" not in text and "[email]" in text


def test_accents_headings_and_dates():
    match = found("cafe colour")["matches"][0]
    assert match["note"] == "20 Projects/Kite.md" and match["heading"] == "Kite > Colours" and "blue" in match["text"]
    assert len(match["changed"]) == 10


@pytest.mark.parametrize("setting", ["10 Personal", "10 personal;40 Sources", "10 Personal/Private", ".", "..", "/", "40 Sources/../10 Personal"])
def test_no_setting_opens_the_private_pages(monkeypatch, setting):
    monkeypatch.setenv(vault.FOLDERS_ENV, setting)
    notes = {match["note"] for match in found()["matches"]}
    never = {name for name in NOTES if any(name.startswith(blocked) for blocked in vault.NEVER)}
    assert len(never) == 4 and not notes & never
    for name in never:
        with pytest.raises(ValueError):
            vault.read(name)


def test_a_folder_can_be_added(monkeypatch):
    monkeypatch.setenv(vault.FOLDERS_ENV, "40 Sources/Wiki")
    assert "40 Sources/Wiki/Old chat.md" in {match["note"] for match in found()["matches"]}


@pytest.mark.parametrize("name", ["../outside.md", "20 Projects/../../outside.md", "20 Projects/../10 Personal/Profile.md",
    "20 PROJECTS/../10 personal/private/health and money.md", "50 Agents/Marked.md", "20 Projects/data.txt", "20 Projects",
    "20 Projects/Missing.md", "20 Projects/Kite.md:stream", "50 Agents/Coordination/Locks/a/owner.md", "/etc/passwd.md"])
def test_read_refuses_anything_outside_the_allowed_notes_with_one_answer(name):
    with pytest.raises(ValueError, match="does not exist or may not be read"):
        vault.read(name)


def test_a_link_cannot_lead_out(made_up_vault):
    link = made_up_vault / "20 Projects" / "Link.md"
    try:
        os.symlink(made_up_vault / "10 Personal" / "Private" / "Health and Money.md", link)
    except OSError:
        pytest.skip("links need extra rights on this Windows account")
    with pytest.raises(ValueError):
        vault.read("20 Projects/Link.md")
    assert "zebra private" not in json.dumps(found())


def test_read_hides_private_paragraphs_and_pages_long_notes(made_up_vault):
    note = vault.read("20 Projects/Kite.md")
    assert "blue" in note["text"] and vault.HIDDEN in note["text"] and "medication" not in note["text"]
    assert note["parts"] == 1 and note["private_paragraphs_left_out"] == 1
    (made_up_vault / "20 Projects" / "Long.md").write_text("\n\n".join(["word " * 200] * 40), encoding="utf-8")
    first = vault.read("20 Projects/Long.md")
    assert len(first["text"]) == vault.READ_CHARS and first["parts"] > 1
    assert vault.read("20 Projects/Long.md", first["parts"])["text"]
    with pytest.raises(ValueError):
        vault.read("20 Projects/Long.md", first["parts"] + 1)


@pytest.mark.parametrize("arguments", [{}, {"query": ""}, {"query": "x", "limit": 0}, {"query": "x", "limit": True},
                                       {"query": "x", "folder": "10 Personal"}, {"query": "!!"}])
def test_bad_arguments_are_refused(arguments):
    with pytest.raises(ValueError):
        server.vault_search(arguments)


def test_a_missing_vault_says_so(monkeypatch, tmp_path):
    monkeypatch.setenv("CONSENSUS_SECOND_BRAIN", str(tmp_path / "nowhere"))
    assert found()["status"] == "unavailable"


def test_lumo_gets_reading_tools_only_and_no_private_facts(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(server, "_shared_memory",
                        lambda: type("M", (), {"recall": lambda self, query, **kw: seen.update(kw) or {"facts": []}})())
    server.configure("aurelius_memory_recall", "lumo")
    server.call_tool("aurelius_memory_recall", {})
    assert seen == {"include_private": False}
    offered = [tool for tool in server.TOOLS if tool["name"] in server.LUMO_TOOLS]
    assert len(offered) == len(server.LUMO_TOOLS) == 5 and all(tool["annotations"]["readOnlyHint"] for tool in offered)


def test_the_lumo_entry_point_over_stdio(tmp_path):
    def message(number, method, **params):
        return json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
    lines = [message(1, "initialize", protocolVersion="2025-06-18"), message(2, "tools/list"),
             message(3, "tools/call", name="vault_search", arguments={"query": "zebra kite"}),
             message(4, "tools/call", name="aurelius_memory_recall_private", arguments={"query": "x"}),
             message(5, "tools/call", name="aurelius_memory_remember", arguments={"key": "a", "value": "b"})]
    done = subprocess.run([sys.executable, str(Path(server.__file__).with_name("lumo_mcp_server.py"))], input="\n".join(lines) + "\n",
                          text=True, encoding="utf-8", capture_output=True, timeout=30, cwd=tmp_path,
                          env={**os.environ, "CONSENSUS_MCP_LOG": str(tmp_path / "lumo.log")})
    assert done.returncode == 0, done.stderr
    replies = [json.loads(line) for line in done.stdout.splitlines()]
    assert {tool["name"] for tool in replies[1]["result"]["tools"]} == set(server.LUMO_TOOLS)
    assert "blue" in replies[2]["result"]["content"][0]["text"]
    assert [reply["error"]["code"] for reply in replies[3:]] == [-32602, -32602]


@pytest.mark.parametrize("line", ["**Password**: hunter2hunter2", "_password_: hunter2hunter2", '"password": "hunter2hunter2"',
                                  "`api_key`: hunter2hunter2", "password: hunter2hunter2"])
def test_a_password_with_a_formatted_label_is_left_out(made_up_vault, line):
    (made_up_vault / "20 Projects" / "Login.md").write_text(f"quokka {line}\n\n**A bold quokka** paragraph.", encoding="utf-8")
    result, note = found("quokka"), vault.read("20 Projects/Login.md")
    assert [match["text"] for match in result["matches"]] == ["**A bold quokka** paragraph."]
    assert result["private_paragraphs_left_out"] == note["private_paragraphs_left_out"] == 1
    assert "hunter2" not in note["text"] and "A bold quokka" in note["text"]


@pytest.mark.parametrize("name", ["20 Projects/Mail from someone@example.com.md", "20 Projects/Medication list.md",
                                  "50 Agents/Medication/Plan.md"])
def test_a_note_with_a_private_name_is_neither_found_nor_read(made_up_vault, name):
    path = made_up_vault / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("An ordinary zebra line.", encoding="utf-8")
    result = found()
    assert {match["note"] for match in result["matches"]} == {"20 Projects/Kite.md", "50 Agents/Task.md"}
    with pytest.raises(ValueError, match="does not exist or may not be read"):
        vault.read(name)
