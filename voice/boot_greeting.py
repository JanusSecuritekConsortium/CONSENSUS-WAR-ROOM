"""The military theme's spoken welcome at start-up (10.22.0, owner 2026-12-09).

When the military boot screen asks for Enter, the Drake ship computer (AETERNUM's voice) says
"All systems nominal. Welcome back, Commander." It is said only when the boot screen found Msty ready with every
monolith's model: "all systems nominal" is never said over an OFFLINE or MISSING line.

Making the voice takes a couple of minutes, because the voice program loads first, so it is made once and kept as
a sound file in ``.local/boot-voice`` inside the checkout, which Git ignores. Start-up only plays that file and
never makes it; with no file it stays silent. Make it with::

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


def greeting_path(theme_key: str = "military") -> Path:
    return GREETING_DIR / f"{theme_key}-greeting.wav"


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


def play_greeting(theme_key: str, provider_status: Any, *, player: Optional[Callable[[Path], None]] = None) -> bool:
    """Start the greeting when the theme has one, all systems are nominal and its file exists; True if started."""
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
    """Make the greeting's sound file with the voice program (a couple of minutes) unless it is already there."""
    target = greeting_path(theme_key)
    if target.is_file() and not force:
        return target
    from voice.monolith_voice import MonolithSpeaker

    if lock is None:
        from core import vote_lock

        lock = vote_lock.hold
    speaker = speaker or MonolithSpeaker(on_status=lambda *_args: None, lock=lock)
    folder = GREETING_DIR / "work"
    folder.mkdir(parents=True, exist_ok=True)
    cancel = threading.Event()
    made: Optional[Path] = None
    with lock("the boot greeting"):
        for path in speaker._chatterbox_parts(GREETING_VOICE, [GREETING_TEXT], folder, cancel, lambda message: print(message)):
            made = Path(path)
    if made is None or not made.is_file():
        raise RuntimeError("The voice program made no sound file for the greeting.")
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(made, target)
    (folder / "jobs.json").unlink(missing_ok=True)
    return target


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="The military boot greeting in the Drake ship computer's voice.")
    parser.add_argument("action", choices=("make", "play", "status"))
    parser.add_argument("--force", action="store_true", help="make it again even if the file exists")
    args = parser.parse_args(argv)
    path = greeting_path()
    if args.action == "status":
        print(f"{path}: {'present' if path.is_file() else 'missing'}")
        return 0 if path.is_file() else 1
    if args.action == "make":
        print(f"Made: {make_greeting(force=args.force)}")
        return 0
    if not path.is_file():
        print(f"Missing: {path}. Run: python -m voice.boot_greeting make")
        return 1
    from voice.monolith_voice import play_wav

    play_wav(path, threading.Event())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
