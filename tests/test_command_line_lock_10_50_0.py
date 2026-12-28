"""10.50.0 (owner, 28 Dec 2026): the command line and the local API ask for a PIN, under the same PC check switch."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from config.runtime import RuntimeConfig
from core import cli, identity
from core.identity import gate, store
from tests.test_operator_lock import PIN


@pytest.fixture
def users(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "users.json"
    monkeypatch.setattr(store, "USERS_PATH", path)
    identity.sign_in(None)
    yield path
    identity.sign_in(None)


@pytest.fixture
def keyboard(monkeypatch):
    """Somebody at the keyboard, who types these PINs."""
    def sit(*pins: str) -> None:
        left = list(pins)
        real = gate.unlock_console
        monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
        monkeypatch.setattr(gate, "unlock_console", lambda **console: real(
            **console, ask_pin=lambda prompt: left.pop(0), hello_available=lambda: False))
    return sit


@pytest.fixture
def command(monkeypatch, tmp_path):
    """Run the command line with stand-ins; returns what it reached and who was signed in then."""
    reached: list[tuple[str, str | None]] = []

    def note(what):
        return lambda *args, **kwargs: reached.append((what, identity.current_operator_name()))

    class Tribunal:
        def __init__(self, *args, **kwargs):
            pass

        def deliberate(self, query, **kwargs):
            note("vote")()

    import ui.flet_app
    from core.memory import outcomes, retrieval, session

    monkeypatch.setattr(cli, "load_runtime_config", lambda *a, **k: RuntimeConfig(backend="mock"))
    monkeypatch.setattr(cli, "Tribunal", Tribunal)
    monkeypatch.setattr(cli, "render_node_roster", lambda *a, **k: None)
    monkeypatch.setattr(cli, "render_result", lambda *a, **k: None)
    monkeypatch.setattr(cli, "run_api", note("api"))
    monkeypatch.setattr(ui.flet_app, "run_flet_gui", note("window"))
    monkeypatch.setattr(cli, "write_default_config", note("settings"))
    monkeypatch.setattr(cli, "_write_model_override", note("settings"))
    monkeypatch.setattr(cli, "migrate_legacy_history", note("history"))
    monkeypatch.setattr(cli, "list_themes", note("themes"))
    monkeypatch.setattr(retrieval, "search_decisions", lambda query: note("decisions")() or [])
    monkeypatch.setattr(session, "session_summary", note("decisions"))
    monkeypatch.setattr(outcomes, "pending_outcomes", lambda: note("decisions")() or [])
    monkeypatch.setattr(outcomes, "track_record", note("decisions"))
    monkeypatch.setattr(outcomes, "track_record_line", lambda record: "")
    monkeypatch.setattr(outcomes, "record_outcome", note("outcome"))
    monkeypatch.setattr(outcomes, "describe", lambda outcome: "")

    def run(*args: str):
        reached.clear()
        monkeypatch.setattr(sys, "argv", ["consensus", "--config", str(tmp_path / "config.json"), *args])
        cli.main()
        return list(reached)
    return run


GUARDED = [
    ("--no-boot", "Should we?"), ("--api",), ("--gui",), ("--write-default-config",), ("--set-all-models", "m"),
    ("--set-model", "ARBITER", "m"), ("--search-decisions", "x"), ("--session-summary",), ("--export-session",),
    ("--pending-outcomes",), ("--track-record",), ("--migrate-history",),
    ("--record-outcome", "s", "--followed", "yes", "--result", "good"),
]


@pytest.mark.parametrize("args", GUARDED, ids=lambda args: args[0])
def test_nothing_guarded_runs_without_a_pin(users, command, monkeypatch, capsys, args):
    identity.add_operator("Owner", PIN)
    monkeypatch.setattr(sys, "stdin", None)  # a scheduled run: refused at once, never left waiting
    with pytest.raises(SystemExit) as stopped:
        command(*args)
    assert stopped.value.code == 1 and "ACCESS DENIED" in capsys.readouterr().err


@pytest.mark.parametrize("args, reached", [(("--no-boot", "Should we?"), "vote"), (("--api",), "api"),
                                           (("--gui",), "window")])
def test_the_right_pin_opens_it_and_names_the_operator(users, command, keyboard, capsys, args, reached):
    identity.add_operator("Owner", PIN)
    keyboard("wrong", PIN)
    assert command(*args) == [(reached, "Owner")]
    out, err = capsys.readouterr()
    assert "IDENTITY CONFIRMED: Owner" in err and "IDENTITY" not in out  # piped output stays clean


def test_wrong_pins_do_not_open_it(users, command, keyboard):
    identity.add_operator("Owner", PIN)
    keyboard("wrong-1", "wrong-2", "wrong-3")
    with pytest.raises(SystemExit):
        command("--api")


def test_the_window_is_also_shut_when_the_settings_file_is_damaged(users, command, monkeypatch):
    identity.add_operator("Owner", PIN)

    def damaged(*args, **kwargs):
        raise ValueError("damaged")

    monkeypatch.setattr(cli, "load_runtime_config", damaged)
    monkeypatch.setattr(sys, "stdin", None)
    with pytest.raises(SystemExit):
        command("--gui")


def test_diagnostics_never_ask(users, command, monkeypatch):
    identity.add_operator("Owner", PIN)
    monkeypatch.setattr(sys, "stdin", None)
    assert command("--list-themes") == [("themes", None)]
    command("--show-model-config")
    command("--memory-status")


@pytest.mark.parametrize("profiles", [False, True])
def test_no_profiles_or_the_pc_check_off_opens_without_asking(users, command, monkeypatch, profiles):
    if profiles:
        identity.add_operator("Owner", PIN)
        identity.set_pc_check(False)
    monkeypatch.setattr(sys, "stdin", None)
    assert command("--no-boot", "Should we?") == [("vote", None)]
    assert command("--api") == [("api", None)]
    # The night vote's command keeps working whichever way the switch is set.
    assert command("--no-boot", "--vote-key-file", "missing.txt", "Should we?") == [("vote", None)]


def test_a_damaged_profile_file_keeps_it_shut(users, command, keyboard):
    users.write_text("not json", encoding="utf-8")
    keyboard()
    with pytest.raises(SystemExit):
        command("--no-boot", "Should we?")


def test_the_vote_key_opens_a_vote_and_nothing_else(users, command, monkeypatch):
    identity.add_operator("Owner", PIN)
    key_file = identity.create_vote_key()
    assert key_file.read_text(encoding="utf-8").strip() not in users.read_text(encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", None)
    key = ("--vote-key-file", str(key_file))
    assert command("--no-boot", *key, "Should we?") == [("vote", store.VOTE_KEY_NAME)]
    for args in GUARDED[1:]:
        with pytest.raises(SystemExit):
            command(*args, *key)


def test_an_old_missing_or_wrong_vote_key_is_refused(users, command, tmp_path):
    identity.add_operator("Owner", PIN)
    old = tmp_path / "old.txt"
    old.write_text(identity.create_vote_key().read_text(encoding="utf-8"), encoding="utf-8")
    current = identity.create_vote_key()
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    for path in (old, empty, tmp_path / "missing.txt"):
        with pytest.raises(SystemExit):
            command("--no-boot", "--vote-key-file", str(path), "Should we?")
    identity.remove_operator("Owner")
    identity.add_operator("Next", PIN)  # a key does not outlive the profiles it was made for
    assert not identity.verify_vote_key(current.read_text(encoding="utf-8").strip())


def test_the_owner_makes_the_key_in_the_menu(users):
    from tools.users import run_menu

    identity.add_operator("Owner", PIN)
    answers, said = ["6", "0"], []
    assert run_menu(lambda p: answers.pop(0), lambda p: PIN, said.append, lambda: False) == 0
    key_file = store.vote_key_path()
    assert identity.verify_vote_key(key_file.read_text(encoding="utf-8").strip())
    assert f'  --vote-key-file "{key_file}"' in said


def test_a_web_api_vote_names_who_unlocked_the_api_but_is_not_a_phone_vote(users, tmp_path):
    from integrations.mcp import tribunal_job as job
    from integrations.phone.server import recent_phone_tickets

    started = job.start("Should we?", jobs_dir=tmp_path, launch=lambda ticket: None, check_memory=lambda: None,
                        free_local_ai=lambda: [], options={"source": "the web API", "operator": "Owner"})
    record = json.loads((tmp_path / f"{started['ticket']}.json").read_text(encoding="utf-8"))
    assert record["options"]["operator"] == "Owner" and "submitted_by" not in record
    assert recent_phone_tickets(tmp_path, job.status) == []

    signed: list = []

    def deliberate(query, ask_owner=None):
        signed.append(identity.current_operator_name())
        raise RuntimeError("enough")

    job.run(started["ticket"], jobs_dir=tmp_path, deliberate=deliberate)
    assert signed == ["Owner"]


def test_the_api_passes_on_who_unlocked_it(users, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from config.nodes import DEFAULT_NODES
    from integrations.mcp import tribunal_job
    from integrations.msty.api import create_api_app

    seen: list = []
    monkeypatch.setattr(tribunal_job, "start", lambda query, options=None: seen.append(options) or {"status": "busy"})
    identity.sign_in(identity.Operator(name="Owner"))
    client = TestClient(create_api_app(RuntimeConfig(backend="msty-local"), dict(DEFAULT_NODES)))
    assert client.post("/consensus", json={"query": "Should we?"}).status_code == 409
    assert seen[0]["operator"] == "Owner"
