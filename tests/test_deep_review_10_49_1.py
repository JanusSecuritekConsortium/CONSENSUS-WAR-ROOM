"""10.49.1: the faults of Codex's deep review of 27 Dec 2026. Every example is made up; no real memory, mail or model."""
from __future__ import annotations

import json
import sqlite3
from datetime import timedelta

import pytest

from core import history
from integrations.attention import store
from integrations.msty import aurelius_memory as memory
from tests import test_attention as attention
from tests.test_aurelius_msty_guard_10_5_2 import db, msty_saves  # noqa: F401 (db is a fixture)
from tests.test_noos_multi_threshold_bindings import points


# ---- 1. private facts, when the repair after a save by Msty Go fails --------------------------------------------

@pytest.fixture
def busy(db, monkeypatch):  # noqa: F811
    """Msty Go saved a private fact under a plain key, and the database is locked when it is looked up."""
    memory.remember("favourite colour", "Green", "telegram", db_path=db)
    msty_saves(db, change=lambda facts: facts.append(
        {'id': 'm1', 'key': 'evening routine', 'value': 'Takes 20 mg of examplamine', 'status': 'current', 'note': ''}))

    def locked(**_):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(memory, "arrange_for_msty", locked)
    return db


def test_a_failed_repair_never_shows_a_private_fact(busy):
    found = memory.recall("evening", include_private=False, db_path=busy)
    assert not found["found"] and found["private_hidden"] == 1
    everything = memory.recall("", include_private=False, db_path=busy)
    missed = memory.recall("nothing like this", include_private=False, db_path=busy)
    assert [fact["key"] for fact in everything["facts"]] == ["favourite_colour"]
    for answer in (found, everything, missed):
        assert "examplamine" not in json.dumps(answer) and "evening" not in json.dumps(answer)


def test_aurelius_and_an_authorised_look_up_still_find_it(busy):
    assert memory.recall("evening", db_path=busy)["found"]
    [fact] = memory.recall("evening", only_private=True, db_path=busy)["facts"]
    assert fact["key"] == "health.evening_routine"


def test_the_ordinary_obsidian_page_never_shows_it_either():
    state = {"facts": [{"key": "evening routine", "value": "Takes 20 mg of examplamine", "status": "current"},
                       {"key": "favourite_colour", "value": "Green", "status": "current"}]}
    page = memory.obsidian_page(state, 1)
    assert "examplamine" not in page and "Green" in page and "1 private fact(s)" in page
    assert "examplamine" in memory.private_obsidian_page(state, 1)
    assert state["facts"][0]["key"] == "evening routine"  # drawing a page changes nothing


# ---- 3. opposite conditions -------------------------------------------------------------------------------------

@pytest.mark.parametrize("first, second", [
    ("Turn on audit logging before deployment", "Turn off audit logging before deployment"),
    ("Turn audit logging on", "Turn audit logging off"),
    ("Allow public access to the reports", "Block public access to the reports"),
    ("Include the archive folder in the backup", "Exclude the archive folder from the backup"),
    ("Activar el registro de accesos", "Desactivar el registro de accesos"),
    ("Permitir el acceso externo", "Prohibir el acceso externo"),
    ("Do not store customer emails but log access", "Store customer emails but do not log access"),
    ("Disable audit logging and enable alerts", "Enable audit logging and disable alerts"),
])
def test_opposite_conditions_are_for_the_owner_to_decide(first, second):
    for order in ((first, first, second), (second, first, first)):
        answer = points(*order)
        assert not answer["settled"]
        assert "Voters differ:" in answer["decide"][0]


@pytest.mark.parametrize("first, second", [
    ("Turn on audit logging", "Enable audit logging"),
    ("Never store customer emails", "Do not keep customer emails"),
    ("Do not store customer emails after 30 days", "Customer emails are not stored after 30 days"),
    ("Do not deploy without a backup", "Without a backup, do not deploy"),
    ("Allow a refund within 30 days", "Permit a refund within 30 days"),
])
def test_the_same_condition_in_other_words_is_still_settled(first, second):
    answer = points(first, second, first)
    assert len(answer["settled"]) == 1 and not answer["decide"]


# ---- 4. importing the old history -------------------------------------------------------------------------------

def old_records(folder, count=1):
    path = folder / "legacy.json"
    path.write_text(json.dumps([{"session_id": f"s{n}", "timestamp": "2026-01-01T00:00:00", "query": f"Paint door {n}?",
                                 "verdict": "APPROVE", "votes": {}} for n in range(count)]), encoding="utf-8")
    return path


@pytest.mark.parametrize("damaged", [b'[{"query": "cut off', b'{"votes": "an object, not a list"}', b"\xff\xfe\x00bad"])
def test_a_damaged_history_is_left_as_it_is(tmp_path, damaged):
    target = tmp_path / "history.json"
    target.write_bytes(damaged)
    with pytest.raises(RuntimeError, match="Decision history"):
        history.migrate_legacy_history(old_records(tmp_path), target)
    assert target.read_bytes() == damaged
    assert sorted(path.name for path in tmp_path.iterdir()) == ["history.json", "legacy.json"]  # no lock left


def test_old_records_never_push_out_current_votes(tmp_path):
    target = tmp_path / "history.json"
    current = [{"query": f"Current {n}?"} for n in range(999)]
    target.write_text(json.dumps(current), encoding="utf-8")
    legacy = old_records(tmp_path, 3)
    assert history.migrate_legacy_history(legacy, target) == 1
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert len(saved) == 1000 and saved[1:] == current and saved[0]["query"] == "Paint door 2?"
    assert history.migrate_legacy_history(legacy, target) == 0


def test_importing_twice_adds_nothing_twice(tmp_path):
    target = tmp_path / "history.json"
    legacy = old_records(tmp_path, 2)
    assert [history.migrate_legacy_history(legacy, target) for _ in range(2)] == [2, 0]
    assert len(json.loads(target.read_text(encoding="utf-8"))) == 2


def test_the_import_waits_for_a_vote_that_is_being_saved(tmp_path, monkeypatch):
    target = tmp_path / "history.json"
    seen = []
    real = history._acquire_lock
    monkeypatch.setattr(history, "_acquire_lock", lambda path, *a: seen.append(path.name) or real(path, *a))
    history.migrate_legacy_history(old_records(tmp_path), target)
    assert seen == ["history.json.lock"]


# ---- 5. a promise is not the answer -----------------------------------------------------------------------------

class PromiseTests(attention.AttentionTests):
    """The scan with a made-up mailbox (the helpers of test_attention, none of its tests)."""

    def later(self, reply, **answer):
        now = attention.NOW
        self.mail = [attention.message("m1", "sent", now - timedelta(hours=6), "Could you send me the report?")]
        self.answers = [attention.result(waiting_on="contact", summary="You asked Laura for the report.")]
        self.scan()
        [wait] = self.items()
        self.mail.append(attention.message("m2", "inbox", now - timedelta(hours=1), reply, refs="<m1@example.com>"))
        self.answers = [attention.result(**answer)]
        self.scan()
        with store.connect() as connection:
            return wait, store.get_item(connection, wait["id"])

    def test_a_promise_keeps_the_wait_open(self):
        wait, after = self.later("I'll send it tomorrow.", waiting_on="contact", summary="Laura will send it tomorrow.")
        self.assertEqual((after["state"], after["summary"]), (store.WAITING_ON_OTHER, "Laura will send it tomorrow."))
        self.assertEqual((after["first_seen_at"], after["title"]), (wait["first_seen_at"], wait["title"]))
        self.assertEqual(len(self.items()), 1)

    def test_an_unsure_reading_keeps_it_open_unchanged(self):
        wait, after = self.later("Ok!", waiting_on="contact", confidence=0.2, summary="Unclear.")
        self.assertEqual((after["state"], after["summary"]), (store.WAITING_ON_OTHER, wait["summary"]))

    def test_the_report_itself_ends_the_wait(self):
        _, after = self.later("Here is the report.", waiting_on="none", summary="Laura sent the report.")
        self.assertEqual((after["state"], after["resolution"]), (store.COMPLETED, "answered"))


for _name in [name for name in dir(attention.AttentionTests) if name.startswith("test_")]:
    setattr(PromiseTests, _name, None)  # only this file's own tests run here
