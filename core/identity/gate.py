"""The identity check shown in the boot window before CONSENSUS starts."""
from __future__ import annotations

import getpass
import sys
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from core import identity
from core.identity import windows_hello
from core.identity.store import IdentityError, Operator, VOTE_KEY_NAME

MAX_PIN_ATTEMPTS = 5


def _choose(operators: List[Operator], ask: Callable[[str], str], say: Callable[[str], None]) -> Optional[Operator]:
    if len(operators) == 1:
        say(f"OPERATOR: {operators[0].name}")
        return operators[0]
    for number, operator in enumerate(operators, 1):
        say(f"  {number}. {operator.name}")
    for _ in range(3):
        answer = ask("OPERATOR (number or name): ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(operators):
            return operators[int(answer) - 1]
        for operator in operators:
            if operator.name.casefold() == answer.casefold():
                return operator
        say("Not on the list.")
    return None


def unlock_console(
    *,
    ask: Callable[[str], str] = input,
    ask_pin: Callable[[str], str] = getpass.getpass,
    say: Callable[[str], None] = print,
    hello_available: Callable[[], bool] = windows_hello.hello_available,
    request_hello: Callable[[str], bool] = windows_hello.request_hello,
) -> Tuple[bool, Optional[Operator]]:
    """Ask who is starting CONSENSUS. Returns (allowed, operator).

    With no profiles the lock is off: (True, None). A profile file that cannot be
    read keeps the door shut instead of opening it."""
    try:
        operators = identity.list_operators()
    except IdentityError as exc:
        say(f"IDENTITY CHECK: {exc}")
        say("ACCESS DENIED")
        return False, None
    if not operators:
        identity.sign_in(None)
        return True, None
    try:
        pc_check = identity.pc_check_on()
    except IdentityError as exc:
        say(f"IDENTITY CHECK: {exc}")
        say("ACCESS DENIED")
        return False, None
    if not pc_check:
        # The profiles serve the phone page only (10.11.0): the PC opens straight away, signed in as nobody, as
        # before any profile existed, so a proposal made here is not credited to a person nobody confirmed.
        identity.sign_in(None)
        return True, None

    say("")
    say("IDENTITY CHECK")
    try:
        operator = _choose(operators, ask, say)
        if operator is None:
            say("ACCESS DENIED")
            return False, None
        if operator.windows_hello and hello_available():
            say("Windows Hello: confirm in the Windows prompt (or cancel it to type the PIN).")
            if request_hello(f"Unlock CONSENSUS as {operator.name}"):
                identity.sign_in(operator)
                say(f"IDENTITY CONFIRMED: {operator.name}")
                return True, operator
            say("Windows Hello did not confirm. PIN required.")
        for _ in range(MAX_PIN_ATTEMPTS):
            check = identity.verify_pin(operator.name, ask_pin("PIN: "))
            if check.ok and check.operator is not None:
                identity.sign_in(check.operator)
                say(f"IDENTITY CONFIRMED: {check.operator.name}")
                return True, check.operator
            say(check.message or "Name or PIN not recognised.")
            if check.wait_seconds:
                break
    except (EOFError, KeyboardInterrupt):
        say("")
    except IdentityError as exc:
        say(f"IDENTITY CHECK: {exc}")
    say("ACCESS DENIED")
    return False, None


def _say_aside(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def _ask_aside(prompt: str) -> str:
    print(prompt, end="", file=sys.stderr, flush=True)
    return input()


def unlock_command_line(vote_key_file: Optional[Path] = None, *, for_vote: bool = False) -> bool:
    """The same check for the command line and the local API, under the same PC check switch.

    A vote nobody is there to unlock (the night vote) brings the vote key in a file instead of a PIN; the key opens
    nothing but a vote. Without a key or a keyboard the answer is no at once, so a scheduled run never hangs on a
    question. The questions go to the error stream, so a command's own output stays clean when it is piped."""
    try:
        check_on = identity.lock_enabled() and identity.pc_check_on()
    except IdentityError:
        check_on = True  # unlock_console names the fault and keeps the door shut
    if not check_on:
        identity.sign_in(None)
        return True
    if vote_key_file is not None:
        try:
            key = Path(vote_key_file).read_text(encoding="utf-8").strip()
            valid = for_vote and identity.verify_vote_key(key)
        except (OSError, ValueError) as exc:  # IdentityError is a ValueError
            _say_aside(f"IDENTITY CHECK: the vote key could not be checked ({type(exc).__name__}).")
            valid = False
        if valid:
            identity.sign_in(Operator(name=VOTE_KEY_NAME))
            return True
        _say_aside("IDENTITY CHECK: this vote key is not valid here. It only opens a command-line vote.")
        _say_aside("ACCESS DENIED")
        return False
    if sys.stdin is None or not sys.stdin.isatty():
        _say_aside("IDENTITY CHECK: a PIN is needed and nobody can type it here. An unattended vote needs "
                   "--vote-key-file (docs/OPERATOR_LOCK.md).")
        _say_aside("ACCESS DENIED")
        return False
    allowed, _operator = unlock_console(ask=_ask_aside, say=_say_aside)
    return allowed
