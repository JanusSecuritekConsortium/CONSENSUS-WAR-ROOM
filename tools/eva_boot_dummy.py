from __future__ import annotations

import argparse
import functools
import os
import platform
import random
import re
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Iterable, Sequence

if TYPE_CHECKING:
    from ui.boot.editions import EditionScreen


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.version import SYSTEM_LAST_PATCH_DATE, SYSTEM_VERSION
from ui.animations.bios_boot import (
    BootHardwareSnapshot,
    _bios_header_lines,
    _boot_color_values,
    _provider_post_line,
    _theme_runtime_label,
    _theme_boot_logo_text,
    capture_boot_hardware_snapshot,
    hardware_diagnostic_rows,
)
from ui.animations.loading import format_loading_bar, get_loading_style
from ui.boot.registry import boot_registry_for_theme
from ui.themes.catalog import THEMES, resolve_theme_key


AUTHOR_LINE = "Chief Architect: Erhardt Von Grupten Mundt"
ORGANIZATION_LINE = "CONSENSUS project"
DEFAULT_WIDTH = 100
MIN_PREVIEW_WIDTH = 64
COMPACT_WIDTH = 96
SUPPORTED_THEME_KEYS = ("eva", "arasaka", "military", "wh40k", "helldivers", "janus")

SPEEDS = {
    # character delay, completed-line delay, centered-logo hold
    "fast": (0.0010, 0.012, 0.40),
    "normal": (0.0030, 0.030, 0.95),
    "slow": (0.0060, 0.060, 1.50),
}
TARGET_BOOT_SECONDS = {"fast": 7.0, "normal": 13.0, "slow": 21.0}
MIN_RENDER_SLEEP = 0.016
# The longest the boot screen pauses for Msty's status before going on without it (10.21.0).
BOOT_PROVIDER_WAIT_SECONDS = 4.0

BASE_CONFIGURATION_ROWS: Sequence[tuple[str, str, str, str]] = (
    ("0D0E0", "SYS", "5296", "kernel"),
    ("0D22C", "SYS", "2416", "terminal_driver"),
    ("0D2C4", "2081", "16384", "consensus_bus"),
    ("0D6C5", "DBFE", "21392", "<free>"),
    ("0DE02", "E000", "8160", "<free>"),
    ("00586", "SYS", "2144", "memory_alignment"),
    ("0060D", "SYS", "3968", "forecast_vector"),
    ("00706", "SYS", "3312", "judgement_gate"),
)

EVA_SUBSYSTEM_ROWS: Sequence[tuple[str, str, str, str]] = (
    ("MELCHIOR-1", "LINK", "99.98%", "ONLINE"),
    ("BALTHASAR-2", "LINK", "99.96%", "ONLINE"),
    ("CASPER-3", "LINK", "99.99%", "ONLINE"),
    ("RATIONALIS", "LOGIC CORE", "NOMINAL", "ONLINE"),
    ("AETERNUM", "TEMPORAL CORE", "NOMINAL", "ONLINE"),
    ("BELLATOR", "TACTICAL MATRIX", "NOMINAL", "ONLINE"),
    ("ARBITER", "QUORUM CONTROL", "LOCKED", "ONLINE"),
)

SUMMARY_LINES = {
    "eva": "PATTERN ANALYSIS: BLUE    CONSENSUS INTEGRITY: 99.97%    HUMAN INTERLOCK: ARMED",
    "arasaka": "BLACKWALL: SECURED    CLEARANCE INTEGRITY: 99.94%    EXECUTIVE CHANNEL: ARMED",
    "military": "THREATCON: GREEN    COMMAND INTEGRITY: 99.91%    AUTHORIZATION BUS: ARMED",
    "wh40k": "MACHINE SPIRIT: PURE    NOOSPHERIC INTEGRITY: 99.88%    SANCTION SEAL: BLESSED",
    "helldivers": "LIBERTY INDEX: MAXIMUM    DEMOCRACY INTEGRITY: 99.93%    STRATAGEM BUS: ARMED",
    "janus": "MIRROR STATE: ALIGNED    DUAL-CHANNEL INTEGRITY: 99.95%    COUNTERPART GATE: ARMED",
}

READY_LINES = {
    "eva": "MAGI CONSENSUS ARRAY READY",
    "arasaka": "ARASAKA EXECUTIVE GRID READY",
    "military": "EXCOMM WAR ROOM READY",
    "wh40k": "IMPERIAL COGITATOR AWAKENED",
    "helldivers": "MANAGED DEMOCRACY INTERFACE READY",
    "janus": "JANUS MIRROR CHANNEL READY",
}

LOADING_BAR_LABELS = {
    "eva": "MAGI-LINK",
    "arasaka": "SECURITY CLEARANCE",
    "military": "TACTICAL",
    "wh40k": "MACHINE-SPIRIT PURITY",
    "helldivers": "DEMOCRATIC AUTHORIZATION",
    "janus": "DUAL-CHANNEL SYNC",
}

HANDOFF_LINES = {
    "eva": "TRANSFERRING CONTROL TO MAGI WAR ROOM...",
    "arasaka": "EXECUTIVE SESSION AUTHORIZED — OPENING WAR ROOM...",
    "military": "BOOT DEVICE ACCEPTED — EXECUTING COMMAND INTERFACE...",
    "wh40k": "THE DATA THRONE AWAITS — ENTER THE WAR ROOM...",
    "helldivers": "DEPLOYING MANAGED DEMOCRACY — OPENING WAR ROOM...",
    "janus": "BOTH FACES AGREE — OPENING WAR ROOM...",
}


@dataclass(frozen=True)
class EvaPalette:
    """Terminal palette fields retained for compatibility with the EVA prototype tests."""

    orange: str = ""  # theme primary
    red: str = ""  # theme secondary
    cyan: str = ""  # theme accent
    white: str = ""  # theme text
    warning: str = ""
    reset: str = ""
    logo: str = ""
    background: str = ""
    theme_key: str = ""


@dataclass(frozen=True)
class ExtendedBootTelemetry(BootHardwareSnapshot):
    """Privacy-safe hardware identity and capacity sampled for one preview."""

    available_memory_mb: int = 0
    cpu_model: str = "PROCESSOR QUERY UNAVAILABLE"
    gpu_model: str = "DISPLAY ADAPTER QUERY UNAVAILABLE"
    os_version: str = "OPERATING SYSTEM QUERY UNAVAILABLE"
    system_drive_total_gib: float = 0.0
    system_drive_free_gib: float = 0.0
    # The letter of the drive CONSENSUS runs from, such as "G:"; empty where drives have no letters (10.21.0).
    system_drive_label: str = ""
    # Free and total graphics card memory in MB from nvidia-smi; 0 when it cannot be read (10.22.0).
    gpu_memory_free_mb: int = 0
    gpu_memory_total_mb: int = 0


@dataclass(frozen=True)
class VoteRecord:
    """Real figures from the decision history for the boot screen's summary line (10.22.0)."""

    recent_votes: int = 0  # real votes (not simulations) in the last RECENT_VOTE_DAYS days
    last_verdict: str = ""
    last_day: date | None = None
    today: date | None = None


@dataclass
class PreviewControls:
    skip: bool = False
    static: bool = False
    extended: bool = False


def _default_patch_date() -> str:
    return SYSTEM_LAST_PATCH_DATE


def _clean_hardware_label(value: object, fallback: str, limit: int = 58) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit] if text else fallback


def short_cpu_name(value: object) -> str:
    """The processor's name without the trade marks and filler that pushed the model number off the narrower
    boot screens: "11th Gen Intel(R) Core(TM) i7-11700K" becomes "Intel Core i7-11700K" (10.21.0)."""
    text = re.sub(r"\((?:R|TM|C)\)|®|™", "", str(value or ""), flags=re.IGNORECASE)
    text = re.sub(r"^\s*\d+(?:st|nd|rd|th)\s+Gen\s+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+@\s*[\d.]+\s*[GM]Hz\b", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:CPU|Processor)\b", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def os_label() -> str:
    """The operating system's name. Windows 11 still reports itself as release 10, so its build number
    (22000 or later) tells the two apart (10.21.0)."""
    system, release = platform.system(), platform.release()
    if system == "Windows" and release == "10":
        getwindowsversion = getattr(sys, "getwindowsversion", None)
        try:
            build = int(getwindowsversion().build) if getwindowsversion else 0
        except (AttributeError, OSError, TypeError, ValueError):
            build = 0
        if build >= 22000:
            release = "11"
    return f"{system} {release} ({platform.machine()})"


@functools.lru_cache(maxsize=1)
def _cpu_model() -> str:
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                return _clean_hardware_label(short_cpu_name(value), "WINDOWS PROCESSOR")
        except (OSError, ImportError):
            pass
    return _clean_hardware_label(
        short_cpu_name(platform.processor() or platform.machine()),
        "PROCESSOR QUERY UNAVAILABLE",
    )


@functools.lru_cache(maxsize=1)
def _gpu_model() -> str:
    if os.name == "nt":
        try:
            import winreg

            video_path = r"SYSTEM\CurrentControlSet\Control\Video"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, video_path) as video_key:
                for guid_index in range(winreg.QueryInfoKey(video_key)[0]):
                    guid = winreg.EnumKey(video_key, guid_index)
                    try:
                        with winreg.OpenKey(video_key, rf"{guid}\0000") as adapter_key:
                            value, _ = winreg.QueryValueEx(adapter_key, "DriverDesc")
                    except OSError:
                        continue
                    label = _clean_hardware_label(value, "")
                    if label and "basic display" not in label.lower():
                        return label
        except (OSError, ImportError):
            pass
    return "DISPLAY ADAPTER QUERY UNAVAILABLE"


def _available_memory_mb(total_memory_mb: int) -> int:
    try:
        import psutil  # type: ignore

        return max(1, round(psutil.virtual_memory().available / (1024**2)))
    except Exception:
        return total_memory_mb


def _gpu_memory_mb() -> tuple[int, int]:
    """(free, total) graphics card memory in MB from nvidia-smi; (0, 0) when it cannot be read."""
    import subprocess

    try:
        completed = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.free,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        rows = [[int(float(part)) for part in line.split(",")] for line in completed.stdout.splitlines() if line.strip()]
        return sum(row[0] for row in rows), sum(row[1] for row in rows)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return 0, 0


def drive_text(snapshot: object, free_only: bool = False, totals: bool = False) -> str:
    """The free space of the drive CONSENSUS runs from, led by its letter when it has one (10.21.0)."""
    free = getattr(snapshot, "system_drive_free_gib", 0.0)
    total = getattr(snapshot, "system_drive_total_gib", 0.0)
    label = getattr(snapshot, "system_drive_label", "")
    prefix = f"{label} " if label else ""
    if free_only:
        return f"{prefix}{free:.1f} GiB FREE"
    if totals:
        return f"{prefix}{free:.1f} GiB FREE / {total:.1f} GiB TOTAL"
    return f"{prefix}{free:.1f}/{total:.1f} GiB FREE"


def capture_extended_boot_telemetry() -> ExtendedBootTelemetry:
    base = capture_boot_hardware_snapshot()
    # The drive CONSENSUS runs from (G:, where the models live), not the Windows drive (10.21.0).
    from core.paths import PORTABLE_DRIVE

    system_root = Path(PORTABLE_DRIVE)
    if not str(system_root).endswith(("\\", "/")):
        system_root = Path(f"{system_root}\\")
    try:
        drive = shutil.disk_usage(system_root)
        total_gib = drive.total / (1024**3)
        free_gib = drive.free / (1024**3)
    except OSError:
        total_gib = 0.0
        free_gib = 0.0
    gpu_free, gpu_total = _gpu_memory_mb()
    return ExtendedBootTelemetry(
        total_memory_mb=base.total_memory_mb,
        physical_cores=base.physical_cores,
        logical_threads=base.logical_threads,
        memory_fallback=base.memory_fallback,
        topology_fallback=base.topology_fallback,
        available_memory_mb=_available_memory_mb(base.total_memory_mb),
        cpu_model=_cpu_model(),
        gpu_model=_gpu_model(),
        os_version=_clean_hardware_label(os_label(), "OPERATING SYSTEM QUERY UNAVAILABLE"),
        system_drive_total_gib=total_gib,
        system_drive_free_gib=free_gib,
        system_drive_label=system_root.drive,
        gpu_memory_free_mb=gpu_free,
        gpu_memory_total_mb=gpu_total,
    )


def _terminal_width(requested: int | None = None) -> int:
    if requested is not None:
        return max(MIN_PREVIEW_WIDTH, requested)
    return max(MIN_PREVIEW_WIDTH, shutil.get_terminal_size((DEFAULT_WIDTH, 30)).columns)


def _center_block(text: str, width: int) -> list[str]:
    lines = text.rstrip("\n").splitlines()
    block_width = max((len(line) for line in lines), default=0)
    pad = " " * max(0, (width - block_width) // 2)
    return [pad + line for line in lines]


def _rule(title: str, width: int) -> str:
    title_text = f" {title} "
    remaining = max(4, width - len(title_text))
    left = remaining // 2
    right = remaining - left
    return ("-" * left) + title_text + ("-" * right)


def _diagnostic_line(name: str, action: str, detail: str, status: str) -> str:
    return f"{name:<23}{action:<12}{detail:<27}{status:>10}"


def _configuration_line(addr: str, psp: str, blocks: str, size: str, owner: str) -> str:
    return f"{addr:<11}{psp:<11}{blocks:>5}{size:>11}   {owner}"


def _subsystem_line(node: str, subsystem: str, value: str, status: str) -> str:
    return f"{node:<28}{subsystem:<28}{value:>10}{status:>14}"


def _owner_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug[:32] or "system_component"


def _diagnostic_rows(
    theme_key: str,
    snapshot: BootHardwareSnapshot | None = None,
) -> list[tuple[str, str, str, str]]:
    theme = THEMES[theme_key]
    registry = boot_registry_for_theme(theme_key)
    runtime = registry.post_checks[0].removeprefix("[OK] ")
    active_snapshot = snapshot or capture_extended_boot_telemetry()
    rows = [
        *hardware_diagnostic_rows(active_snapshot),
        ("I/O VECTORS", "CHECK", theme.boot_profile_id.upper(), "OK"),
        ("CONSOLE DRIVERS", "CHECK", "VT-09 / UTF-8", "OK"),
        ("ROUTING TABLES", "CHECK", "12 CHANNELS", "OK"),
        ("STATUS ANALYZER", "CHECK", theme.panel_style.upper()[:24], "OK"),
        ("SECURITY INTERLOCK", "CHECK", theme.border_style.upper()[:24], "OK"),
        ("THEME RUNTIME", "CHECK", runtime.upper()[:24], "OK"),
    ]
    if isinstance(active_snapshot, ExtendedBootTelemetry):
        rows[3:3] = [
            ("MEMORY AVAILABLE", "DETECT", f"{active_snapshot.available_memory_mb:,} MB", "OK"),
            ("CPU MODEL", "DETECT", active_snapshot.cpu_model[:24], "OK"),
            ("DISPLAY ADAPTER", "DETECT", active_snapshot.gpu_model[:24], "OK"),
            ("OS RUNTIME", "DETECT", active_snapshot.os_version[:24], "OK"),
            (
                "SYSTEM DRIVE",
                "DETECT",
                drive_text(active_snapshot),
                "OK",
            ),
        ]
    return rows


def _configuration_rows(theme_key: str) -> list[tuple[str, str, str, str, str]]:
    owners = [row[3] for row in BASE_CONFIGURATION_ROWS[:3]]
    owners.extend(_owner_slug(device) for device in boot_registry_for_theme(theme_key).devices)
    rows: list[tuple[str, str, str, str, str]] = []
    for index, (addr, psp, size, fallback_owner) in enumerate(BASE_CONFIGURATION_ROWS):
        owner = owners[index] if index < len(owners) else fallback_owner
        rows.append((addr, psp, "1", size, owner))
    return rows


def _subsystem_rows(theme_key: str) -> list[tuple[str, str, str, str]]:
    if theme_key == "eva":
        return list(EVA_SUBSYSTEM_ROWS)
    theme = THEMES[theme_key]
    rows = [
        (labels["node"][:27], labels["core"][:27], "NOMINAL", "ONLINE")
        for labels in theme.monolith_labels.values()
    ]
    rows.append(("ARBITER", "QUORUM CONTROL", "LOCKED", "ONLINE"))
    return rows


def format_theme_loading_bar(theme_id: str, percent: int, unicode: bool = True) -> str:
    return format_loading_bar(theme_id, percent, ascii_only=not unicode)


def format_magi_loading_bar(percent: int, unicode: bool = True) -> str:
    return format_theme_loading_bar("eva", percent, unicode=unicode)


def _logo_prefix(theme_key: str, width: int) -> list[str]:
    logo = _theme_boot_logo_text(theme_key)
    if max((len(line) for line in logo.splitlines()), default=0) > width:
        title = f"[ {THEMES[theme_key].display_name.upper()} BOOT ROM ]"
        return [title.center(width), ("=" * min(width, len(title) + 12)).center(width), ""]
    return [*_center_block(logo, width), ""]


def _common_footer(theme_key: str, unicode: bool) -> list[str]:
    loading = get_loading_style(theme_key)
    return [
        "",
        loading.label,
        format_theme_loading_bar(theme_key, 100, unicode=unicode),
        READY_LINES[theme_key],
        HANDOFF_LINES[theme_key],
    ]


def _provider_runtime_line(theme_key: str, provider_status: dict[str, object]) -> str:
    line = _provider_post_line(provider_status)
    if line == "[OK] Provider Runtime":
        line = f"[OK] {_theme_runtime_label(theme_key)}"
    return line


def _themed_provider_lines(
    theme_key: str,
    provider_status: dict[str, object],
    width: int,
    unicode: bool,
    snapshot: object = None,
) -> list[str]:
    runtime = _provider_runtime_line(theme_key, provider_status)
    warning = memory_warning(provider_status, snapshot) if snapshot is not None else ""  # 10.22.0
    if theme_key == "arasaka":
        return [_boxed_rule(width), _boxed_full(runtime, width),
                *([_boxed_full(warning, width)] if warning else []), _boxed_rule(width)]
    if theme_key == "wh40k":
        return [_ritual_rule(width, unicode), _ritual_frame(runtime, width, unicode),
                *([_ritual_frame(warning, width, unicode)] if warning else [])]
    if theme_key == "janus":
        return [_dual_column(runtime, runtime, width), *([warning] if warning else [])]
    if theme_key == "helldivers":
        return [f'VERIFY "{_theme_runtime_label(theme_key).upper()}": {runtime}',
                *([f'VERIFY "MEMORY": {warning}'] if warning else [])]
    return [runtime, *([warning] if warning else [])]


# A monolith whose model Msty cannot give shows that on the boot screen in place of its usual all-clear word
# (10.21.0). Janus's counterpart column mirrors the monolith on its line.
MONOLITH_STATE_WORDS = {"offline": "OFFLINE", "missing": "MISSING", "remapped": "STAND-IN"}
MONOLITH_BOOT_NAMES = {
    "RATIONALIS": ("RATIONALIS", "COUNTERLOGIC"),
    "AETERNUM": ("AETERNUM", "COUNTERFUTURE"),
    "BELLATOR": ("BELLATOR", "COUNTERFORCE"),
    "ARBITER": ("ARBITER", "MIRROR SEAL"),
}
ALL_CLEAR_WORDS = re.compile(
    r"(?<![A-Z])(YIELD VERIFIED|AUTHORIZED|COMPLIANT|ACCEPTED|BLESSED|AFFIRM|ONLINE|LOCKED|ARMED|OK)(?![A-Z])"
)
OFFLINE_PROBE_STATUS = {"status": "offline", "model_status": {name: "offline" for name in MONOLITH_BOOT_NAMES}}


def monolith_states(provider_status: object) -> dict[str, str]:
    """The word for each monolith whose model is not ready; nothing while Msty's status is still unknown."""
    if not isinstance(provider_status, dict):
        return {}
    payload = provider_status.get("provider", provider_status)
    if not isinstance(payload, dict) or str(payload.get("status") or "unknown").lower() == "unknown":
        return {}
    states = payload.get("model_status") or {}
    if not isinstance(states, dict):
        return {}
    words: dict[str, str] = {}
    for agent_id, state in states.items():
        word = MONOLITH_STATE_WORDS.get(str(state).lower())
        if word and str(agent_id).upper() in MONOLITH_BOOT_NAMES:
            words[str(agent_id).upper()] = word
    return words


def _swap_word(line: str, start: int, end: int, word: str) -> str:
    """Put word where line[start:end] was, keeping the columns and frames around it where the spaces allow."""
    change = len(word) - (end - start)
    rest = line[end:]
    at_line_end = not rest.strip()
    right_aligned = at_line_end and line[max(0, start - 2):start] == "  "
    if change <= 0:
        if right_aligned:
            return line[:start] + " " * -change + word + rest
        return line[:start] + word + " " * -change + rest
    room_after = len(rest) - len(rest.lstrip(" "))
    if room_after >= change:
        return line[:start] + word + rest[change:]
    room_before = len(line[:start]) - len(line[:start].rstrip(" "))
    if right_aligned and room_before > change:
        return line[: start - change] + word + rest
    return line[:start] + word + rest


def mark_monolith_states(lines: Sequence[str], provider_status: object) -> list[str]:
    """The boot lines with each unready monolith's all-clear word replaced by OFFLINE, MISSING or STAND-IN."""
    words = monolith_states(provider_status)
    if not words:
        return list(lines)
    marked: list[str] = []
    for line in lines:
        for agent_id, word in words.items():
            for name in MONOLITH_BOOT_NAMES[agent_id]:
                for found in list(re.finditer(rf"(?<![A-Za-z_]){re.escape(name)}(?![A-Za-z_])", line)):
                    bar = re.search(r"[|║]", line[found.end():])
                    stop = found.end() + bar.start() if bar else len(line)
                    clear = None
                    for clear in ALL_CLEAR_WORDS.finditer(line, found.end(), stop):
                        pass
                    if clear is not None:
                        line = _swap_word(line, clear.start(), clear.end(), word)
        marked.append(line)
    return marked


# --- 10.22.0: what the boot screen adds on top of each theme's own layout -------------------------------------
# One line naming the keys that work while the screen is drawn (Windows consoles only, where they are read).
HINT_LINE = "ESC OR SPACE: SKIP   F2 OR DEL: EXTENDED DIAGNOSTICS   F12: SHOW ALL AT ONCE"
# A console lower than this keeps the key line at the top of the screen, where it scrolls away (10.23.2).
PIN_MIN_ROWS = 12
# About once in RARE_LINE_ODDS starts, the theme slips in one line of its own.
RARE_LINE_ODDS = 500
RARE_LINES = {
    "military": "EXCOMM NOTE: THE COFFEE MACHINE HAS ALSO REACHED CONSENSUS.",
    "eva": "MAGI NOTE: CASPER PROPOSED A LUNCH BREAK. OVERRULED, 2 TO 1.",
    "arasaka": "ASSET NOTICE: YOUR LOYALTY HAS BEEN PRE-APPROVED. NO FURTHER ACTION IS REQUIRED.",
    "wh40k": "LITANY ADDENDUM: THE MACHINE SPIRIT REQUESTS MORE INCENSE.",
    "helldivers": "MINISTRY NOTICE: DOUBTING THIS BOOT SCREEN IS A TREASONOUS ACT.",
    "janus": "MIRROR NOTE: THE OTHER FACE SAYS HELLO. IT ALWAYS DOES.",
}
RECENT_VOTE_DAYS = 30
# The summary line's three fields: a word that follows Msty's status (ready, degraded, offline), the real votes of
# the last RECENT_VOTE_DAYS days and the last verdict with its date. It replaced invented percentages.
SUMMARY_FIELDS = {
    "military": ("THREATCON", ("GREEN", "AMBER", "RED"), "VOTES IN 30 DAYS", "LAST VERDICT"),
    "eva": ("PATTERN ANALYSIS", ("BLUE", "ORANGE", "RED"), "RESOLUTIONS IN 30 DAYS", "LAST RESOLUTION"),
    "arasaka": ("BLACKWALL", ("SECURED", "BREACHED", "DOWN"), "RULINGS IN 30 DAYS", "LAST RULING"),
    "wh40k": ("MACHINE SPIRIT", ("PURE", "TROUBLED", "SILENT"), "RITES IN 30 DAYS", "LAST JUDGEMENT"),
    "helldivers": ("LIBERTY INDEX", ("MAXIMUM", "REDUCED", "SUPPRESSED"), "VOTES IN 30 DAYS", "LAST VERDICT"),
    "janus": ("MIRROR STATE", ("ALIGNED", "DRIFTING", "DARK"), "DECISIONS IN 30 DAYS", "LAST DECISION"),
}
MONTH_NAMES = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
HELLDIVERS_SQUAD_LABELS = {"ARBITER": "MINISTRY OF TRUTH OVERSIGHT"}


def capture_vote_record(path: Path | None = None, today: date | None = None) -> VoteRecord:
    """Real votes of the last RECENT_VOTE_DAYS days and the last verdict, from the decision history."""
    from core.analytics.decision_metrics import load_decisions
    from core.history import is_real_decision

    today = today or date.today()
    if path is None:
        from core.paths import HISTORY_PATH

        path = HISTORY_PATH
    dated: list[tuple[datetime, str]] = []
    for record in load_decisions(path):
        if not is_real_decision(record):  # 10.23.3: an attempt no real model answered is not a real vote
            continue
        try:
            moment = datetime.fromisoformat(str(record.get("timestamp", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        dated.append((moment.replace(tzinfo=None), str(record.get("verdict") or "")))
    if not dated:
        return VoteRecord(today=today)
    since = today - timedelta(days=RECENT_VOTE_DAYS)
    moment, verdict = max(dated, key=lambda item: item[0])
    return VoteRecord(
        recent_votes=sum(1 for when, _verdict in dated if when.date() > since),
        last_verdict=verdict,
        last_day=moment.date(),
        today=today,
    )


def _status_word(provider_status: object) -> str:
    """ready, degraded or offline, from the provider's own word (the runtime's wrapper says "degraded" for an
    offline provider). A status still unknown keeps the theme's usual word."""
    payload = provider_status.get("provider", provider_status) if isinstance(provider_status, dict) else {}
    status = str(payload.get("status") or "unknown").lower() if isinstance(payload, dict) else "unknown"
    if status == "offline":
        return "offline"
    states = payload.get("model_status") if isinstance(payload, dict) else None
    if isinstance(states, dict) and any(str(state).lower() not in {"ready", "mock"} for state in states.values()):
        return "degraded"  # a voter's model offline, missing or stood in for
    return "ready" if status in {"ready", "unknown", "mock"} else "degraded"


def summary_text(theme_key: str, provider_status: object, record: VoteRecord, limit: int = 0) -> str:
    """The summary line; when it is longer than limit, it drops how long ago the last vote was."""
    label, words, votes_label, last_label = SUMMARY_FIELDS[theme_key]
    state = {"ready": words[0], "degraded": words[1], "offline": words[2]}[_status_word(provider_status)]
    ago = ""
    if record.last_day is None:
        last = "NONE YET"
    else:
        days = max(0, ((record.today or date.today()) - record.last_day).days)
        ago = " (TODAY)" if days == 0 else (" (1 DAY AGO)" if days == 1 else f" ({days} DAYS AGO)")
        verdict = (record.last_verdict or "UNKNOWN").replace("_", " ").upper()
        last = f"{verdict}, {record.last_day.day} {MONTH_NAMES[record.last_day.month - 1]}"
    text = f"{label}: {state}   {votes_label}: {record.recent_votes}   {last_label}: {last}{ago}"
    if limit and len(text) > limit:
        text = f"{label}: {state}   {votes_label}: {record.recent_votes}   {last_label}: {last}"
    if limit and len(text) > limit:
        text = f"{label}: {state}  {votes_label}: {record.recent_votes}  LAST: {last}"
    return text


def _replace_summary(
    theme_key: str, lines: list[str], provider_status: object, record: VoteRecord, width: int, unicode: bool
) -> list[str]:
    old = SUMMARY_LINES[theme_key]
    for index, line in enumerate(lines):
        if old[:24] in line:  # a frame may have cut the end of the line off
            framed = line.strip() != old
            text = summary_text(theme_key, provider_status, record, (width - 3) if framed else width)
            lines[index] = _ritual_frame(text, width, unicode) if framed else line.replace(old, text)
            break
    return lines


def _gpu_line(theme_key: str, snapshot: object, width: int, unicode: bool) -> tuple[str, str]:
    """(the line it goes after, the graphics memory line) in the theme's own style."""
    free = getattr(snapshot, "gpu_memory_free_mb", 0)
    total = getattr(snapshot, "gpu_memory_total_mb", 0)
    styles = {
        "military": ("AVAILABLE MEMORY: ", f"GRAPHICS MEMORY: {free:,} MB FREE / {total:,} MB"),
        "eva": ("MEMORY AVAILABLE", _diagnostic_line("GRAPHICS MEMORY", "DETECT", f"{free:,}/{total:,} MB FREE", "OK")),
        "arasaka": ("|AVAILABLE RAM  :", _boxed_pair(f"Graphics Free  : {free:,} MB", f"Graphics Total : {total:,} MB", width)),
        "wh40k": ("AVAILABLE MEMORY ....", _ritual_frame(f"GRAPHICS RELIQUARY ...... {free:,} MB FREE OF {total:,} MB", width, unicode)),
        "helldivers": ("MB AVAILABLE TO DEFEND FREEDOM", f"{free:,} OF {total:,} MB GRAPHICS MEMORY READY FOR DEPLOYMENT"),
        "janus": ("AVAILABLE RAM  :", _dual_column(f"GRAPHICS FREE : {free:,} MB", f"GRAPHICS TOTAL: {total:,} MB", width)),
    }
    return styles[theme_key]


def _add_gpu_line(theme_key: str, lines: list[str], snapshot: object, width: int, unicode: bool) -> list[str]:
    if getattr(snapshot, "gpu_memory_total_mb", 0) <= 0:
        return lines
    anchor, gpu = _gpu_line(theme_key, snapshot, width, unicode)
    for index, line in enumerate(lines):
        if anchor in line:
            lines.insert(index + 1, gpu)
            break
    return lines


def memory_warning(provider_status: object, snapshot: object) -> str:
    """A warning when the biggest voter's model would not fit beside the rest of the PC; "" when it would.

    The rule is the vote's own (runtime._make_room_for): the model file plus MEMORY_HEADROOM_BYTES must fit in free
    RAM and graphics memory, counting the models Msty holds now as free because the vote unloads them."""
    memory = provider_status.get("boot_memory") if isinstance(provider_status, dict) else None
    if not isinstance(memory, dict) or not memory.get("needed_mb"):
        return ""
    free_mb = (getattr(snapshot, "available_memory_mb", 0) + getattr(snapshot, "gpu_memory_free_mb", 0)
               + int(memory.get("resident_mb") or 0))
    needed_mb = int(memory["needed_mb"])
    if free_mb >= needed_mb:
        return ""
    return (f"[WARN] LOW MEMORY: {free_mb / 1024:.0f} GB FREE, {memory.get('agent', 'A VOTER')} NEEDS "
            f"{needed_mb / 1024:.0f} GB - CLOSE PROGRAMS BEFORE A VOTE")


def _edition_banner(edition: "EditionScreen", width: int) -> list[str]:
    rule = ("=" * min(width, max(len(line) for line in edition.banner) + 8)).center(width).rstrip()
    return [rule, *(line.center(width).rstrip() for line in edition.banner), rule, ""]


def _helldivers_squad_lines() -> list[str]:
    labels = THEMES["helldivers"].monolith_labels
    lines = ['LOAD "SQUAD",8', "SEARCHING FOR SQUAD"]
    for agent_id in MONOLITH_BOOT_NAMES:
        label = HELLDIVERS_SQUAD_LABELS.get(agent_id) or labels.get(agent_id, {}).get("node", agent_id)
        lines.append(f"{agent_id:<12}{(label + ' '):.<38} ARMED")
    return [*lines, "READY.", ""]


def _compact_notice(theme_key: str, width: int, unicode: bool) -> list[str]:
    message = "COMPACT DISPLAY — PRESS F2 FOR EXTENDED DIAGNOSTICS"
    if theme_key == "arasaka":
        return [_boxed_rule(width), _boxed_full(message, width), _boxed_rule(width)]
    if theme_key == "wh40k":
        return [
            _ritual_rule(width, unicode),
            _ritual_frame(message, width, unicode),
            _ritual_rule(width, unicode),
        ]
    if theme_key == "helldivers":
        return ["", f"REM {message}", ""]
    if theme_key == "janus":
        return ["", _dual_column("COMPACT DISPLAY", "F2: EXTENDED DIAGNOSTICS", width), ""]
    return ["", _rule(message, width), ""]


def _fit_preview_lines(lines: Sequence[str], width: int) -> list[str]:
    return [line if len(line) <= width else line[: max(1, width - 1)] + "…" for line in lines]


def _compact_preview_lines(
    theme_key: str,
    lines: Sequence[str],
    width: int,
    unicode: bool,
) -> list[str]:
    logo_count = len(_logo_prefix(theme_key, width))
    logo = list(lines[:logo_count])
    body = list(lines[logo_count:])
    if len(body) <= 30:
        return list(lines)
    head_count = 14
    tail_count = 13
    return [
        *logo,
        *body[:head_count],
        *_compact_notice(theme_key, width, unicode),
        *body[-tail_count:],
    ]


def _build_eva_dense_dummy_lines(
    *,
    width: int,
    patch: str,
    unicode: bool,
    snapshot: ExtendedBootTelemetry,
) -> list[str]:
    theme_key = "eva"
    theme = THEMES[theme_key]
    header = _bios_header_lines(theme_key, SYSTEM_VERSION)
    lines = _logo_prefix(theme_key, width)
    lines.extend(header)
    lines.extend(
        [
            AUTHOR_LINE,
            ORGANIZATION_LINE,
            f"LAST PATCH: {patch} | BUILD: v{SYSTEM_VERSION} | MODE: HIGH",
            "",
            _rule("SYSTEM DIAGNOSTICS", width),
            _diagnostic_line("DEVICE", "STATE", "PARAMETERS", "RESULT"),
            _diagnostic_line("-" * 18, "-" * 7, "-" * 18, "-" * 6),
        ]
    )
    lines.extend(_diagnostic_line(*row) for row in _diagnostic_rows(theme_key, snapshot))
    lines.extend(
        [
            "",
            _rule("CONSENSUS SYSTEM CONFIGURATION", width),
            _configuration_line("ADDR", "PSP", "BLKS", "SIZE", "OWNER / PARAMETERS"),
            _configuration_line("-" * 5, "-" * 4, "-" * 4, "-" * 4, "-" * 18),
        ]
    )
    lines.extend(_configuration_line(*row) for row in _configuration_rows(theme_key))
    lines.extend(
        [
            "",
            _rule(theme.display_name.upper(), width),
            _subsystem_line("NODE", "SUBSYSTEM", "VALUE", "STATUS"),
            _subsystem_line("-" * 12, "-" * 14, "-" * 7, "-" * 8),
        ]
    )
    lines.extend(_subsystem_line(*row) for row in _subsystem_rows(theme_key))
    lines.extend(["", SUMMARY_LINES[theme_key], *_common_footer(theme_key, unicode)])
    return lines


def _build_military_post_dummy_lines(
    *,
    width: int,
    patch: str,
    unicode: bool,
    snapshot: ExtendedBootTelemetry,
) -> list[str]:
    theme_key = "military"
    memory_gib = snapshot.total_memory_mb / 1024
    lines = _logo_prefix(theme_key, width)
    lines.extend(
        [
            "EXCOMM TACTICAL AMIBIOS (C) 2026 CONSENSUS project",
            f"EXCOMM SABERTOOTH COMMAND BOARD   ACPI BIOS REVISION {SYSTEM_VERSION}",
            f"BUILD: v{SYSTEM_VERSION}   LAST PATCH: {patch}   MODE: HIGH",
            AUTHOR_LINE,
            "",
            f"CPU: {snapshot.cpu_model}",
            f"     {snapshot.physical_cores} PHYSICAL CORES / {snapshot.logical_threads} LOGICAL THREADS",
            f"TOTAL MEMORY: {snapshot.total_memory_mb:,} MB ({memory_gib:.1f} GiB USABLE)",
            f"AVAILABLE MEMORY: {snapshot.available_memory_mb:,} MB",
            f"MEMORY CHECK: {snapshot.total_memory_mb:,} MB  OK",
            f"DISPLAY ADAPTER: {snapshot.gpu_model}",
            f"OPERATING SYSTEM: {snapshot.os_version}",
            f"SYSTEM DRIVE: {drive_text(snapshot, totals=True)}",
            "",
            "USB DEVICES TOTAL: 1 KEYBOARD, 1 POINTER, 2 SECURE HUBS",
            "DETECTED ATA/NVME DEVICES...",
            "NVME PORT0: CONSENSUS SYSTEM VOLUME",
            "NVME PORT1: ARBITER AUDIT ARCHIVE",
            "",
            "PCI DEVICE LISTING...",
            "BUS  DEV  FUNCTION              IRQ   STATUS",
            "00   01   COMMAND BRIDGE        09    ENABLED",
            "00   04   SECURE DISPLAY        11    ENABLED",
            "01   00   TACTICAL NETWORK      10    LINKED",
            "02   00   QUORUM COPROCESSOR    12    ENABLED",
            "03   00   AUDIT ARCHIVE         14    LOCKED",
            "",
            "BOOT PRIORITY:",
            "  1. CONSENSUS SYSTEM VOLUME",
            "  2. ARBITER RECOVERY PARTITION",
            "  3. EXCOMM SECURE NETWORK",
            "",
            "INITIALIZING COMMAND DEVICES...",
            "RATIONALIS LOGIC MATRIX .............. OK",
            "AETERNUM FORECAST ARRAY .............. OK",
            "BELLATOR TACTICAL GRID ............... OK",
            "ARBITER QUORUM CONTROLLER ............ OK",
            "COMMAND AUTHORIZATION BUS ............ OK",
            "TACTICAL NETWORK HANDSHAKE ........... OK",
            "",
            SUMMARY_LINES[theme_key],
            "",
            "PRESS DEL TO ENTER EXCOMM SETUP",
            "BOOTING CONSENSUS WAR ROOM...",
            *_common_footer(theme_key, unicode),
        ]
    )
    return lines


def _boxed_full(text: str, width: int) -> str:
    inner = max(1, width - 2)
    return "|" + text[:inner].center(inner) + "|"


def _boxed_pair(left: str, right: str, width: int) -> str:
    inner = max(5, width - 3)
    left_width = inner // 2
    right_width = inner - left_width
    return "|" + left[:left_width].ljust(left_width) + "|" + right[:right_width].ljust(right_width) + "|"


def _boxed_rule(width: int) -> str:
    inner = max(1, width - 2)
    return "+" + ("-" * inner) + "+"


def _build_arasaka_configuration_dummy_lines(
    *,
    width: int,
    patch: str,
    unicode: bool,
    snapshot: ExtendedBootTelemetry,
) -> list[str]:
    theme_key = "arasaka"
    lines = _logo_prefix(theme_key, width)
    lines.extend(
        [
            _boxed_rule(width),
            _boxed_full("ARASAKA SYSTEM CONFIGURATION / EXECUTIVE SECURITY GRID", width),
            _boxed_full(f"BUILD: v{SYSTEM_VERSION}  |  LAST PATCH {patch}", width),
            _boxed_full(AUTHOR_LINE, width),
            _boxed_rule(width),
            _boxed_full(f"MEMORY CHECK: {snapshot.total_memory_mb:,} MB  OK", width),
            _boxed_pair(
                f"Main Processor : {snapshot.physical_cores} PHYSICAL CORES",
                f"Thread Matrix  : {snapshot.logical_threads} LOGICAL THREADS",
                width,
            ),
            _boxed_pair(
                f"Base Memory    : {snapshot.total_memory_mb:,} MB",
                f"Memory Class   : {snapshot.total_memory_mb / 1024:.1f} GiB USABLE",
                width,
            ),
            _boxed_pair(
                f"AVAILABLE RAM  : {snapshot.available_memory_mb:,} MB",
                f"System Drive   : {drive_text(snapshot)}",
                width,
            ),
            _boxed_pair(f"CPU Identity   : {snapshot.cpu_model}", f"Display Adapter: {snapshot.gpu_model}", width),
            _boxed_pair(f"Runtime        : {snapshot.os_version}", "Telemetry      : LIVE / PRIVATE", width),
            _boxed_pair("Display Type   : CORPORATE RED/BLACK", "Console Driver : VT-09 / UTF-8", width),
            _boxed_pair("Security ROM   : ARSK-7851", "Executive Port : ENCRYPTED", width),
            _boxed_rule(width),
            _boxed_full("MEMORY BANK / SECURE ENCLAVE INVENTORY", width),
            _boxed_pair("BANK 0         : CONSENSUS KERNEL", "ENCLAVE 0      : BLACKWALL ROOT", width),
            _boxed_pair("BANK 1         : FORECAST CACHE", "ENCLAVE 1      : EXECUTIVE KEYS", width),
            _boxed_pair("BANK 2         : TACTICAL MATRIX", "ENCLAVE 2      : AUDIT LEDGER", width),
            _boxed_pair("BANK 3         : QUORUM RESERVE", "ENCLAVE 3      : RECOVERY SEAL", width),
            _boxed_rule(width),
            _boxed_full("CORPORATE NETWORK ROUTING / TRUST DOMAINS", width),
            _boxed_pair("ROUTE 00       : ARASAKA_CORE", "TRUST          : INTERNAL", width),
            _boxed_pair("ROUTE 01       : EXEC_TRIBUNAL", "TRUST          : RESTRICTED", width),
            _boxed_pair("ROUTE 02       : CONSENSUS_BUS", "TRUST          : VERIFIED", width),
            _boxed_pair("ROUTE 03       : WAR_ROOM", "TRUST          : AUTHORIZED", width),
            _boxed_rule(width),
            _boxed_pair("BLACKWALL GATE : SECURED", "COUNTERINTEL   : ONLINE", width),
            _boxed_pair("RATIONALIS     : COMPLIANT", "AETERNUM       : YIELD VERIFIED", width),
            _boxed_pair("BELLATOR       : ARMED", "ARBITER        : AUTHORIZED", width),
            _boxed_rule(width),
            "",
            SUMMARY_LINES[theme_key],
            "CORPORATE ASSET AUDIT COMPLETE.",
            "EXECUTIVE CREDENTIAL ACCEPTED.",
            *_common_footer(theme_key, unicode),
        ]
    )
    return lines


def _build_helldivers_basic_dummy_lines(
    *,
    width: int,
    patch: str,
    unicode: bool,
    snapshot: ExtendedBootTelemetry,
) -> list[str]:
    theme_key = "helldivers"
    banner = f"*****  SUPER EARTH COMMAND BASIC v{SYSTEM_VERSION}  *****"
    lines = _logo_prefix(theme_key, width)
    lines.extend(
        [
            banner.center(width),
            "",
            f"{snapshot.total_memory_mb:,} MB RAM SYSTEM   {snapshot.total_memory_mb * 1024:,} DEMOCRATIC BYTES FREE",
            f"{snapshot.available_memory_mb:,} MB AVAILABLE TO DEFEND FREEDOM",
            f"{snapshot.physical_cores} PHYSICAL FREEDOM CORES / {snapshot.logical_threads} LOGICAL LIBERTY THREADS",
            f"PROCESSOR: {snapshot.cpu_model}",
            f"DISPLAY: {snapshot.gpu_model}",
            f"SYSTEM DISK: {drive_text(snapshot)}",
            f"RUNTIME: {snapshot.os_version}",
            f"MINISTRY BUILD: v{SYSTEM_VERSION}   PATCH {patch}",
            AUTHOR_LINE,
            "",
            "READY.",
            'LOAD "MANAGED DEMOCRACY",8,1',
            "SEARCHING FOR MANAGED DEMOCRACY",
            "",
            'LOAD "$",8',
            '0 "SUPER EARTH DOS" 2A',
            '  64  "LIBERTY.KERN"       PRG',
            '  96  "STRATAGEM.BUS"      PRG',
            ' 128  "HELLDIVER.MATRIX"   PRG',
            ' 192  "TRIBUNAL.SYS"       PRG',
            ' 256  "CONSENSUS.WAR"      PRG',
            "65535 DEMOCRATIC BLOCKS FREE.",
            "READY.",
            "",
            "LIST",
            "10 PRINT \"INITIALIZING MINISTRY UPLINK\"",
            "20 VERIFY \"LIBERTY.KERN\",8,1",
            "30 POKE STRATAGEM_BUS,AUTHORIZED",
            "40 GOSUB HELLDIVER_DEPLOYMENT_MATRIX",
            "50 IF DISSENT>0 THEN GOTO 10",
            "60 SYS CONSENSUS_WAR_ROOM",
            "READY.",
            "",
            *_helldivers_squad_lines(),  # 10.22.0: the monoliths, so their state shows here too
            "LOADING STRATAGEM COMMAND BUS",
            "LOADING HELLDIVER DEPLOYMENT MATRIX",
            "LOADING SUPER EARTH TRIBUNAL",
            "VERIFYING CITIZEN AUTHORIZATION",
            "DISTRIBUTING APPROVED STRATAGEMS",
            "READY.",
            "RUN",
            SUMMARY_LINES[theme_key],
            *_common_footer(theme_key, unicode),
        ]
    )
    return lines


def _dual_column(left: str, right: str, width: int) -> str:
    inner = max(10, width - 4)
    left_width = inner // 2
    right_width = inner - left_width
    return left[:left_width].ljust(left_width) + " || " + right[:right_width].ljust(right_width)


def _build_janus_mirror_dummy_lines(
    *,
    width: int,
    patch: str,
    unicode: bool,
    snapshot: ExtendedBootTelemetry,
) -> list[str]:
    theme_key = "janus"
    checksum = f"{(snapshot.total_memory_mb * snapshot.logical_threads) & 0xFFFFFFFF:08X}"
    lines = _logo_prefix(theme_key, width)
    lines.extend(
        [
            _rule("JANUS DUAL-FRONT INITIALIZATION", width),
            f"BUILD: v{SYSTEM_VERSION}   LAST PATCH: {patch}   MIRROR MODE: ACTIVE",
            AUTHOR_LINE,
            "",
            _dual_column("PRIMARY FACE / FORWARD", "COUNTERPART FACE / REFLECTION", width),
            _dual_column("----------------------", "-----------------------------", width),
            _dual_column(
                f"PHYSICAL CORES : {snapshot.physical_cores}",
                f"LOGICAL THREADS: {snapshot.logical_threads}",
                width,
            ),
            _dual_column(
                f"MEMORY IMAGE   : {snapshot.total_memory_mb:,} MB",
                f"MIRROR RESERVE : {snapshot.total_memory_mb:,} MB",
                width,
            ),
            _dual_column(
                f"AVAILABLE RAM  : {snapshot.available_memory_mb:,} MB",
                f"SYSTEM DRIVE   : {drive_text(snapshot, free_only=True)}",
                width,
            ),
            _dual_column(f"CPU IDENTITY  : {snapshot.cpu_model}", f"GPU IDENTITY  : {snapshot.gpu_model}", width),
            _dual_column(f"HOST RUNTIME  : {snapshot.os_version}", "REFLECTION     : PRIVACY SAFE", width),
            _dual_column("RATIONALIS    : ONLINE", "COUNTERLOGIC   : ONLINE", width),
            _dual_column("AETERNUM      : ONLINE", "COUNTERFUTURE  : ONLINE", width),
            _dual_column("BELLATOR      : ONLINE", "COUNTERFORCE   : ONLINE", width),
            _dual_column(f"CHECKSUM      : {checksum}", f"CHECKSUM      : {checksum}", width),
            "",
            _rule("MIRROR RECONCILIATION LEDGER", width),
            _dual_column("PHASE 01 / MEMORY MAP", "REFLECTION 01 / MEMORY MAP", width),
            _dual_column("PHASE 02 / LOGIC STATE", "REFLECTION 02 / LOGIC STATE", width),
            _dual_column("PHASE 03 / FORECAST", "REFLECTION 03 / FORECAST", width),
            _dual_column("PHASE 04 / TACTICAL", "REFLECTION 04 / TACTICAL", width),
            _dual_column("PHASE 05 / QUORUM", "REFLECTION 05 / QUORUM", width),
            _dual_column("VECTOR A      : ALIGNED", "VECTOR B      : ALIGNED", width),
            _dual_column("CLOCK DRIFT   : +0.000", "CLOCK DRIFT   : -0.000", width),
            _dual_column("IDENTITY HASH : VERIFIED", "IDENTITY HASH : VERIFIED", width),
            _dual_column("HANDSHAKE     : ACCEPTED", "HANDSHAKE     : ACCEPTED", width),
            "",
            _rule("DUAL-CHANNEL QUORUM", width),
            _dual_column("RATIONALIS VOTE: AFFIRM", "COUNTERLOGIC   : AFFIRM", width),
            _dual_column("AETERNUM VOTE  : AFFIRM", "COUNTERFUTURE  : AFFIRM", width),
            _dual_column("BELLATOR VOTE  : AFFIRM", "COUNTERFORCE   : AFFIRM", width),
            _dual_column("ARBITER SEAL   : LOCKED", "MIRROR SEAL    : LOCKED", width),
            _dual_column("INPUT CHANNEL  : OPEN", "OUTPUT CHANNEL : OPEN", width),
            _dual_column("PRIMARY NONCE  : 7A15", "REFLECTED NONCE: 51A7", width),
            _dual_column("EVENT ORDER    : FORWARD", "EVENT ORDER    : REVERSE", width),
            _dual_column("DECISION STATE : CONSENT", "DECISION STATE : CONSENT", width),
            _dual_column("QUORUM RESULT  : COMPLETE", "QUORUM RESULT  : COMPLETE", width),
            "",
            "< PRIMARY AND COUNTERPART CHECKSUMS AGREE >".center(width),
            "< DUAL-CHANNEL IDENTITY LOCKED >".center(width),
            SUMMARY_LINES[theme_key],
            *_common_footer(theme_key, unicode),
        ]
    )
    return lines


def _ritual_frame(text: str, width: int, unicode: bool) -> str:
    left, right = ("║", "║") if unicode else ("|", "|")
    inner = max(1, width - 2)
    return left + (" " + text)[:inner].ljust(inner) + right


def _ritual_rule(width: int, unicode: bool) -> str:
    if unicode:
        return "╠" + ("═" * max(1, width - 2)) + "╣"
    return "+" + ("=" * max(1, width - 2)) + "+"


def _build_wh40k_ritual_dummy_lines(
    *,
    width: int,
    patch: str,
    unicode: bool,
    snapshot: ExtendedBootTelemetry,
) -> list[str]:
    theme_key = "wh40k"
    top = ("╔" + "═" * max(1, width - 2) + "╗") if unicode else _ritual_rule(width, False)
    bottom = ("╚" + "═" * max(1, width - 2) + "╝") if unicode else _ritual_rule(width, False)
    lines = _logo_prefix(theme_key, width)
    lines.extend(
        [
            top,
            _ritual_frame("LITANY OF AWAKENING / SANCTIFIED COGITATOR RITE", width, unicode),
            _ritual_frame(f"COGITATOR BUILD: v{SYSTEM_VERSION} / PATCH REF {patch}", width, unicode),
            _ritual_frame(AUTHOR_LINE, width, unicode),
            _ritual_rule(width, unicode),
            _ritual_frame("By seal of the Omnissiah, let dormant circuits know purpose.", width, unicode),
            _ritual_frame(
                f"MEMORY RELIQUARY ........ {snapshot.total_memory_mb:,} MB ........ SANCTIFIED",
                width,
                unicode,
            ),
            _ritual_frame(
                f"AVAILABLE MEMORY ........ {snapshot.available_memory_mb:,} MB ....... CONSECRATED",
                width,
                unicode,
            ),
            _ritual_frame(
                f"PROCESSOR CHOIR ......... {snapshot.physical_cores} CORES / {snapshot.logical_threads} THREADS .... HARMONIZED",
                width,
                unicode,
            ),
            _ritual_frame(f"PROCESSOR RELIC ......... {snapshot.cpu_model}", width, unicode),
            _ritual_frame(f"DISPLAY RELIC ........... {snapshot.gpu_model}", width, unicode),
            _ritual_frame(
                f"SYSTEM VAULT ............ {drive_text(snapshot)}",
                width,
                unicode,
            ),
            _ritual_frame(f"HOST CHRONICLE .......... {snapshot.os_version}", width, unicode),
            _ritual_frame("RATIONALIS LOGIS SHRINE ........................ BLESSED", width, unicode),
            _ritual_frame("AETERNUM CHRONICLE VAULT ....................... BLESSED", width, unicode),
            _ritual_frame("BELLATOR MUNITORUM CORE ........................ ARMED", width, unicode),
            _ritual_frame("ARBITER SANCTION SEAL .......................... ACCEPTED", width, unicode),
            _ritual_rule(width, unicode),
            _ritual_frame("FIRST CANTICLE: PURGE THE CACHE OF DOUBT.", width, unicode),
            _ritual_frame("  HEXAGRAMMATIC MEMORY WARDS ................... INSCRIBED", width, unicode),
            _ritual_frame("  NOOSPHERIC ROUTING SIGILS .................... ALIGNED", width, unicode),
            _ritual_frame("SECOND CANTICLE: GIVE VOICE TO THE PROCESSOR CHOIR.", width, unicode),
            _ritual_frame("  LOGIS CYCLES ................................. NOMINAL", width, unicode),
            _ritual_frame("  CHRONICLE CLOCK .............................. TRUE", width, unicode),
            _ritual_frame("THIRD CANTICLE: BIND THE QUORUM TO ITS SACRED TASK.", width, unicode),
            _ritual_frame("  TRIPLE-MIND CONSENSUS ........................ UNANIMOUS", width, unicode),
            _ritual_frame("  HUMAN INTERLOCK .............................. SEALED", width, unicode),
            _ritual_frame("  WAR-ROOM DATA THRONE ......................... AWAITING", width, unicode),
            _ritual_rule(width, unicode),
            _ritual_frame("THE MACHINE SPIRIT STIRS.  THE NOOSPHERE ANSWERS.", width, unicode),
            _ritual_frame(SUMMARY_LINES[theme_key], width, unicode),
            bottom,
            *_common_footer(theme_key, unicode),
        ]
    )
    return lines


def build_theme_dummy_lines(
    theme_id: str,
    *,
    width: int = DEFAULT_WIDTH,
    patch_date: str | None = None,
    unicode: bool = True,
    layout: str = "full",
    telemetry: ExtendedBootTelemetry | None = None,
    provider_status: dict[str, object] | None = None,
    record: VoteRecord | None = None,
    hints: bool = False,
    rare: bool = False,
    edition: "EditionScreen | None" = None,
) -> list[str]:
    """record puts real vote figures in the summary line, hints adds the key line, rare the theme's rare line
    (all 10.22.0), edition an anniversary edition's banner and lines (10.23.0, ui/boot/editions.py; it takes the
    rare line's place). The start-up screen passes them; previews and tests leave them out."""
    theme_key = resolve_theme_key(theme_id)
    if theme_key not in SUPPORTED_THEME_KEYS:
        raise ValueError(f"Unsupported prototype theme: {theme_id}")
    active_width = _terminal_width(width)
    patch = patch_date or _default_patch_date()
    snapshot = telemetry or capture_extended_boot_telemetry()
    builders = {
        "eva": _build_eva_dense_dummy_lines,
        "military": _build_military_post_dummy_lines,
        "arasaka": _build_arasaka_configuration_dummy_lines,
        "helldivers": _build_helldivers_basic_dummy_lines,
        "janus": _build_janus_mirror_dummy_lines,
        "wh40k": _build_wh40k_ritual_dummy_lines,
    }
    lines = builders[theme_key](width=active_width, patch=patch, unicode=unicode, snapshot=snapshot)
    lines = _add_gpu_line(theme_key, lines, snapshot, active_width, unicode)
    if record is not None:
        lines = _replace_summary(theme_key, lines, provider_status, record, active_width, unicode)
    loading_label = get_loading_style(theme_key).label
    if rare and edition is None:
        loading_index = lines.index(loading_label)
        lines[loading_index:loading_index] = [RARE_LINES[theme_key], ""]
    if provider_status is not None:
        loading_index = lines.index(loading_label)
        lines[loading_index:loading_index] = [
            *_themed_provider_lines(theme_key, provider_status, active_width, unicode, snapshot),
            "",
        ]
        lines = mark_monolith_states(lines, provider_status)
    if edition is not None:  # after the marking, so an edition's monolith lines keep their words
        loading_index = lines.index(loading_label)
        lines[loading_index:loading_index] = [*edition.lines, ""]
        if edition.banner:
            at = len(_logo_prefix(theme_key, active_width))
            lines[at:at] = _edition_banner(edition, active_width)
    if hints:
        at = len(_logo_prefix(theme_key, active_width))
        lines[at:at] = [HINT_LINE, ""]
    compact = layout == "compact" or (layout == "auto" and active_width < COMPACT_WIDTH)
    if compact:
        lines = _compact_preview_lines(theme_key, lines, active_width, unicode)
    return _fit_preview_lines(lines, active_width)


def build_eva_dummy_lines(
    *,
    width: int = DEFAULT_WIDTH,
    patch_date: str | None = None,
    unicode: bool = True,
    layout: str = "full",
) -> list[str]:
    return build_theme_dummy_lines(
        "eva",
        width=width,
        patch_date=patch_date,
        unicode=unicode,
        layout=layout,
    )


def _stdout_supports(text: str) -> bool:
    encoding = sys.stdout.encoding or "utf-8"
    try:
        text.encode(encoding)
    except UnicodeEncodeError:
        return False
    return True


def _configure_stdout() -> None:
    """Keep Windows pipes and legacy consoles from rejecting the prototype glyphs."""
    if os.name != "nt" or not hasattr(sys.stdout, "reconfigure"):
        return
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


def _ansi_color(hex_color: str) -> str:
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    return f"\x1b[38;2;{red};{green};{blue}m"


def _ansi_background(hex_color: str) -> str:
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    return f"\x1b[48;2;{red};{green};{blue}m"


def _palette(enabled: bool, theme_id: str = "eva") -> EvaPalette:
    if not enabled:
        return EvaPalette(theme_key=resolve_theme_key(theme_id))
    try:
        from colorama import just_fix_windows_console

        just_fix_windows_console()
    except Exception:
        pass
    theme_key = resolve_theme_key(theme_id)
    colors = _boot_color_values(theme_key)
    return EvaPalette(
        orange=_ansi_color(colors["primary"]),
        red=_ansi_color(colors["data"]),
        cyan=_ansi_color(colors["success"]),
        white=_ansi_color(colors["text"]),
        warning=_ansi_color(colors["warning"]),
        reset="\x1b[0m",
        logo=_ansi_color(colors["logo"]),
        background=_ansi_background("#2636b8") if theme_key == "helldivers" else "",
        theme_key=theme_key,
    )


def _clear(enabled: bool) -> None:
    if enabled:
        os.system("cls" if os.name == "nt" else "clear")


def _extended_diagnostics_lines(
    theme_key: str,
    telemetry: ExtendedBootTelemetry,
    width: int,
) -> list[str]:
    rows = [
        f"CPU MODEL       : {telemetry.cpu_model}",
        f"CPU TOPOLOGY    : {telemetry.physical_cores} PHYSICAL / {telemetry.logical_threads} LOGICAL",
        f"MEMORY          : {telemetry.available_memory_mb:,} MB AVAILABLE / {telemetry.total_memory_mb:,} MB TOTAL",
        f"DISPLAY ADAPTER : {telemetry.gpu_model}",
        *(
            [f"GRAPHICS MEMORY : {telemetry.gpu_memory_free_mb:,} MB FREE / {telemetry.gpu_memory_total_mb:,} MB TOTAL"]
            if telemetry.gpu_memory_total_mb > 0
            else []
        ),
        f"SYSTEM DRIVE    : {drive_text(telemetry, totals=True)}",
        f"OS RUNTIME      : {telemetry.os_version}",
        "PRIVACY         : USER, NETWORK AND SERIAL IDENTIFIERS SUPPRESSED",
    ]
    return [_rule(f"{THEMES[theme_key].display_name.upper()} EXTENDED DIAGNOSTICS", width), *rows, ""]


def _styled_segments(line: str, palette: EvaPalette) -> list[tuple[str, str]]:
    if not palette.reset:
        return [("", line)]
    stripped = line.strip()
    if not stripped:
        return [(palette.white, line)]
    if palette.theme_key == "wh40k":
        if stripped.startswith(("╔", "╚", "╠", "+")):
            return [(palette.orange, line)]
        if stripped.startswith(("║", "|")) and stripped.endswith(("║", "|")) and len(line) >= 2:
            left_at = line.find(stripped[0])
            right_at = line.rfind(stripped[-1])
            return [
                (palette.white, line[:left_at]),
                (palette.orange, line[left_at : left_at + 1]),
                (palette.white, line[left_at + 1 : right_at]),
                (palette.orange, line[right_at : right_at + 1]),
                (palette.white, line[right_at + 1 :]),
            ]
    if palette.theme_key == "arasaka" and stripped.startswith(("|", "+")):
        if stripped.startswith("+"):
            return [(palette.orange, line)]
        segments: list[tuple[str, str]] = []
        cursor = 0
        for match in re.finditer(r"\|", line):
            segments.append((palette.white, line[cursor : match.start()]))
            segments.append((palette.orange, "|"))
            cursor = match.end()
        segments.append((palette.white, line[cursor:]))
        return segments
    if palette.theme_key == "janus" and " || " in line:
        left, right = line.split(" || ", 1)
        return [(palette.orange, left), (palette.white, " || "), (palette.cyan, right)]
    if "UNAVAILABLE" in stripped or "FALLBACK" in stripped:
        return [(palette.warning, line)]
    if (
        "BIOS v" in stripped
        or "COMMAND BASIC" in stripped
        or "LITANY OF AWAKENING" in stripped
        or "JANUS DUAL-FRONT" in stripped
        or stripped.startswith(("-", "+", "╔", "╚", "╠"))
    ):
        return [(palette.orange, line)]
    if ("[" in stripped and "]" in stripped and "%" in stripped) or stripped.startswith(
        ("INITIALIZING", "LOAD ", "RUN")
    ):
        return [(palette.orange, line)]
    if stripped.endswith((" READY", " AWAKENED")) or stripped == "READY." or stripped in HANDOFF_LINES.values():
        return [(palette.cyan, line)]
    if stripped.startswith(("Copyright", "MAGI Consensus Array", "DATE", "SERIAL:", "Chief Architect:", "Janus ", "LAST PATCH:")):
        return [(palette.white, line)]
    for problem in MONOLITH_STATE_WORDS.values():  # an unready monolith stands out (10.21.0)
        if stripped.endswith(problem):
            split_at = line.rfind(problem)
            return [(palette.red, line[:split_at]), (palette.warning, line[split_at:])]
    for status in (
        "AUTHORIZED",
        "SANCTIFIED",
        "HARMONIZED",
        "COMPLIANT",
        "SECURED",
        "ACCEPTED",
        "COMPLETE.",
        "BLESSED",
        "VERIFIED",
        "ENABLED",
        "ALIGNED",
        "AFFIRM",
        "COMPLETE",
        "LOCKED",
        "LINKED",
        "ONLINE",
        "ARMED",
        "OK",
    ):
        if stripped.endswith(status):
            split_at = line.rfind(status)
            return [(palette.red, line[:split_at]), (palette.cyan, line[split_at:])]
    if stripped.startswith(("DEVICE", "ADDR", "NODE")):
        return [(palette.white, line)]
    if palette.theme_key in {"military", "helldivers", "wh40k"}:
        return [(palette.white, line)]
    return [(palette.red, line)]


def _write_styled_line(line: str, palette: EvaPalette, width: int | None = None) -> None:
    display_line = line.ljust(width) if palette.background and width else line
    if palette.background:
        sys.stdout.write(palette.background)
    for color, text in _styled_segments(display_line, palette):
        if color:
            sys.stdout.write(color)
        sys.stdout.write(text)
    if palette.reset:
        sys.stdout.write(palette.reset)
    sys.stdout.write("\n")
    sys.stdout.flush()


def _write_styled_inline(line: str, palette: EvaPalette) -> None:
    for color, text in _styled_segments(line, palette):
        if color:
            sys.stdout.write(color)
        sys.stdout.write(text)
    if palette.reset:
        sys.stdout.write(palette.reset)


def _console_size() -> tuple[int, int] | None:
    """The console's rows and columns when the key line can be pinned to its last row (10.23.2), else None."""
    try:
        if not sys.stdout.isatty():
            return None
        size = os.get_terminal_size(sys.stdout.fileno())
    except (AttributeError, OSError, ValueError):
        return None
    return (size.lines, size.columns) if size.lines >= PIN_MIN_ROWS else None


def _pin_hint_line(rows: int, palette: EvaPalette, width: int) -> None:
    """Keep the key line on the console's last row while the screen scrolls above it (owner, 10.23.2: "why only
    magi has the f12 and other options ... make it avaliable for all boot bios"). Every theme had the line, but as
    the first line under the logo it scrolled off the top within seconds."""
    sys.stdout.write(f"\x1b[1;{rows - 1}r\x1b7\x1b[{rows};1H")  # the screen scrolls above the last row
    _write_styled_inline(HINT_LINE[: max(1, width - 1)], palette)
    sys.stdout.write("\x1b8")
    sys.stdout.flush()


def _unpin_hint_line(rows: int) -> None:
    """Give the whole console back and blank the key line: the keys do nothing once the screen is drawn."""
    sys.stdout.write(f"\x1b7\x1b[r\x1b[{rows};1H\x1b[2K\x1b8")
    sys.stdout.flush()


def _poll_controls(controls: PreviewControls | None) -> None:
    if controls is None or os.name != "nt":
        return
    try:
        import msvcrt

        while msvcrt.kbhit():
            key = msvcrt.getwch()
            if key in {"\x00", "\xe0"}:
                code = ord(msvcrt.getwch())
                if code in {60, 83}:  # F2, or DEL as the military screen offers (10.22.0)
                    controls.extended = True
                elif code == 134:  # F12
                    controls.static = True
                continue
            if key in {"\x1b", " "}:
                controls.skip = True
    except (ImportError, OSError):
        return


def _wait_with_controls(duration: float, controls: PreviewControls | None) -> bool:
    deadline = time.monotonic() + max(0.0, duration)
    while time.monotonic() < deadline:
        _poll_controls(controls)
        if controls and (controls.skip or controls.static):
            return False
        time.sleep(min(0.02, max(0.0, deadline - time.monotonic())))
    return True


def _choreography_multiplier(theme_key: str, line: str) -> float:
    stripped = line.strip()
    if theme_key == "military":
        return 0.35
    if theme_key == "arasaka":
        return 1.45 if stripped.startswith("+") else 0.70
    if theme_key == "helldivers":
        return 1.70 if stripped.startswith(("LOAD ", "LIST", "RUN", "READY.")) else 0.85
    if theme_key == "janus":
        return 0.75
    if theme_key == "wh40k":
        return 0.25 if stripped.startswith(("╔", "╚", "╠", "+")) else 1.35
    return 1.0


def _balanced_timing(
    speed: str,
    theme_key: str,
    logo_lines: Sequence[str],
    animated_lines: Sequence[str],
    compact: bool,
) -> tuple[float, float, float, float, float]:
    """Allocate a comparable duration while preserving each theme's cadence."""
    target = TARGET_BOOT_SECONDS[speed] * (0.76 if compact else 1.0)
    char_units = 0
    line_units = 0.0
    for line in animated_lines:
        if "MEMORY CHECK:" in line:
            continue
        if theme_key == "janus" and " || " in line:
            left, right = line.split(" || ", 1)
            char_units += max(len(left.rstrip()), len(right.rstrip()))
        else:
            char_units += len(line)
        line_units += _choreography_multiplier(theme_key, line)
        if theme_key == "helldivers" and line.strip() == "READY.":
            line_units += 8.0

    logo_hold = target * 0.05
    logo_line_delay = target * 0.08 / max(1, len(logo_lines))
    loading_step_delay = target * 0.08 / 26
    memory_budget = 0.43 if any("MEMORY CHECK:" in line for line in animated_lines) else 0.0
    remaining = max(1.0, target - logo_hold - (logo_line_delay * len(logo_lines)) - (loading_step_delay * 26) - memory_budget)
    char_delay = max(0.00065, remaining * 0.78 / max(1, char_units))
    line_delay = max(0.003, remaining * 0.22 / max(1.0, line_units))
    return char_delay, line_delay, logo_line_delay, logo_hold, loading_step_delay


def _type_janus_mirror_line(
    line: str,
    char_delay: float,
    line_delay: float,
    palette: EvaPalette,
    controls: PreviewControls | None,
) -> bool:
    left, right = line.split(" || ", 1)
    steps = max(len(left.rstrip()), len(right.rstrip()))
    burst = max(1, round(MIN_RENDER_SLEEP / max(char_delay, 0.0001)))
    for position in range(0, steps + burst, burst):
        _poll_controls(controls)
        if controls and (controls.skip or controls.static):
            return False
        left_frame = left[:position].ljust(len(left))
        right_frame = right[:position]
        sys.stdout.write(
            f"\r{palette.orange}{left_frame}{palette.white} || {palette.cyan}{right_frame}{palette.reset}"
        )
        sys.stdout.flush()
        if not _wait_with_controls(max(MIN_RENDER_SLEEP, char_delay * burst), controls):
            return False
    sys.stdout.write("\n")
    sys.stdout.flush()
    return _wait_with_controls(line_delay * _choreography_multiplier("janus", line), controls)


def _type_styled_line(
    line: str,
    char_delay: float,
    line_delay: float,
    palette: EvaPalette,
    width: int | None = None,
    controls: PreviewControls | None = None,
) -> bool:
    if palette.theme_key == "janus" and " || " in line:
        return _type_janus_mirror_line(line, char_delay, line_delay, palette, controls)
    if not line:
        if palette.background and width:
            sys.stdout.write(f"{palette.background}{' ' * width}{palette.reset}\n")
            sys.stdout.flush()
        else:
            print()
        return _wait_with_controls(line_delay, controls)
    if palette.background:
        sys.stdout.write(palette.background)
    for color, text in _styled_segments(line, palette):
        if color:
            sys.stdout.write(color)
        burst_size = max(1, round(MIN_RENDER_SLEEP / char_delay))
        for offset in range(0, len(text), burst_size):
            _poll_controls(controls)
            if controls and (controls.skip or controls.static):
                return False
            burst = text[offset : offset + burst_size]
            sys.stdout.write(burst)
            sys.stdout.flush()
            if not _wait_with_controls(max(MIN_RENDER_SLEEP, char_delay * len(burst)), controls):
                return False
    if palette.background and width and len(line) < width:
        sys.stdout.write(" " * (width - len(line)))
    if palette.reset:
        sys.stdout.write(palette.reset)
    sys.stdout.write("\n")
    sys.stdout.flush()
    if palette.theme_key == "helldivers" and line.strip() == "READY.":
        for _ in range(2):
            sys.stdout.write(f"{palette.white}█{palette.reset}")
            sys.stdout.flush()
            if not _wait_with_controls(line_delay * 2.5, controls):
                return False
            sys.stdout.write("\b \b")
            sys.stdout.flush()
            if not _wait_with_controls(line_delay * 1.5, controls):
                return False
    return _wait_with_controls(
        line_delay * _choreography_multiplier(palette.theme_key, line),
        controls,
    )


def _print_lines(
    lines: Iterable[str],
    delay: float,
    color: str,
    reset: str,
    background: str = "",
    width: int | None = None,
    controls: PreviewControls | None = None,
) -> bool:
    for line in lines:
        display_line = line.ljust(width) if background and width else line
        if color or background:
            print(f"{background}{color}{display_line}{reset}")
        else:
            print(display_line)
        if delay and not _wait_with_controls(delay, controls):
            return False
    return True


def _print_styled_lines(lines: Iterable[str], palette: EvaPalette, width: int | None = None) -> None:
    for line in lines:
        _write_styled_line(line, palette, width)


def _type_styled_lines(
    lines: Iterable[str],
    char_delay: float,
    line_delay: float,
    palette: EvaPalette,
    width: int | None = None,
    controls: PreviewControls | None = None,
    memory_total_mb: int | None = None,
) -> bool:
    # POST output arrives in whole-line bursts, with a fresh cadence per run.
    rng = random.Random()
    pending = list(lines)
    offset = 0
    while offset < len(pending):
        _poll_controls(controls)
        if controls and (controls.skip or controls.static):
            return False
        batch = pending[offset:offset + rng.randint(3, 8)]
        for line in batch:
            _write_styled_line(line, palette, width)
        offset += len(batch)
        pause = rng.choice((0.5, 1.0, 2.0))
        if not _wait_with_controls(pause, controls):
            return False
    return True


def _animate_memory_count(
    total_memory_mb: int,
    palette: EvaPalette,
    controls: PreviewControls | None,
    width: int,
) -> bool:
    steps = 16
    for step in range(steps + 1):
        current = round(total_memory_mb * step / steps)
        status = "  OK" if step == steps else ""
        content = f"MEMORY CHECK: {current:>10,} MB{status}"
        line = _boxed_full(content, width) if palette.theme_key == "arasaka" else content
        sys.stdout.write("\r")
        _write_styled_inline(line, palette)
        sys.stdout.flush()
        if not _wait_with_controls(0.025, controls):
            return False
    sys.stdout.write("\n")
    return True


def render_theme_dummy(
    theme_id: str,
    *,
    speed: str = "normal",
    patch_date: str | None = None,
    width: int | None = None,
    clear: bool = True,
    color: bool = True,
    layout: str = "auto",
    reduced_motion: bool = False,
    interactive: bool = True,
    provider_status: dict[str, object] | None = None,
    provider_check: Callable[[float], dict[str, object] | None] | None = None,
    record: VoteRecord | None = None,
    hints: bool = False,
    rare: bool = False,
    edition: "EditionScreen | None" = None,
) -> dict[str, object] | None:
    """provider_check, when given, answers Msty's status within the seconds it is passed, or None while it is
    still looking. The screen starts with provider_status and takes the answer just before the first line that
    depends on it, waiting up to BOOT_PROVIDER_WAIT_SECONDS there (10.21.0).

    record, hints and rare are build_theme_dummy_lines' (10.22.0). Returns the Msty status the screen showed in
    the end, so the start-up knows whether all systems were nominal."""
    outcome: dict[str, object] = {"status": provider_status}
    _render_theme_dummy(
        theme_id, speed=speed, patch_date=patch_date, width=width, clear=clear, color=color, layout=layout,
        reduced_motion=reduced_motion, interactive=interactive, provider_status=provider_status,
        provider_check=provider_check, record=record, hints=hints, rare=rare, edition=edition, outcome=outcome,
    )
    status = outcome["status"]
    return status if isinstance(status, dict) else None


def _render_theme_dummy(
    theme_id: str,
    *,
    speed: str,
    patch_date: str | None,
    width: int | None,
    clear: bool,
    color: bool,
    layout: str,
    reduced_motion: bool,
    interactive: bool,
    provider_status: dict[str, object] | None,
    provider_check: Callable[[float], dict[str, object] | None] | None,
    record: VoteRecord | None,
    hints: bool,
    rare: bool,
    edition: "EditionScreen | None",
    outcome: dict[str, object],
) -> None:
    _configure_stdout()
    theme_key = resolve_theme_key(theme_id)
    active_width = _terminal_width(width)
    palette = _palette(color, theme_key)
    unicode = _stdout_supports("■□")
    telemetry = capture_extended_boot_telemetry()
    if provider_check is not None and provider_status is None:
        provider_status = {"status": "unknown"}

    def build(status: dict[str, object] | None) -> list[str]:
        return build_theme_dummy_lines(
            theme_key,
            width=active_width,
            patch_date=patch_date,
            unicode=unicode,
            layout=layout,
            telemetry=telemetry,
            provider_status=status,
            record=record,
            hints=hints,
            rare=rare,
            edition=edition,
        )

    static_lines = build(provider_status)
    logo_prefix = _logo_prefix(theme_key, active_width)
    logo_lines = logo_prefix[:-1]
    loading_label = get_loading_style(theme_key).label
    controls = PreviewControls() if interactive else None
    body_start = len(logo_lines) + 1
    body = static_lines[body_start:]
    loading_index = body.index(loading_label)
    animated_lines = [*body[: loading_index + 1], *body[loading_index + 2 :]]
    compact = layout == "compact" or (layout == "auto" and active_width < COMPACT_WIDTH)
    char_delay, line_delay, logo_line_delay, logo_hold, loading_step_delay = _balanced_timing(
        speed,
        theme_key,
        logo_lines,
        animated_lines,
        compact,
    )
    # The first line that changes with Msty's answer: the screen is typed up to there before the answer is taken.
    live_from = loading_index + 1
    if provider_check is not None:
        probe = build(OFFLINE_PROBE_STATUS)[body_start:]
        live_from = next(
            (index for index, (line, other) in enumerate(zip(body, probe)) if line != other),
            live_from,
        )
        live_from = min(live_from, loading_index + 1)

    def take_status(timeout: float, final: bool) -> None:
        nonlocal static_lines, body, provider_check, loading_index
        if provider_check is None:
            return
        status = provider_check(timeout)
        if status is None and not final:
            return
        provider_check = None
        if status is not None:
            outcome["status"] = status
            lines = build(status)
            typed = body_start + live_from
            # The answer changes words and may add a memory warning, but never a line already on the screen.
            if len(lines) == len(static_lines) or lines[:typed] == static_lines[:typed]:
                static_lines = lines
                body = static_lines[body_start:]
                loading_index = body.index(loading_label)

    def wait_for_status() -> None:
        deadline = time.monotonic() + BOOT_PROVIDER_WAIT_SECONDS
        while provider_check is not None and time.monotonic() < deadline:
            take_status(0.1, final=False)
            _poll_controls(controls)
            if controls and (controls.skip or controls.static):
                break
        take_status(0.0, final=True)

    pinned: list[int] = []

    def release() -> None:
        if pinned:
            _unpin_hint_line(pinned.pop())

    def finish_immediately() -> None:
        release()
        take_status(0.0, final=True)
        _clear(clear)
        _print_styled_lines(static_lines, palette, active_width)
        if controls and controls.extended:
            _print_styled_lines(
                _extended_diagnostics_lines(theme_key, telemetry, active_width),
                palette,
                active_width,
            )

    if reduced_motion:
        finish_immediately()
        return

    _clear(clear)
    logo_complete = _print_lines(
        logo_lines,
        0.0,
        palette.logo,
        palette.reset,
        palette.background,
        active_width,
        controls,
    )
    if not logo_complete or not _wait_with_controls(random.choice((0.5, 1.0, 2.0)), controls):
        finish_immediately()
        return
    _clear(clear)
    size = _console_size() if hints and interactive and clear and palette.reset else None
    first = 0
    if size is not None:
        pinned.append(size[0])
        _pin_hint_line(size[0], palette, min(active_width, size[1]))
        if body[:2] == [HINT_LINE, ""]:
            first = 2  # the key line is on the last row, so it is not typed again at the top
    try:
        if not _type_styled_lines(
            body[first:live_from],
            char_delay,
            line_delay,
            palette,
            active_width,
            controls,
            telemetry.total_memory_mb if theme_key in {"military", "arasaka"} else None,
        ):
            finish_immediately()
            return
        wait_for_status()
        if not _type_styled_lines(
            body[max(first, live_from) : loading_index + 1],
            char_delay,
            line_delay,
            palette,
            active_width,
            controls,
        ):
            finish_immediately()
            return

        extended_rendered = False
        if controls and controls.extended:
            if not _type_styled_lines(
                _extended_diagnostics_lines(theme_key, telemetry, active_width),
                char_delay * 0.6,
                line_delay,
                palette,
                active_width,
                controls,
            ):
                finish_immediately()
                return
            extended_rendered = True

        for percent in range(0, 101, 4):
            _poll_controls(controls)
            if controls and (controls.skip or controls.static):
                finish_immediately()
                return
            bar = format_theme_loading_bar(theme_key, percent, unicode=unicode)
            display_bar = bar.ljust(active_width) if palette.background else bar
            if palette.orange or palette.background:
                sys.stdout.write(f"\r{palette.background}{palette.orange}{display_bar}{palette.reset}")
            else:
                sys.stdout.write(f"\r{bar}")
            sys.stdout.flush()
            if not _wait_with_controls(loading_step_delay, controls):
                finish_immediately()
                return
        print()
        if controls and controls.extended and not extended_rendered:
            if not _type_styled_lines(
                _extended_diagnostics_lines(theme_key, telemetry, active_width),
                char_delay * 0.6,
                line_delay,
                palette,
                active_width,
                controls,
            ):
                finish_immediately()
                return
        if not _type_styled_lines(
            body[loading_index + 2 :],
            char_delay,
            line_delay,
            palette,
            active_width,
            controls,
        ):
            finish_immediately()
    finally:
        release()


def render_eva_dummy(
    *,
    speed: str = "normal",
    patch_date: str | None = None,
    width: int | None = None,
    clear: bool = True,
    color: bool = True,
) -> None:
    render_theme_dummy(
        "eva",
        speed=speed,
        patch_date=patch_date,
        width=width,
        clear=clear,
        color=color,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Isolated interchangeable themed boot-layout prototypes.")
    parser.add_argument(
        "--theme",
        choices=tuple(key.upper() for key in SUPPORTED_THEME_KEYS),
        default="EVA",
        type=str.upper,
        help="Theme preview to render (default: EVA).",
    )
    parser.add_argument(
        "--static",
        action="store_true",
        help="Print the completed color frame immediately; omit this flag for the animated BIOS sequence.",
    )
    parser.add_argument("--speed", choices=tuple(SPEEDS), default="normal")
    parser.add_argument(
        "--layout",
        choices=("auto", "full", "compact"),
        default="auto",
        help="Responsive layout mode; auto uses compact mode below 96 columns.",
    )
    parser.add_argument("--patch-date", default=None, help="Override LAST PATCH (YYYY-MM-DD).")
    parser.add_argument("--width", type=int, default=None, help="Preview width; minimum 64 columns.")
    parser.add_argument("--no-clear", action="store_true", help="Do not clear the terminal between stages.")
    parser.add_argument("--no-color", action="store_true", help="Disable terminal theme colors.")
    parser.add_argument(
        "--reduced-motion",
        action="store_true",
        help="Render the complete themed screen immediately without animation.",
    )
    parser.add_argument(
        "--no-controls",
        action="store_true",
        help="Disable ESC/Space skip, F2 extended diagnostics and F12 static-view controls.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _configure_stdout()
    args = _parser().parse_args(argv)
    theme_key = resolve_theme_key(args.theme)
    width = _terminal_width(args.width)
    unicode = _stdout_supports("■□")
    if args.static:
        telemetry = capture_extended_boot_telemetry()
        palette = _palette(not args.no_color, theme_key)
        _print_styled_lines(
            build_theme_dummy_lines(
                theme_key,
                width=width,
                patch_date=args.patch_date,
                unicode=unicode,
                layout=args.layout,
                telemetry=telemetry,
            ),
            palette,
            width,
        )
        return 0
    render_theme_dummy(
        theme_key,
        speed=args.speed,
        patch_date=args.patch_date,
        width=width,
        clear=not args.no_clear,
        color=not args.no_color,
        layout=args.layout,
        reduced_motion=args.reduced_motion,
        interactive=not args.no_controls,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
