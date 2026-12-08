"""10.12.4, owner (4 Dec 2026): "what else can be improved? keep working". Five low-risk proposals from the Codex
reviews that change no vote's outcome: 25 (a correction message cannot push a retry over the model's window),
27 (the mail organiser no longer copies an email again every run when iCloud keeps the original), 30 (a history
lock left by a crash no longer blocks every later save), 37 (the phone page and the profile menu cannot undo each
other's change) and 38 (LIVE DELIBERATION keeps the whole vote). Example data only; no window, mail server or
model is touched."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import history
from core.identity import store
from core.models import Vote, VoteValue
from core.prompting import fit
from integrations.attention import organise
from integrations.msty.runtime import correction_request, cut_off_request

ROOT = Path(__file__).resolve().parents[1]


# ---- 30: a stale history lock -----------------------------------------------------------------------------------

def test_a_history_lock_left_by_a_crash_is_removed_and_logged(tmp_path, monkeypatch):
    events = []
    monkeypatch.setattr(history, "log_event", lambda kind, payload=None, **kw: events.append((kind, payload)))
    lock = tmp_path / "decision_history.json.lock"
    lock.write_text("")
    old = time.time() - history.STALE_LOCK_SECONDS - 5
    os.utime(lock, (old, old))
    handle = history._acquire_lock(lock, timeout_seconds=1)
    history._release_lock(handle, lock)
    assert events and events[0][0] == "decision_history_lock_stale_removed" and events[0][1]["age_seconds"] >= 120
    assert not lock.exists()


def test_a_fresh_history_lock_is_still_waited_for(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "log_event", lambda *a, **kw: None)
    lock = tmp_path / "decision_history.json.lock"
    lock.write_text("")
    with pytest.raises(RuntimeError, match="Timed out"):
        history._acquire_lock(lock, timeout_seconds=0.2)
    assert lock.exists()  # another program's lock is never taken away


# ---- 37: the profiles are changed by one program at a time --------------------------------------------------------

PIN = "example-pin-1"


def test_a_change_waits_for_another_programs_change(tmp_path):
    path = tmp_path / "users.json"
    store.add_operator("Owner", PIN, path=path)
    lock = path.with_name("users.json.lock")
    lock.write_text("")  # another program is changing the file
    threading.Timer(0.4, lock.unlink).start()
    started = time.monotonic()
    store.add_operator("Guest", "guest-pin-1", path=path)
    assert time.monotonic() - started >= 0.3
    assert [o.name for o in store.list_operators(path)] == ["Owner", "Guest"]
    assert not lock.exists()


def test_a_busy_or_stale_profile_lock(tmp_path, monkeypatch):
    path = tmp_path / "users.json"
    store.add_operator("Owner", PIN, path=path)
    lock = path.with_name("users.json.lock")
    lock.write_text("")
    monkeypatch.setattr(store, "FILE_LOCK_WAIT_SECONDS", 0.2)
    with pytest.raises(store.IdentityError, match="busy"):
        store.change_pin("Owner", "example-pin-2", path=path)
    old = time.time() - store.STALE_FILE_LOCK_SECONDS - 5
    os.utime(lock, (old, old))  # left by a program that stopped mid-change
    store.change_pin("Owner", "example-pin-2", path=path)
    assert store.verify_pin("Owner", "example-pin-2", path=path).ok


def test_windows_holding_the_file_for_a_moment_is_retried(tmp_path, monkeypatch):
    path = tmp_path / "users.json"
    store.add_operator("Owner", PIN, path=path)
    monkeypatch.setattr(store, "_RETRY_DELAYS", (0, 0, 0))
    real_replace, real_read = os.replace, Path.read_text
    refusals = {"replace": 2, "read": 2}

    def replace(source, target):
        if refusals["replace"]:
            refusals["replace"] -= 1
            raise PermissionError("in use")
        return real_replace(source, target)

    def read_text(self, *args, **kwargs):
        if self == path and refusals["read"]:
            refusals["read"] -= 1
            raise PermissionError("in use")
        return real_read(self, *args, **kwargs)

    monkeypatch.setattr(store.os, "replace", replace)
    monkeypatch.setattr(Path, "read_text", read_text)
    store.set_pc_check(False, path=path)
    assert store.pc_check_on(path) is False and refusals == {"replace": 0, "read": 0}
    monkeypatch.setattr(store.os, "replace", lambda *a: (_ for _ in ()).throw(PermissionError("in use")))
    with pytest.raises(store.IdentityError, match="could not be saved"):
        store.set_pc_check(True, path=path)
    assert not list(tmp_path.glob("*.tmp"))  # no half-written copy left behind


WRONG_PINS = """
import sys, time
from pathlib import Path
from core.identity import store
path = Path(sys.argv[1])
for step in range(20):
    store.verify_pin("Guest", "wrong-pin-0", path=path, now=time.time() + step * 1000)
    time.sleep(0.05)  # the phone page itself waits after every wrong PIN
"""


def test_wrong_pins_from_another_program_and_owner_changes_never_undo_each_other(tmp_path):
    path = tmp_path / "users.json"
    store.add_operator("Owner", PIN, path=path)
    store.add_operator("Guest", "guest-pin-1", path=path)
    phone = subprocess.Popen([sys.executable, "-c", WRONG_PINS, str(path)], cwd=ROOT)
    changes = 0
    try:
        while phone.poll() is None:  # the owner keeps adding and removing a profile while the phone counts PINs
            store.add_operator("Temp", "temp-pin-1", path=path)
            store.remove_operator("Temp", path=path)
            changes += 1
            time.sleep(0.05)  # still far quicker than a person in the profile menu
    finally:
        phone.wait(timeout=120)
    assert phone.returncode == 0 and changes >= 3
    guest = store._find(store._read(path), "Guest")
    assert guest["failed_attempts"] == 20  # no wrong PIN lost to an owner's save
    assert [o.name for o in store.list_operators(path)] == ["Owner", "Guest"]  # no removed profile back


def test_the_phone_says_busy_instead_of_failing(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from core import identity
    from integrations.phone import server

    path = tmp_path / "users.json"
    monkeypatch.setattr(store, "USERS_PATH", path)
    identity.add_operator("Owner", PIN)
    client = TestClient(server.create_app(jobs_dir=tmp_path / "jobs", sleep=lambda seconds: None))

    def busy(*args, **kwargs):
        raise store.IdentityError("The operator file is busy. Try again in a moment.")

    monkeypatch.setattr(identity, "verify_pin", busy)
    reply = client.post("/phone/v1/login", json={"name": "Owner", "pin": PIN})
    assert reply.status_code == 503 and "busy" in reply.json()["detail"]
    assert "consensus_phone" not in reply.cookies


# ---- 25: a correction fits the room kept for it -----------------------------------------------------------------

def test_a_correction_never_outgrows_the_room_kept_for_it():
    problems = ", ".join(f"quote for source https://example.org/archive/item-{n} was not found" for n in range(60))
    message = correction_request(problems)
    assert len(message) <= fit.CORRECTION_RESERVE_CHARS
    assert message.count("item-") < 60 and "further problems" in message
    assert len(cut_off_request()) <= fit.CORRECTION_RESERVE_CHARS
    short = correction_request("missing vote result")
    assert "missing vote result." in short and "further problems" not in short


def test_every_prompt_keeps_that_room_free():
    base = int((fit.CONTEXT_TOKENS - 1600 - fit.MARGIN_TOKENS) * fit.CHARS_PER_TOKEN)
    assert fit.char_budget(1600) == base - fit.CORRECTION_RESERVE_CHARS


# ---- 38: LIVE DELIBERATION keeps the whole vote ---------------------------------------------------------------------

def test_live_deliberation_keeps_every_answer_of_the_vote(monkeypatch):
    from config.names import AETERNUM, BELLATOR, RATIONALIS
    from config.runtime import RuntimeConfig
    from ui import flet_app

    voters = (AETERNUM, RATIONALIS, BELLATOR)

    def cast_votes(self, *args, on_event=None, **kwargs):
        for turn in range(36):  # three voters, three phases, four runs
            agent = voters[turn % 3]
            vote = Vote(agent, "security", VoteValue.ABSTAIN, .5, f"Answer {turn}.", model="fixture-model")
            on_event({"type": "vote_received", "round": turn // 3 + 1, "phase": "assessment", "agent_id": agent,
                      "vote": vote})
        raise RuntimeError("stop after the answers")

    monkeypatch.setattr(flet_app.VotingOrchestrator, "cast_votes", cast_votes)
    state = flet_app.create_gui_state("MILITARY", RuntimeConfig(theme="military", backend="mock"))
    with pytest.raises(RuntimeError):
        flet_app.submit_proposal_live_for_gui(state, "Should the team tidy the shared folder?", skip_animations=True)
    bodies = [record["body"] for record in state.deliberation_records]
    assert len(bodies) == 36 and "Answer 0." in bodies[0]  # the opening round is still there
    assert flet_app.MAX_DELIBERATION_RECORDS >= 36


# ---- 27: the mail organiser and a copy iCloud would not remove ---------------------------------------------------

class StubbornBox:
    """A server without MOVE whose first removal fails: the copy reaches the folder, the original stays."""

    def __init__(self, refuse=False):
        self.validity, self.ambiguous, self.refuse = "7", False, refuse
        self.data = {"INBOX": [{"uid": 10, "id": "<m10@example.test>", "from": "Shop <a@shop.test>",
                                "subject": "Order shipped"}], "Shopping": [], "Sent": [], "Trash": []}
        self.removals_refused = 1

    def folders(self):
        flags = {"Sent": {"\\sent"}, "Trash": {"\\trash"}}
        return [{"raw": raw, "name": raw, "delimiter": "/", "flags": flags.get(raw, set())} for raw in self.data]

    def uids(self, raw, since=None):
        return [str(m["uid"]).encode() for m in self.data[raw]]

    def _get(self, raw, uid):
        return next(m for m in self.data[raw] if str(m["uid"]).encode() == uid)

    def headers(self, raw, uid, fields="FROM LIST-ID"):
        m = self._get(raw, uid)
        return {"from": m["from"], "subject": m["subject"], "list-id": "", "message-id": m["id"], "references": "",
                "in-reply-to": "", "flagged": False}

    def snippet(self, raw, uid):
        return ""

    def find(self, raw, message_id):
        found = [m for m in self.data[raw] if m["id"] == message_id]
        return str(found[0]["uid"]).encode() if len(found) == 1 else None

    def move(self, source, uid, target):
        if self.refuse:
            return False
        self.data[target].append(dict(self._get(source, uid)))  # the copy
        if not self.remove(source, uid):
            raise organise.CopiedNotRemoved("Copied to the folder but not removed from the source folder")
        return True

    def remove(self, source, uid):
        if self.removals_refused:
            self.removals_refused -= 1
            return False
        self.data[source].remove(self._get(source, uid))
        return True

    def create(self, raw):
        self.data[raw] = []

    def close(self):
        pass


def _run(box, home, monkeypatch, answers):
    from integrations.attention import config
    calls = []

    def post(url, json=None, timeout=None):
        calls.append(1)

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"message": {"content": __import__("json").dumps(answers)}}
        return Response()

    monkeypatch.setenv("PERSONAL_ATTENTION_HOME", str(home))
    monkeypatch.setattr(organise, "accounts", lambda settings: [{"id": "work", "kind": "imap", "enabled": True}])
    settings = dict(config.load(), organise_mail=True)
    result = organise.run(settings=settings, now=organise.datetime(2026, 11, 2, 9, tzinfo=organise.timezone.utc),
                          opener=lambda account: box, notify=lambda db, limit, now: 0, post=post)
    return result, calls


SURE = {"folder": "Shopping", "new_folder": None, "alternatives": [], "confidence": 0.95, "reason": "example"}


def test_a_copy_the_server_kept_is_finished_next_run_without_a_second_copy(tmp_path, monkeypatch):
    box = StubbornBox()
    first, _ = _run(box, tmp_path, monkeypatch, SURE)
    assert first["accounts"]["work"]["held"] == 1
    assert len(box.data["Shopping"]) == 1 and len(box.data["INBOX"]) == 1  # copied, original still there
    second, calls = _run(box, tmp_path, monkeypatch, SURE)
    assert second["accounts"]["work"]["moved"] == 1 and calls == []  # no model call, no new copy
    assert len(box.data["Shopping"]) == 1 and box.data["INBOX"] == []
    with organise.connect(tmp_path) as db:
        assert db.execute("SELECT status FROM decisions").fetchone()["status"] == "moved"
        assert db.execute("SELECT count(*) FROM moves").fetchone()[0] == 1  # the move can be undone


def test_a_refused_move_is_held_instead_of_asking_the_model_every_run(tmp_path, monkeypatch):
    box = StubbornBox(refuse=True)
    first, calls = _run(box, tmp_path, monkeypatch, SURE)
    assert first["accounts"]["work"]["held"] == 1 and len(calls) == 1
    second, calls = _run(box, tmp_path, monkeypatch, SURE)
    assert calls == [] and second["accounts"]["work"]["held"] == 0
    assert box.data["Shopping"] == [] and len(box.data["INBOX"]) == 1


def test_an_answer_whose_original_stays_is_finished_next_run(tmp_path, monkeypatch):
    box = StubbornBox()
    unsure = {**SURE, "confidence": 0.5, "alternatives": ["Shopping"]}
    first, _ = _run(box, tmp_path, monkeypatch, unsure)
    assert first["accounts"]["work"]["asked"] == 1
    question = organise.pending(limit=5)[0]
    reply = organise.file(question["id"], "Shopping", opener=lambda account: box,
                          settings=dict(__import__("integrations.attention.config", fromlist=["load"]).load(),
                                        organise_mail=True))
    assert "remove it on the next sorting run" in reply
    assert len(box.data["Shopping"]) == 1 and len(box.data["INBOX"]) == 1
    second, calls = _run(box, tmp_path, monkeypatch, unsure)
    assert second["accounts"]["work"]["moved"] == 1 and calls == [] and box.data["INBOX"] == []
    assert len(box.data["Shopping"]) == 1  # still one copy


def test_the_imap_copy_error_is_its_own_kind():
    assert issubclass(organise.CopiedNotRemoved, RuntimeError)  # callers that catch RuntimeError still do
