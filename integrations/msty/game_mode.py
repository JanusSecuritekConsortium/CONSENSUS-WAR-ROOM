"""AURELIUS's game mode (10.9.0, owner: "Yes, draft it", 2 Dec 2026).

While a game runs, AURELIUS keeps its model out of the graphics card. The mail scan and the mail organiser wait
until the game ends (as they wait for a CONSENSUS vote), and a small watcher unloads any model Msty Local AI holds
once it has sat idle for about a minute; a chat with AURELIUS during a game still works and reloads the model.
On 2 Dec 2026 AURELIUS's 6.5 GB model stayed loaded beside a game for over an hour (each mail scan keeps it for
30 minutes); the graphics card overflowed into ordinary memory, and the PC ran short of it.

A game counts as running when:
- Steam reports one (`RunningAppID`), but only while Steam itself runs, so a value left after a crash is ignored;
- Windows reports a full-screen game (its "running D3D full-screen" state); or
- a process named in `CONSENSUS_GAME_PROCESSES` runs (comma-separated .exe names, for games outside Steam that run
  in a window).
Windows' looser "full-screen app" state is not used: a video, or a window left full-screen on another screen,
would keep the mail waiting. A launcher on its own (Steam, Epic) is not a game. `CONSENSUS_GAME_MODE=0` switches
game mode off (the tests do this, so a game the owner is playing cannot change their results).

    .venv\\Scripts\\pythonw.exe -m integrations.msty.game_mode watch    # the Windows task "AURELIUS game mode"
    .venv\\Scripts\\python.exe -m integrations.msty.game_mode status    # is a game running, what is loaded
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Callable, Dict, List, Optional

BASE_URL = os.getenv("MSTY_BASE_URL", "http://127.0.0.1:11964").rstrip("/")
GAME_PROCESSES_ENV = "CONSENSUS_GAME_PROCESSES"
SWITCH_ENV = "CONSENSUS_GAME_MODE"
D3D_FULL_SCREEN = 3  # QUNS_RUNNING_D3D_FULL_SCREEN from SHQueryUserNotificationState
CHECK_SECONDS = 60
ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "_ARBITER" / "logs" / "game_mode.log"
LOCK = ROOT / "_ARBITER" / "logs" / "game_mode.lock"
LOG_LIMIT = 200_000


# ---- is a game running? ------------------------------------------------------------------------------------------

def steam_app_id() -> int:
    """The Steam game running now, from Steam's own registry value; 0 when none (or not on Windows)."""
    if sys.platform != "win32":
        return 0
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            return int(winreg.QueryValueEx(key, "RunningAppID")[0] or 0)
    except (OSError, ValueError, TypeError):
        return 0


def notification_state() -> int:
    """Windows' user notification state (3 means a full-screen game); 0 when it cannot tell."""
    if sys.platform != "win32":
        return 0
    import ctypes
    state = ctypes.c_int(0)
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return 0
    except (OSError, AttributeError):
        return 0
    return state.value


def running_processes() -> set[str]:
    """Lower-case names of the processes running now."""
    import psutil
    names = set()
    for process in psutil.process_iter(["name"]):
        name = process.info.get("name")
        if name:
            names.add(name.lower())
    return names


def listed_games() -> set[str]:
    raw = os.getenv(GAME_PROCESSES_ENV, "")
    return {name.strip().lower() for name in raw.split(",") if name.strip()}


def game_running(*, steam: Callable[[], int] = steam_app_id, state: Callable[[], int] = notification_state,
                 processes: Callable[[], set] = running_processes) -> str:
    """A short reason when a game is running ("Steam app 12345", "full-screen game", "game.exe"), else "".
    Never raises: a failed check counts as no game, so it can never stop AURELIUS for good."""
    if os.getenv(SWITCH_ENV, "1").strip().lower() in ("0", "off", "false", "no"):
        return ""
    try:
        listed = listed_games()
        app = steam()
        if app or listed:
            running = processes()
            if app and "steam.exe" in running:
                return f"Steam app {app}"
            found = sorted(listed & running)
            if found:
                return found[0]
        if state() == D3D_FULL_SCREEN:
            return "full-screen game"
    except Exception:
        return ""
    return ""


# ---- unloading an idle model -------------------------------------------------------------------------------------

def loaded_models(base_url: str = BASE_URL) -> Dict[str, str]:
    """{model name: when Msty Local AI will unload it by itself}; empty when it cannot tell."""
    from core.llm import backends
    try:
        response = backends.requests.get(f"{base_url}/api/ps", timeout=15)
        response.raise_for_status()
        return {str(item["name"]): str(item.get("expires_at", "")) for item in response.json().get("models", [])
                if item.get("name")}
    except Exception:
        return {}


def unload(name: str, base_url: str = BASE_URL) -> bool:
    """Ask Msty Local AI to unload one model; it reloads on its next use."""
    from core.llm import backends
    try:
        return backends.requests.post(f"{base_url}/api/generate", json={"model": name, "keep_alive": 0},
                                      timeout=60).ok
    except Exception:
        return False


def tick(seen: Dict[str, str], *, game: Callable[[], str] = game_running,
         loaded: Callable[[], Dict[str, str]] = loaded_models, unload_model: Callable[[str], bool] = unload,
         log: Optional[Callable[[str], None]] = None) -> List[str]:
    """One watcher step; returns the models unloaded. While a game runs, a model whose unload time has not moved
    since the last step sat idle for at least one step and is unloaded; a model in use keeps moving its unload
    time (each request renews it), so a chat with AURELIUS is not cut off. `seen` carries the times between steps."""
    reason = game()
    if not reason:
        seen.clear()
        return []
    now_loaded = loaded()
    idle = [name for name, expires in now_loaded.items() if seen.get(name) == expires]
    freed = [name for name in idle if unload_model(name)]
    seen.clear()
    seen.update({name: expires for name, expires in now_loaded.items() if name not in freed})
    if freed and log:
        log(f"unloaded {', '.join(freed)} (idle while {reason} runs)")
    return freed


# ---- the watcher -------------------------------------------------------------------------------------------------

def write_log(line: str) -> None:
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > LOG_LIMIT:
            LOG.write_text(LOG.read_text(encoding="utf-8")[-LOG_LIMIT // 2:], encoding="utf-8")
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {line}\n")
    except OSError:
        pass


def single_instance():
    """An open, locked file while this is the only watcher; None when another one already runs."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    handle = open(LOCK, "a+")
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def watch(interval: int = CHECK_SECONDS) -> int:
    lock = single_instance()
    if lock is None:
        return 0  # another watcher already runs
    write_log("watcher started")
    seen: Dict[str, str] = {}
    while True:
        try:
            tick(seen, log=write_log)
        except Exception as error:  # keep watching; the log is the only place a windowless run can report
            write_log(f"step failed: {type(error).__name__}: {error}"[:300])
        time.sleep(interval)


def main(argv: Optional[List[str]] = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if args == ["watch"]:
        return watch()
    if args == ["status"]:
        print(f"Game running: {game_running() or 'no'}")
        print(f"Loaded in Msty Local AI: {', '.join(loaded_models()) or 'nothing'}")
        return 0
    print("usage: python -m integrations.msty.game_mode watch | status")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
