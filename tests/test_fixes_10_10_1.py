"""10.10.1: the three minor fixes of the 2026-12-02 review. Example data only; no window opens."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from core.history import migrate_legacy_history
from integrations.attention import scan, sources
from tests.test_attention import NOW, message, result
from tests.test_game_mode_10_9_0 import attention_home  # noqa: F401  (pytest fixture)
from ui.components.deliberation_board import build_deliberation_board, panel_state
from ui.themes.catalog import THEMES


# ---- 1. the scheduled scan does not draft during a game or a vote --------------------------------------------

def one_question(now):
    mail = [message("m0", "inbox", NOW - timedelta(hours=1), "Are you free Saturday?",
                    sender="P0 <p0@example.com>", subject="Plan")]
    threads = sources.mail_threads("gmail", mail, now, 7)
    return threads, {"email:gmail": {"status": "ok", "threads": len(threads)}}


def needs_reply(thread):
    return result(waiting_on="owner", needs_reply=True, reply_kind="question",
                  summary="P0 asked whether you are free Saturday.", action="Reply about Saturday")


def scan_with_open_reply(settings, monkeypatch):
    """A first scan (no game) leaves one reply item without a draft; the second scan finds nothing changed."""
    monkeypatch.setattr(scan, "game_running", lambda: "")
    first = scan.run(NOW, settings=dict(settings, auto_drafts=False), readers={"email": one_question},
                     classifier=needs_reply, availability=lambda e, n: {"status": "unknown"}, notify=lambda *a: None)
    assert first["processed"] == 1


def second_scan(settings, drafter, **kw):
    return scan.run(NOW, settings=settings, readers={"email": one_question},
                    classifier=lambda thread: pytest.fail("nothing changed, nothing to classify"),
                    availability=lambda e, n: {"status": "unknown"}, drafter=drafter, notify=lambda *a: None, **kw)


def test_no_draft_during_a_game_when_nothing_changed(attention_home, monkeypatch):  # noqa: F811
    scan_with_open_reply(attention_home, monkeypatch)
    monkeypatch.setattr(scan, "game_running", lambda: "Steam app 12345")
    summary = second_scan(attention_home, lambda *a, **kw: pytest.fail("drafted during a game"))
    assert summary["deferred"] == "game" and summary.get("drafts", 0) == 0


def test_no_draft_during_a_vote_when_nothing_changed(attention_home, monkeypatch):  # noqa: F811
    scan_with_open_reply(attention_home, monkeypatch)
    monkeypatch.setattr(scan, "voters_busy", lambda: True)
    summary = second_scan(attention_home, lambda *a, **kw: pytest.fail("drafted during a vote"))
    assert summary["deferred"] == "vote"


def test_the_owners_own_scan_still_drafts_during_a_game(attention_home, monkeypatch):  # noqa: F811
    scan_with_open_reply(attention_home, monkeypatch)
    monkeypatch.setattr(scan, "game_running", lambda: "Steam app 12345")
    calls = []

    def drafter(*args, **kwargs):
        calls.append(args)
        return "Yes, Saturday works."
    summary = second_scan(attention_home, drafter, wait_for_game=False)
    assert len(calls) == 1 and summary["drafts"] == 1 and "deferred" not in summary


# ---- 2. a voter not asked, or a cancelled vote, no longer shows an old vote ----------------------------------

def test_not_asked_and_cancelled_are_idle_panels():
    assert panel_state("NOT_ASKED") == ("idle", "NOT ASKED")
    assert panel_state("CANCELLED") == ("idle", "CANCELLED")


def test_voters_not_asked_are_left_out_of_the_tally():
    statuses = {AETERNUM: "APPROVE", RATIONALIS: "NOT_ASKED", BELLATOR: "NOT_ASKED", ARBITER: "ONLINE"}
    board = build_deliberation_board(THEMES["military"], statuses)
    lines = [shape.text for shape in board.content.content.shapes
             if isinstance(shape.data, dict) and shape.data.get("role") == "board_line"
             and shape.data.get("box") == "resolution"]
    assert "APPROVE 1 · DENY 0 · HOLD 0" in lines


def test_a_skipped_voter_gets_the_not_asked_status():
    from pathlib import Path
    source = Path(__file__).resolve().parents[1].joinpath("ui", "flet_app.py").read_text(encoding="utf-8")
    branch = source.split('elif event_type == "agent_skipped":', 1)[1].split("elif event_type", 1)[0]
    assert 'state.monolith_statuses[agent_id] = "NOT_ASKED"' in branch


# ---- 3. the history migration skips an unknown voter name -----------------------------------------------------

def test_migration_skips_an_unknown_voter(tmp_path):
    legacy = tmp_path / "legacy.json"
    target = tmp_path / "history.json"
    legacy.write_text(json.dumps([{"session_id": "s1", "timestamp": "2026-01-01T00:00:00", "query": "Paint the door?",
                                   "verdict": "APPROVE", "votes": {"OLDNAME": {"vote": "APPROVE"},
                                                                    RATIONALIS: {"vote": "DENY"}}}]),
                      encoding="utf-8")
    assert migrate_legacy_history(legacy, target) == 1
    [record] = json.loads(target.read_text(encoding="utf-8"))
    assert list(record["votes"]) == [RATIONALIS]
