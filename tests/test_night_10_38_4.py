"""Three minor fixes of the 22 Dec 2026 review (10.38.4)."""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

import core.memory.session as session
from config.names import BELLATOR
from core.voting.sources import vote_sources
from integrations.phone import page

OWN = {"agent_id": BELLATOR, "status": "completed", "model_fallback": False, "model_fallback_reason": ""}
ONLINE_FAILED = {**OWN, "model_fallback": True, "model_fallback_reason": "online_model_failed"}
FALLBACK = {**OWN, "model_fallback": True, "model_fallback_reason": "runtime_failure"}
ONLINE = {"model": "deepseek:deepseek-chat", "backend": "online:deepseek"}
LOCAL = {"model": "mistral.gguf", "backend": "msty-local"}


# ---- 1: "Answered by" follows the voter's last turn -----------------------------------------------------

@pytest.mark.parametrize("vote, turns, expected", [
    (ONLINE, [ONLINE_FAILED, OWN], "DeepSeek · API"),
    (ONLINE, [OWN, ONLINE_FAILED], "DeepSeek · API (backup)"),
    (LOCAL, [FALLBACK, OWN], "local mistral"),
    (LOCAL, [OWN, FALLBACK], "local mistral (fallback)"),
    (LOCAL, [ONLINE_FAILED, OWN], "local mistral"),
    (LOCAL, [OWN, ONLINE_FAILED], "local mistral (online failed)"),
    (LOCAL, [], "local mistral"),
    (LOCAL, [{**OWN, "status": "not_asked"}, OWN], "not asked"),
])
def test_only_the_last_turn_marks_a_backup(vote, turns, expected):
    assert vote_sources({"votes": {BELLATOR: vote}, "deliberation_transcript": turns}) == f"{BELLATOR} {expected}"


# ---- 2: the phone keeps an answer being typed -----------------------------------------------------------

def _load_tickets() -> str:
    start = page.PAGE.index("async function loadTickets(auto) {")
    return page.PAGE[start:page.PAGE.index("\n}\n", start) + 3]


def test_typed_answers_are_collected_before_the_redraw_and_put_back_after():
    body = _load_tickets()
    assert (body.index("typed[box.dataset.ticket] = answer.value") < body.index("list.textContent = ''")
            < body.index("ticketView(item)") < body.index("answer.value = typed[item.ticket]"))


def test_sign_out_empties_the_list_but_an_expired_sign_in_does_not():
    signout = page.PAGE.split("$('signout').onclick", 1)[1].split("\n", 1)[0]
    assert signout.index("$('tickets').textContent = ''") < signout.index("showLogin()")
    assert "$('tickets')" not in page.PAGE.split("async function showLogin() {", 1)[1].split("\n}\n", 1)[0]


FAKE_PAGE = """
const notes = [], boxFor = (ticket, value) => {
  const answer = value === null ? null : {value};
  return {dataset: {ticket}, answer, querySelector: () => answer};
};
const list = {
  boxes: [], text: '',
  set textContent(text) { this.boxes = []; this.text = text; },
  querySelectorAll() { return this.boxes; },
  appendChild(box) { this.boxes.push(box); return box; },
};
let reply;
const api = async () => reply, $ = () => list, showLogin = () => 'login', writingAnswer = () => false;
const note = (...args) => { notes.push(args); };
const ticketView = item => boxFor(item.ticket, item.asks ? '' : null);
const shown = () => list.boxes.map(box => [box.dataset.ticket, box.answer && box.answer.value]);
(async () => {
  const out = {}, start = () => { list.boxes = [boxFor('a', 'my answer'), boxFor('b', ' '), boxFor('c', 'sent')]; list.text = ''; };
  start(); reply = {ok: true, status: 200, data: {proposals: [{ticket: 'new', asks: true}, {ticket: 'a', asks: true}, {ticket: 'b', asks: true}, {ticket: 'c'}]}};
  await loadTickets(); out.redrawn = shown();
  start(); reply = {ok: false, status: 500, data: {}};
  await loadTickets(); out.kept = shown(); out.notes = [...notes];
  list.boxes = [boxFor('b', '')];
  await loadTickets(); out.empty = [shown(), list.text];
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_the_redraw_in_a_small_fake_page(tmp_path):
    script = tmp_path / "page.js"
    script.write_text(_load_tickets() + FAKE_PAGE, encoding="utf-8")
    run = subprocess.run([shutil.which("node"), str(script)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["redrawn"] == [["new", ""], ["a", "my answer"], ["b", ""], ["c", None]]
    assert out["kept"] == [["a", "my answer"], ["b", " "], ["c", "sent"]]
    assert out["notes"] == [["submitNote", "Could not load.", "bad"]]
    assert out["empty"] == [[], "Could not load."]


# ---- 3: a damaged session memory that cannot be moved ---------------------------------------------------

@pytest.mark.parametrize("damaged", [b"{not json", b"[1, 2]", b'{"version": 1, "sessions": {"a": 1}}'])
def test_a_damaged_file_that_cannot_be_moved_stops_no_vote_and_is_not_replaced(tmp_path, monkeypatch, damaged):
    path = tmp_path / "session_memory.json"
    path.write_bytes(damaged)
    events, replace = [], session.os.replace

    def held(source, target):
        if str(source) == str(path):
            raise PermissionError("held by another program")
        return replace(source, target)

    monkeypatch.setattr(session, "CONTEXT_INDEX_PATH", tmp_path / "context_index.json")
    monkeypatch.setattr(session, "log_event", lambda name, *args, **kwargs: events.append(name))
    monkeypatch.setattr(session, "log_error", lambda *args, **kwargs: None)
    monkeypatch.setattr(session.os, "replace", held)
    assert session.load_session_memory(path)["sessions"] == []
    assert "session_memory_backup_failed" in events
    with pytest.raises(session.SessionMemoryError, match="could not be backed up"):
        session.upsert_session_record({"session_id": "new"}, path)
    assert path.read_bytes() == damaged
