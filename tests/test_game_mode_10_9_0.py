"""10.9.0: AURELIUS's game mode. While a game runs, the scheduled mail scan and the organiser wait, and a watcher
unloads a model that sat idle in Msty Local AI. Example data only; no Steam, model, Msty server or vote is used."""
from __future__ import annotations

from datetime import timedelta

import pytest

from integrations.attention import backup, organise, scan, sources, store, tools
from integrations.msty import game_mode
from tests.test_attention import NOW, message, result


@pytest.fixture
def on(monkeypatch):
    """Game mode as on the owner's PC (the shared test setup switches it off)."""
    monkeypatch.setenv(game_mode.SWITCH_ENV, "1")
    monkeypatch.delenv(game_mode.GAME_PROCESSES_ENV, raising=False)


def playing(steam=0, state=5, processes=()):
    return game_mode.game_running(steam=lambda: steam, state=lambda: state, processes=lambda: set(processes))


# ---- 1. what counts as a game ----------------------------------------------------------------------------------

def test_a_steam_game_counts_only_while_steam_runs(on):
    assert playing(steam=12345, processes={"steam.exe"}) == "Steam app 12345"
    assert playing(steam=12345, processes=set()) == ""  # a value left behind after Steam closed


def test_a_full_screen_game_counts_but_a_full_screen_app_does_not(on):
    assert playing(state=3) == "full-screen game"
    assert playing(state=2) == ""  # a video, or a window left full-screen on another screen


def test_a_listed_game_counts(on, monkeypatch):
    monkeypatch.setenv(game_mode.GAME_PROCESSES_ENV, "SomeGame.exe, other.exe")
    assert playing(processes={"somegame.exe", "explorer.exe"}) == "somegame.exe"


def test_a_launcher_alone_is_not_a_game(on):
    assert playing(processes={"steam.exe", "epicgameslauncher.exe"}) == ""


def test_the_switch_turns_game_mode_off(monkeypatch):
    monkeypatch.setenv(game_mode.SWITCH_ENV, "0")
    assert playing(steam=12345, state=3, processes={"steam.exe"}) == ""


def test_a_failed_check_counts_as_no_game(on):
    def broken():
        raise OSError("registry unavailable")
    assert game_mode.game_running(steam=broken, state=lambda: 3, processes=set) == ""


# ---- 2. the watcher unloads only an idle model during a game ---------------------------------------------------

def watcher(loaded, unloaded, game="Steam app 12345", works=True):
    def unload(name):
        unloaded.append(name)
        return works
    return dict(game=lambda: game, loaded=lambda: dict(loaded), unload_model=unload)


def test_a_model_is_unloaded_after_it_sat_idle_for_a_step():
    seen, unloaded, loaded = {}, [], {"assistant-model": "08:42"}
    assert game_mode.tick(seen, **watcher(loaded, unloaded)) == []  # first seen: it may just have answered
    assert game_mode.tick(seen, **watcher(loaded, unloaded)) == ["assistant-model"]
    assert seen == {}


def test_a_model_in_use_stays_loaded():
    seen, unloaded = {}, []
    game_mode.tick(seen, **watcher({"assistant-model": "08:42"}, unloaded))
    assert game_mode.tick(seen, **watcher({"assistant-model": "08:44"}, unloaded)) == []  # a request renewed it
    assert unloaded == [] and seen == {"assistant-model": "08:44"}


def test_without_a_game_nothing_is_unloaded_and_the_watch_starts_over():
    seen, unloaded = {"assistant-model": "08:42"}, []
    steps = watcher({"assistant-model": "08:42"}, unloaded, game="")
    steps["loaded"] = lambda: pytest.fail("asked Msty without a game")
    assert game_mode.tick(seen, **steps) == []
    assert seen == {} and unloaded == []


def test_a_failed_unload_is_tried_again_at_the_next_step():
    seen, unloaded, loaded = {"assistant-model": "08:42"}, [], {"assistant-model": "08:42"}
    assert game_mode.tick(seen, **watcher(loaded, unloaded, works=False)) == []
    assert game_mode.tick(seen, **watcher(loaded, unloaded)) == ["assistant-model"]
    assert unloaded == ["assistant-model", "assistant-model"]


# ---- 3. the mail scan and the organiser wait during a game -----------------------------------------------------

@pytest.fixture
def attention_home(tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONAL_ATTENTION_HOME", str(tmp_path))
    monkeypatch.setattr(store, "utcnow", lambda: NOW)
    monkeypatch.setattr(scan, "voters_busy", lambda: False)
    from integrations.attention import config
    return config.load()


def three_conversations(now):
    mail = [message(f"m{i}", "inbox", NOW - timedelta(hours=i + 1), "Are you free Saturday?",
                    sender=f"P{i} <p{i}@example.com>", subject=f"Plan {i}") for i in range(3)]
    threads = sources.mail_threads("gmail", mail, now, 7)
    return threads, {"email:gmail": {"status": "ok", "threads": len(threads)}}


def test_a_game_started_during_the_scan_leaves_the_rest_for_later(attention_home, monkeypatch):
    classified = []

    def classifier(thread):
        classified.append(thread["key"])
        return result()
    monkeypatch.setattr(scan, "game_running", lambda: "Steam app 12345" if classified else "")
    summary = scan.run(NOW, settings=attention_home, readers={"email": three_conversations}, classifier=classifier,
                       availability=lambda e, n: {"status": "unknown"},
                       drafter=lambda *a, **kw: pytest.fail("drafted during a game"), notify=lambda *a: None)
    assert (summary["pending"], summary["deferred"], summary["processed"]) == (2, "game", 1)


def test_a_scan_the_owner_asks_for_runs_during_a_game(attention_home, monkeypatch):
    monkeypatch.setattr(scan, "game_running", lambda: "Steam app 12345")
    summary = scan.run(NOW, settings=dict(attention_home, auto_drafts=False), readers={"email": three_conversations},
                       classifier=lambda thread: result(), availability=lambda e, n: {"status": "unknown"},
                       notify=lambda *a: None, wait_for_game=False)
    assert summary["processed"] == 3 and "deferred" not in summary


def test_the_organiser_waits_during_a_game(monkeypatch):
    monkeypatch.setattr("integrations.mcp.tribunal_job.voters_busy", lambda: False)
    monkeypatch.setattr(backup.scan, "game_running", lambda: "Steam app 12345")
    monkeypatch.setattr(backup.scan, "run", lambda: {"status": "ok"})
    monkeypatch.setattr(backup.config, "load", lambda: {"organise_mail": True, "memory_review": False})
    monkeypatch.setattr(organise, "run", lambda: pytest.fail("organised during a game"))
    logged = []
    monkeypatch.setattr(backup, "log", logged.append)
    assert backup.main(["scan"]) == 0
    assert logged[-1] == "organise deferred: a game is running"


def test_a_scan_asked_for_through_aurelius_does_not_wait_for_a_game(monkeypatch):
    calls = []
    monkeypatch.setattr("integrations.mcp.tribunal_job.voters_busy", lambda: False)
    monkeypatch.setattr(tools, "_scan_worker", None)
    monkeypatch.setattr(tools.scan, "run", lambda **kwargs: calls.append(kwargs) or {"status": "ok"})
    assert tools._scan({}) == {"status": "ok"}
    assert calls == [{"wait_for_game": False}]
