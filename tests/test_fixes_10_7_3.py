"""10.7.3: four minor fixes from the 1 Dec 2026 daily review. Example data only; no server, model or vote is used.

1. `--ping` counted a thinking model's cut-off test answer as a failure, while the settings test calls it working.
2. AURELIUS's mail scan checked for a vote only when it started; a vote started during a long scan shared the card.
3. Undo moved the last of several emails with the same Message-ID; now it moves none and says why.
4. A failed removal after a copy left the inbox email marked deleted; the mark is now taken off again.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import sys
from unittest import mock

import pytest

from config.names import BELLATOR
from core.llm import online
from integrations.attention import backup, organise, scan, sources, store
from tests.test_attention import NOW, message, result
from tests.test_fixes_10_7_2 import FakeClient, box_with


# ---- 1. --ping agrees with the settings test about thinking models ---------------------------------------------

def _ping(monkeypatch, error):
    route = online.parse_route(BELLATOR, "deepseek:deepseek-v4-pro")
    monkeypatch.setattr(online, "status_report", lambda: [])
    monkeypatch.setattr(online, "setting", lambda name, default="": default)
    monkeypatch.setattr(online, "route_for", lambda agent: route if agent == BELLATOR else None)

    def complete(*a, **kw):
        raise online.OnlineModelError(error)
    monkeypatch.setattr(online, "complete", complete)
    monkeypatch.setattr(sys, "argv", ["online", "--ping"])
    return online.main()


@pytest.fixture
def deepseek(monkeypatch):
    for name in ("CONSENSUS_ONLINE_MODELS", "DEEPSEEK_API_KEY", online.ENV_PREFIX + BELLATOR):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CONSENSUS_ONLINE_ENV_FILE", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-not-a-real-key")


def test_ping_counts_a_thinking_model_as_answered(monkeypatch, capsys, deepseek):
    assert _ping(monkeypatch, "deepseek:deepseek-v4-pro did not finish its answer (length).") == 0
    assert "answered (it thinks before answering)" in capsys.readouterr().out


def test_ping_still_fails_on_another_error(monkeypatch, capsys, deepseek):
    assert _ping(monkeypatch, "DeepSeek rejected the API key (DEEPSEEK_API_KEY).") == 1


# ---- 2. the mail scan stops when a vote starts ---------------------------------------------------------------

@pytest.fixture
def attention_home(tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONAL_ATTENTION_HOME", str(tmp_path))
    monkeypatch.setattr(store, "utcnow", lambda: NOW)
    from integrations.attention import config
    return config.load()


def test_a_vote_started_during_the_scan_leaves_the_rest_for_later(attention_home, monkeypatch):
    mail = [message(f"m{i}", "inbox", NOW - timedelta(hours=i + 1), "Are you free Saturday?",
                    sender=f"P{i} <p{i}@example.com>", subject=f"Plan {i}") for i in range(3)]
    classified = []

    def classifier(thread):
        classified.append(thread["key"])
        return result()
    monkeypatch.setattr(scan, "voters_busy", lambda: bool(classified))  # a vote starts after the first call

    def reader(now):
        threads = sources.mail_threads("gmail", mail, now, 7)
        return threads, {"email:gmail": {"status": "ok", "threads": len(threads)}}
    summary = scan.run(NOW, settings=attention_home, readers={"email": reader}, classifier=classifier,
                       availability=lambda e, n: {"status": "unknown"},
                       drafter=lambda *a, **kw: pytest.fail("drafted during a vote"), notify=lambda *a: None)
    assert len(classified) == 1
    assert (summary["pending"], summary["deferred"], summary["processed"]) == (2, "vote", 1)
    with store.connect() as db:
        done = db.execute("SELECT COUNT(*) FROM threads WHERE processed_fingerprint=fingerprint").fetchone()[0]
    assert done == 1


def test_the_organiser_waits_when_a_vote_started_during_the_scan(monkeypatch):
    busy = iter([False])  # free when the scan starts, busy once it ends
    monkeypatch.setattr("integrations.mcp.tribunal_job.voters_busy", lambda: next(busy, True))
    monkeypatch.setattr(backup.scan, "run", lambda: {"status": "ok"})
    monkeypatch.setattr(backup.config, "load", lambda: {"organise_mail": True, "memory_review": False})
    monkeypatch.setattr(organise, "run", lambda: pytest.fail("organised during a vote"))
    logged = []
    monkeypatch.setattr(backup, "log", logged.append)
    assert backup.main(["scan"]) == 0
    assert logged[-1] == "organise deferred: tribunal deliberating"


# ---- 3. undo never guesses between emails with the same id --------------------------------------------------

class SearchClient(FakeClient):
    def __init__(self, found):
        super().__init__(caps=b"IMAP4rev1 MOVE UIDPLUS")
        self.found = found

    def uid(self, command, *args):
        if command == "search":
            self.sent.append((command, *args))
            return "OK", [self.found]
        return super().uid(command, *args)


def test_find_returns_nothing_when_two_emails_share_an_id():
    box = box_with(SearchClient(b"4 9"))
    assert box.find("Shops", "<same@example.test>") is None and box.ambiguous is True
    box = box_with(SearchClient(b"9"))
    assert box.find("Shops", "<one@example.test>") == b"9" and box.ambiguous is False


def test_undo_moves_nothing_when_the_id_is_ambiguous(tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONAL_ATTENTION_HOME", str(tmp_path))
    account = {"id": "example", "kind": "imap", "enabled": True}
    monkeypatch.setattr(organise, "accounts", lambda settings: [account])
    with organise.connect() as db:
        organise.moved(db, "example", {"message_id": "<same@example.test>", "subject": "Order", "ref": "r1",
                                       "sender": "shop@example.test"}, "INBOX", "Shops", NOW)
        move_id = db.execute("SELECT id FROM moves").fetchone()[0]
    client = SearchClient(b"4 9")
    text = organise.undo(move_id, opener=lambda a: box_with(client), settings={})
    assert text.startswith("More than one email")
    assert not any(sent[0] == "MOVE" for sent in client.sent)
    with organise.connect() as db:
        assert db.execute("SELECT undone_at FROM moves WHERE id=?", (move_id,)).fetchone()[0] is None


# ---- 4. a failed removal takes the deleted mark off again ---------------------------------------------------

def test_a_failed_expunge_takes_the_deleted_mark_off():
    client = FakeClient(fail={"EXPUNGE"})
    with pytest.raises(RuntimeError):
        box_with(client).move("INBOX", b"42", "Shops")
    assert ("STORE", b"42", "-FLAGS.SILENT", "(\\Deleted)") in client.sent


def test_a_good_move_sends_no_unmark():
    client = FakeClient()
    assert box_with(client).move("INBOX", b"42", "Shops") is True
    assert not any(sent[0] == "STORE" and sent[2] == "-FLAGS.SILENT" for sent in client.sent)
