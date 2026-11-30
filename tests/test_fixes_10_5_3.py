"""10.5.3: the three minor fixes of the 30 Nov Codex review. Example facts and messages are made up."""
from __future__ import annotations

import sqlite3

import pytest

from integrations.msty import aurelius_memory as memory
from integrations.msty import memory_learning as learning
from tests.test_aurelius_msty_guard_10_5_2 import LONG, current, db, msty_saves  # noqa: F401  (db is a fixture)


# 1. The guard keeps a deliberate shorter edit.

def test_cut_by_msty_only_for_values_msty_really_cuts():
    assert not memory._cut_by_msty("Walk on Saturdays and Sundays", "Walk on Saturdays")
    assert memory._cut_by_msty(LONG, ' '.join(LONG.split())[:400].strip())
    assert not memory._cut_by_msty(LONG, LONG[:200])  # a long value shortened by hand is kept too


def test_a_shorter_edit_in_msty_go_stays(db):
    memory.remember("walks", "Walk on Saturdays and Sundays", "telegram", db_path=db)
    memory.remember("walking routes", LONG, "telegram", db_path=db)

    def change(facts):
        for fact in facts:
            if fact['key'] == 'walks':
                fact['value'] = 'Walk on Saturdays'
    msty_saves(db, change=change)
    memory.recall("", db_path=db)
    assert current(db)["walks"] == "Walk on Saturdays"
    assert current(db)["walking_routes"] == LONG  # the value Msty cut at 400 still comes back


# 2. Nightly learning never skips a message saved while it reads.

def test_a_message_saved_while_reading_is_left_for_next_time(tmp_path, monkeypatch):
    path = tmp_path / "msty.db"
    with sqlite3.connect(path) as setup:
        setup.executescript('CREATE TABLE bots(id PRIMARY KEY, name); CREATE TABLE conversations(id PRIMARY KEY, bot_id);'
                            'CREATE TABLE messages(id PRIMARY KEY, conversation_id, role, content, created_at);')
        setup.execute("INSERT INTO bots VALUES('tg','AURELIUS')")
        setup.execute("INSERT INTO conversations VALUES('c1','tg')")
        setup.execute("INSERT INTO messages VALUES('m1','c1','user','I would like walks on Saturday mornings','2026-11-30T10:00:00Z')")
    real_connect = sqlite3.connect

    class Racing:
        """A read connection where another message is saved right after the newest rowid is read."""
        def __init__(self, *args, **kwargs):
            self.inner = real_connect(*args, **kwargs)

        def execute(self, sql, *args):
            result = self.inner.execute(sql, *args)
            if 'MAX(rowid)' in sql:
                rows = result.fetchall()
                with real_connect(path) as writer:
                    writer.execute("INSERT INTO messages VALUES('m2','c1','user','I also like walks on Sundays now','2026-11-30T10:01:00Z')")
                return iter_result(rows)
            return result

        def close(self):
            self.inner.close()

    class iter_result(list):
        def fetchone(self):
            return self[0] if self else None

        def fetchall(self):
            return list(self)

    monkeypatch.setattr(learning.sqlite3, 'connect', Racing)
    found, last = learning.new_messages(0, db_path=path)
    monkeypatch.setattr(learning.sqlite3, 'connect', real_connect)
    assert [m['text'] for m in found] == ['I would like walks on Saturday mornings'] and last == 1
    later, newest = learning.new_messages(last, db_path=path)
    assert [m['text'] for m in later] == ['I also like walks on Sundays now'] and newest == 2


# 3. Two saves at once never share a temporary file.

def test_replace_file_writes_and_leaves_no_temporary_file(tmp_path):
    page = tmp_path / "Shared Memory.md"
    memory._replace_file(page, "first")
    memory._replace_file(page, "second")
    assert page.read_text(encoding='utf-8') == "second"
    assert list(tmp_path.glob('*.tmp')) == []


def test_replace_file_cleans_up_when_the_swap_fails(tmp_path, monkeypatch):
    page = tmp_path / "Shared Memory.md"

    def refuse(*args):
        raise PermissionError("in use")
    monkeypatch.setattr(memory.os, 'replace', refuse)
    with pytest.raises(OSError):
        memory._replace_file(page, "text")
    assert list(tmp_path.iterdir()) == []


def test_temporary_names_differ_between_saves(tmp_path, monkeypatch):
    seen = []
    real_replace = memory.os.replace
    monkeypatch.setattr(memory.os, 'replace', lambda src, dst: (seen.append(src.name), real_replace(src, dst)))
    page = tmp_path / "Shared Memory.md"
    memory._replace_file(page, "a")
    memory._replace_file(page, "b")
    assert len(set(seen)) == 2 and all(name.endswith('.tmp') for name in seen)
