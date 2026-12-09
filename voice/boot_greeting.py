"""The military theme's spoken welcome at start-up (10.22.0, owner 2026-12-09).

When the military boot screen asks for Enter, the Drake ship computer (AETERNUM's voice) says
"All systems nominal. Welcome back, Commander." It is said only when the boot screen found Msty ready with every
monolith's model: "all systems nominal" is never said over an OFFLINE or MISSING line.

On an anniversary edition's day (ui/boot/editions.py, 10.23.0) the edition's own greeting is said instead, on any
theme and whatever Msty's status, since it claims nothing about the systems: "Happy New Year, Commander.", "Happy
anniversary. CONSENSUS was conceived on this day." or "Happy birthday, Commander.".

Making the voice takes a couple of minutes, because the voice program loads first, so each greeting is made once
and kept as a sound file in ``.local/boot-voice`` inside the checkout, which Git ignores. Start-up only plays those
files and never makes them; without one it stays silent. Make the missing ones with::

    python -m voice.boot_greeting make           # once, or again with --force

Making it waits for no vote: while a vote holds the voters' lock it says so and does nothing.
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Optional

from core.paths import SYSTEM_ROOT, is_frozen_runtime

GREETING_TEXT = "All systems nominal. Welcome back, Commander."
GREETING_THEMES = frozenset({"military"})
GREETING_VOICE = "aeternum"  # the Drake ship computer
# The checkout's .local folder, for the program too: CONSENSUS.exe runs from the checkout's dist folder.
GREETING_DIR = (SYSTEM_ROOT.parent if is_frozen_runtime() else SYSTEM_ROOT) / ".local" / "boot-voice"


def greetings() -> dict[str, str]:
    """Every greeting by name: the military theme's, then each edition's."""
    from ui.boot.editions import EDITIONS

    return {"military": GREETING_TEXT, **{key: edition.greeting for key, edition in EDITIONS.items()}}


def greeting_path(name: str = "military") -> Path:
    return GREETING_DIR / f"{name}-greeting.wav"


def all_systems_nominal(provider_status: Any) -> bool:
    """Msty answered ready and no monolith's model is offline, missing or stood in for."""
    if not isinstance(provider_status, dict):
        return False
    payload = provider_status.get("provider", provider_status)
    if not isinstance(payload, dict) or str(payload.get("status", "")).lower() != "ready":
        return False
    states = payload.get("model_status") or {}
    return isinstance(states, dict) and all(str(state).lower() in {"ready", "mock"} for state in states.values())


def should_greet(theme_key: str, provider_status: Any) -> bool:
    return str(theme_key).lower() in GREETING_THEMES and all_systems_nominal(provider_status)


def _play_async(path: Path) -> None:
    if os.name == "nt":
        import winsound

        # Asynchronous: the sound goes on while the screen waits for Enter and while the War Room opens.
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return
    if sys.platform.startswith("linux"):
        from voice.linux_audio import play_wav

        threading.Thread(target=play_wav, args=(path,), name="boot-greeting", daemon=True).start()


def play_greeting(
    theme_key: str,
    provider_status: Any,
    *,
    edition: Optional[str] = None,
    player: Optional[Callable[[Path], None]] = None,
) -> bool:
    """Start today's edition's greeting, or else the theme's when all systems are nominal, if its file exists; True
    if started."""
    path = greeting_path(edition) if edition else None
    if path is None or not path.is_file():
        if not should_greet(theme_key, provider_status):
            return False
        path = greeting_path(str(theme_key).lower())
    if not path.is_file():
        return False
    try:
        (player or _play_async)(path)
    except Exception as error:  # a sound that cannot play never stops the start-up
        from core.logging import log_event

        log_event("boot_greeting_failed", {"error_type": type(error).__name__}, level="WARNING")
        return False
    return True


def make_greeting(theme_key: str = "military", *, force: bool = False, speaker=None, lock=None) -> Path:
    """Make one greeting's sound file unless it is already there."""
    return make_greetings([theme_key], force=force, speaker=speaker, lock=lock)[0]


def make_greetings(names: Optional[list[str]] = None, *, force: bool = False, speaker=None, lock=None) -> list[Path]:
    """Make the greetings' sound files that are missing (all of them with force), in one run of the voice program,
    which takes a couple of minutes to load."""
    texts = greetings()
    names = list(names or texts)
    targets = [greeting_path(name) for name in names]
    todo = [(name, target) for name, target in zip(names, targets) if force or not target.is_file()]
    if not todo:
        return targets
    from voice.monolith_voice import MonolithSpeaker

    if lock is None:
        from core import vote_lock

        lock = vote_lock.hold
    speaker = speaker or MonolithSpeaker(on_status=lambda *_args: None, lock=lock)
    folder = GREETING_DIR / "work"
    folder.mkdir(parents=True, exist_ok=True)
    cancel = threading.Event()
    made: list[Path] = []
    with lock("the boot greeting"):
        parts = [texts[name] for name, _target in todo]
        for path in speaker._chatterbox_parts(GREETING_VOICE, parts, folder, cancel, lambda message: print(message)):
            made.append(Path(path))
    if len(made) != len(todo) or not all(path.is_file() for path in made):
        raise RuntimeError("The voice program did not make every greeting's sound file.")
    for path, (_name, target) in zip(made, todo):
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(path, target)
    (folder / "jobs.json").unlink(missing_ok=True)
    return targets


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="The military boot greeting in the Drake ship computer's voice.")
    parser.add_argument("action", choices=("make", "play", "status"))
    parser.add_argument("name", nargs="?", default=None, help="military, new_year, anniversary or birthday (default: all; play: military)")
    parser.add_argument("--force", action="store_true", help="make it again even if the file exists")
    args = parser.parse_args(argv)
    names = [args.name] if args.name else list(greetings())
    if args.action == "status":
        missing = [name for name in names if not greeting_path(name).is_file()]
        for name in names:
            print(f"{greeting_path(name)}: {'missing' if name in missing else 'present'}")
        return 1 if missing else 0
    if args.action == "make":
        for path in make_greetings(names, force=args.force):
            print(f"Ready: {path}")
        return 0
    path = greeting_path(args.name or "military")
    if not path.is_file():
        print(f"Missing: {path}. Run: python -m voice.boot_greeting make")
        return 1
    from voice.monolith_voice import play_wav

    play_wav(path, threading.Event())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
