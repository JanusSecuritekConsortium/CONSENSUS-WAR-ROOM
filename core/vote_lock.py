"""One real vote at a time on this PC, whoever starts it.

The voters share one graphics card. Before 9.22.0 the desktop window, the background-vote queue
(phone, MCP, web API) and the command line each checked only their own work, so two votes could
overlap and keep unloading each other's model (Codex review 2026-11-24).

`hold(source)` takes an operating-system file lock for the whole vote, including any wait for the
owner's answers. The system releases it when the process ends, even after a crash, so a dead vote
never blocks the next one. Simulated (mock) votes need no graphics card and take no lock.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any, Dict, Iterator, Optional


class VoteBusy(RuntimeError):
    """Another real vote holds the voters' graphics card."""


def shared_root(system_root: Optional[Path] = None) -> Path:
    """The folder whose `_ARBITER` holds the lock, the same for every way of starting a vote.

    The desktop program runs from `<repository>\\dist`, while phone, MCP, web API and command-line votes run from
    the repository itself. Before 10.1.0 each locked the file beside itself, so a desktop vote and a phone vote
    could still run together (Codex review 2026-11-28, proposal 3). A program inside a `dist` folder whose parent
    has `_ARBITER` now locks the parent's file.
    """
    if system_root is None:
        from core.paths import SYSTEM_ROOT
        system_root = SYSTEM_ROOT
    root = Path(system_root)
    if root.name.lower() == "dist" and (root.parent / "_ARBITER").is_dir():
        return root.parent
    return root


def lock_path() -> Path:
    override = os.environ.get("CONSENSUS_VOTE_LOCK")
    if override:
        return Path(override)
    return shared_root() / "_ARBITER" / "memory" / "vote_in_progress.lock"


def _info_path(path: Path) -> Path:
    return path.with_suffix(".json")


def _try_lock(handle) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock(handle) -> None:
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


def _describe(info: Optional[Dict[str, Any]]) -> str:
    source = (info or {}).get("source") or "another part of CONSENSUS"
    since = (info or {}).get("since")
    when = f" (since {since} UTC)" if since else ""
    # A monolith's voice, a talk and the voter check hold the voters too (10.0.0); name them as what they are
    # (10.2.0), not as "a vote started from BELLATOR's voice".
    if source.endswith("'s voice"):
        what = f"{source} is being made{when}"
    elif source.startswith("a talk with "):
        what = f"A talk with {source[len('a talk with '):]} is going on{when}"
    elif source == "the voter check":
        what = f"The voter check is running{when}"
    else:
        what = f"A vote started from {source} is already running{when}"
    return what + "; the voters share one graphics card, so wait until it ends."


def holder() -> Optional[Dict[str, Any]]:
    """Who holds the lock now ({"source", "since", "pid", "detail"}), or None when no real vote runs."""
    path = lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as handle:
        if _try_lock(handle):
            _unlock(handle)
            return None
    try:
        info = json.loads(_info_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {}
    info = info if isinstance(info, dict) else {}
    return {**info, "detail": _describe(info)}


@contextmanager
def hold(source: str) -> Iterator[None]:
    """Hold the lock for one real vote; raise VoteBusy at once if another vote holds it."""
    path = lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+b")
    if not _try_lock(handle):
        handle.close()
        busy = holder() or {"detail": _describe(None)}
        raise VoteBusy(busy["detail"])
    try:
        info = {"source": source, "pid": os.getpid(),
                "since": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")}
        try:
            _info_path(path).write_text(json.dumps(info), encoding="utf-8")
        except OSError:
            pass  # the lock alone still keeps a second vote out
        yield
    finally:
        _unlock(handle)
        handle.close()
