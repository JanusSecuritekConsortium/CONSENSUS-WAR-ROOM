from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen_runtime() -> bool:
    return bool(getattr(sys, "frozen", False))


def resolve_resource_root() -> Path:
    if is_frozen_runtime() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return Path(__file__).resolve().parents[1]


def resolve_system_root() -> Path:
    if is_frozen_runtime():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


RESOURCE_ROOT = resolve_resource_root()
SYSTEM_ROOT = resolve_system_root()


def resolve_portable_drive() -> Path:
    """The drive CONSENSUS runs from. The owner keeps everything for it (the vault, Msty, models, the private
    Aurelius store) on one portable SSD, and Windows may give that SSD a different letter on another PC, so paths
    to those things follow this drive instead of naming G:. CONSENSUS_PORTABLE_DRIVE overrides it."""
    configured = os.environ.get("CONSENSUS_PORTABLE_DRIVE", "").strip()
    return Path(configured) if configured else Path(SYSTEM_ROOT.anchor or "G:\\")


PORTABLE_DRIVE = resolve_portable_drive()


def on_portable_drive(*parts: str) -> Path:
    return PORTABLE_DRIVE.joinpath(*parts)


def resolve_shared_root(system_root: Path) -> Path:
    """The folder whose `_ARBITER` every way of starting a vote shares. The desktop program runs from
    `<repository>\\dist`, while phone, MCP, web API and command-line votes run from the repository itself; a program
    inside a `dist` folder whose parent has `_ARBITER` uses the parent's. The vote lock has used this rule since
    10.1.0 (core.vote_lock.shared_root); the vote records follow it since 10.24.0."""
    root = Path(system_root)
    if root.name.lower() == "dist" and (root.parent / "_ARBITER").is_dir():
        return root.parent
    return root


ARBITER_DIR = SYSTEM_ROOT / "_ARBITER"
# One memory of earlier votes for the desktop program and the phone, MCP and command-line votes (proposal 58, owner:
# "The first six", 11 Dec 2026). Before, the desktop kept its own history, session memory and outcomes in
# dist\_ARBITER, so each side's earlier votes, outcomes and counts were partial. Settings stay beside each program.
SHARED_ARBITER_DIR = resolve_shared_root(SYSTEM_ROOT) / "_ARBITER"
# Test runs set this (tests/conftest.py) so the deliberations they run never land in the owner's decision records.
DECISION_STORE_DIR = Path(os.environ["CONSENSUS_TEST_DECISION_DIR"]) if os.environ.get("CONSENSUS_TEST_DECISION_DIR") else SHARED_ARBITER_DIR
HISTORY_PATH = DECISION_STORE_DIR / "decision_history.json"
# The proposal history, verdict files and dossiers a vote writes (report of 16 Dec 2026): test runs keep them beside
# their decision records too. Before, tests that ran a vote added example proposals to the owner's proposal history.
RECORDS_REPORTS_DIR = (DECISION_STORE_DIR / "reports" if os.environ.get("CONSENSUS_TEST_DECISION_DIR")
                       else SYSTEM_ROOT / "reports")
GENESIS_HISTORY_PATH = ARBITER_DIR / "decision_history_genesis.json"
BUNDLED_CONFIG_PATH = RESOURCE_ROOT / "_ARBITER" / "genesis_config.json"
OPERATOR_CONFIG_PATH = ARBITER_DIR / "genesis_config.json"
CONFIG_PATH = OPERATOR_CONFIG_PATH if OPERATOR_CONFIG_PATH.exists() or not is_frozen_runtime() else BUNDLED_CONFIG_PATH
LEGACY_HISTORY_PATH = GENESIS_HISTORY_PATH
EXPORT_DIR = ARBITER_DIR / "exports"
# Test runs set this too (10.2.0), so the events they log never mix with the real system log, which the phone,
# web and MCP votes write to from this folder. Before, a test's made-up "vote_error" looked like a real failure.
LOG_DIR = Path(os.environ["CONSENSUS_TEST_LOG_DIR"]) if os.environ.get("CONSENSUS_TEST_LOG_DIR") else ARBITER_DIR / "logs"
SYSTEM_LOG_PATH = LOG_DIR / "system.jsonl"
WAR_ROOM_RUNTIME_LOG_PATH = LOG_DIR / "war_room_runtime.jsonl"
MEMORY_PATH = DECISION_STORE_DIR / "memory" / "memory.json"
SESSION_MEMORY_PATH = DECISION_STORE_DIR / "memory" / "session_memory.json"
CONTEXT_INDEX_PATH = DECISION_STORE_DIR / "memory" / "context_index.json"
