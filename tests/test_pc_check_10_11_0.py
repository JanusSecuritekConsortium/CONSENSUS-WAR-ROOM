"""10.11.0, owner (3 Dec 2026): "make the check apply only to the phone page, so the PC opens straight away".
The profiles stay for the phone page; the PC's identity check can be switched off in the profile menu."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import identity
from core.identity import gate, store
from tests.test_operator_lock import PIN, _console


@pytest.fixture
def users(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "users.json"
    monkeypatch.setattr(store, "USERS_PATH", path)
    identity.sign_in(None)
    yield path
    identity.sign_in(None)


def test_the_pc_check_is_on_unless_switched_off(users: Path) -> None:
    assert identity.pc_check_on()  # no file yet
    identity.add_operator("Owner", PIN)
    assert identity.pc_check_on()  # an existing profile file without the setting keeps the check
    identity.set_pc_check(False)
    assert not identity.pc_check_on()
    assert json.loads(users.read_text(encoding="utf-8"))["pc_check"] is False
    assert [operator.name for operator in identity.list_operators()] == ["Owner"]  # the profiles stay
    identity.set_pc_check(True)
    assert identity.pc_check_on()


def test_with_the_pc_check_off_consensus_opens_without_asking(users: Path) -> None:
    identity.add_operator("Owner", PIN)
    identity.set_pc_check(False)
    said, console = _console([], [])  # nothing to answer: any question would fail the test
    assert gate.unlock_console(**console) == (True, None)
    assert said == [] and identity.current_operator_name() is None  # nobody is credited without a check


def test_with_the_pc_check_on_the_pin_is_still_asked(users: Path) -> None:
    identity.add_operator("Owner", PIN)
    said, console = _console([], [PIN])
    allowed, operator = gate.unlock_console(**console)
    assert allowed and operator.name == "Owner" and "IDENTITY CHECK" in said


def test_a_damaged_file_still_keeps_the_door_shut(users: Path) -> None:
    users.write_text("not json", encoding="utf-8")
    said, console = _console([], [])
    assert gate.unlock_console(**console) == (False, None)


def test_the_phone_page_still_needs_its_profiles(users: Path) -> None:
    identity.add_operator("Owner", PIN)
    identity.set_pc_check(False)
    assert identity.lock_enabled()  # the phone page refuses to start without profiles; they are still there
    assert identity.verify_pin("Owner", PIN).ok


def test_the_owner_switches_the_pc_check_in_the_menu(users: Path) -> None:
    from tools.users import run_menu

    identity.add_operator("Owner", PIN)
    said: list[str] = []
    answers = ["5", "0"]
    assert run_menu(lambda p: answers.pop(0), lambda p: PIN, said.append, lambda: False) == 0
    assert not identity.pc_check_on()
    assert any("straight away" in line for line in said)
    said.clear()
    answers = ["5", "0"]
    assert run_menu(lambda p: answers.pop(0), lambda p: PIN, said.append, lambda: False) == 0
    assert identity.pc_check_on()
    assert any("Check when CONSENSUS starts on this PC: OFF" in line for line in said)  # shown before the switch


def test_a_wrong_owner_pin_cannot_switch_it(users: Path) -> None:
    from tools.users import run_menu

    identity.add_operator("Owner", PIN)
    assert run_menu(lambda p: "5", lambda p: "wrong-pin", lambda line: None, lambda: False) == 1
    assert identity.pc_check_on()
