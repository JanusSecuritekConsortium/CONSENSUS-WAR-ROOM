from __future__ import annotations

import argparse
import random
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.nodes import DEFAULT_NODES, apply_node_overrides
from config.runtime import RuntimeConfig, load_runtime_config
from core.health import print_health_report, run_health_check
from core.paths import CONFIG_PATH
from integrations.msty.api import health_check
from tools.check_dependencies import build_dependency_report, print_human_report
from ui.animations.bios_boot import render_bios_boot_console
from ui.themes.catalog import get_gui_theme_options, pick_random_gui_theme, resolve_theme_key


THEME_VALIDATION_TESTS = [
    "tests/test_theme_safe_ui_scaling.py",
    "tests/test_theme_header_rendering.py",
    "tests/test_header_telemetry_no_overlap_health_badge.py",
    "tests/test_top_header_telemetry_layout.py",
    "tests/test_status_panel_cleanup.py",
    "tests/test_submit_button_visible_all_themes.py",
    "tests/test_no_scrambled_ascii_logos.py",
    "tests/test_no_placeholder_logos.py",
    "tests/test_wh40k_logo_full_visibility.py",
    "tests/test_logo_registry.py",
]


def resolve_startup_theme(
    startup_theme: str | None,
    *,
    seed: int | None = None,
    today: date | None = None,
    surprise_dates: dict | None = None,
) -> str:
    """A RANDOM start-up draws a theme, except on a surprise date, which picks its own (10.22.0); its edition is
    shown by the start-up screen (ui/boot/editions.py, 10.23.0)."""
    from ui.boot.editions import surprise_for

    configured = str(startup_theme or "RANDOM").strip()
    available = [theme.key for theme in get_gui_theme_options()]
    if configured.upper() == "RANDOM":
        surprise = surprise_for(today or date.today(), surprise_dates)
        if surprise is not None and surprise.theme in available:
            return surprise.theme
        return pick_random_gui_theme(random.Random(seed))
    resolved = resolve_theme_key(configured)
    if resolved not in available:
        raise ValueError(f"Unknown startup theme: {startup_theme}")
    return resolved


# How long each address of a provider on this PC gets to answer before the boot check counts it as closed.
BOOT_PROBE_TIMEOUT_SECONDS = 0.3
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def numeric_local_url(url: str | None) -> str:
    """The address with "localhost" written as 127.0.0.1; any other address as it is."""
    import re

    return re.sub(r"^(\w+://)localhost(?=[:/]|$)", r"\g<1>127.0.0.1", str(url or ""), flags=re.IGNORECASE)


def local_port_open(base_url: str, timeout: float = BOOT_PROBE_TIMEOUT_SECONDS) -> bool | None:
    """Whether something listens at a provider address on this PC; None for an address elsewhere."""
    import socket
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(base_url)
        host = (parts.hostname or "").lower()
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        return None
    if host not in LOCAL_HOSTS:
        return None
    for address in (("127.0.0.1", "::1") if host == "localhost" else (host,)):
        try:
            with socket.create_connection((address, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


class BootProviderCheck:
    """Msty's status, looked up in the background while the identity check and the boot screen run, so the boot
    screen shows it instead of "unresolved" (10.21.0). When nothing answers at any provider address on this PC,
    it says offline at once instead of waiting out the full check's retries."""

    def __init__(self, config: RuntimeConfig, nodes: dict[str, Any]) -> None:
        import threading

        self._result: dict[str, Any] | None = None
        self._done = threading.Event()
        threading.Thread(target=self._run, args=(config, nodes), name="boot-provider-check", daemon=True).start()

    def _run(self, config: RuntimeConfig, nodes: dict[str, Any]) -> None:
        try:
            self._result = self.check(config, nodes)
        except Exception:
            self._result = None
        finally:
            self._done.set()

    @staticmethod
    def check(config: RuntimeConfig, nodes: dict[str, Any]) -> dict[str, Any]:
        import dataclasses

        from integrations.msty import api

        if config.backend != "mock":
            # Windows tries "localhost" over IPv6 first and loses about 2 seconds a request before Msty's
            # llama.cpp server, which listens on IPv4, answers. The boot check asks by number instead.
            config = dataclasses.replace(
                config,
                msty_base_url=numeric_local_url(config.msty_base_url),
                msty_llama_cpp_base_url=numeric_local_url(config.msty_llama_cpp_base_url or api.MSTY_LLAMA_CPP_SERVICE),
                ollama_base_url=numeric_local_url(config.ollama_base_url),
            )
            urls = list(dict.fromkeys(
                str(candidate["base_url"])
                for candidate in api.resolve_provider(config).get("candidate_priority", [])
                if candidate.get("base_url")
            ))
            if urls and all(local_port_open(url) is False for url in urls):
                return {
                    "status": "offline",
                    "active_backend": config.backend,
                    "model_status": {agent_id: "offline" for agent_id in api.required_model_map(nodes, config)},
                    "mock_fallback_enabled": config.mock_fallback_enabled,
                }
        from integrations.msty.runtime import MstyRuntime

        health = MstyRuntime(config).health_check()
        if config.backend != "mock":
            memory = BootProviderCheck.memory_need(health, config.msty_base_url, config)
            if memory:
                health["boot_memory"] = memory
        return health

    @staticmethod
    def memory_need(health: dict[str, Any], local_ai_url: str | None = None, config: Any = None) -> dict[str, Any] | None:
        """What the biggest voter's model needs, by the vote's own rule (runtime._make_room_for: the model file
        plus MEMORY_HEADROOM_BYTES), and what the models Msty holds now would give back, in MB (10.22.0). The
        boot screen weighs it against the PC's free memory and warns before a vote that could not load.

        The voters are measured as the phone's memory check measures them (proposal 54, owner: "The first six",
        11 Dec 2026): the three voters only, not ARBITER, which a vote does not load; not a voter on an online
        model; and each voter by its smallest allowed model, since a vote moves to a backup when the main one does
        not fit. Before, the biggest "required" model counted, so the warning could show wrongly or miss.

        The vote unloads the voters' server's other models and, when memory is short, Msty Local AI's (AURELIUS's
        assistant), so both count as memory it gets back."""
        from integrations.mcp import tribunal_job
        from integrations.msty import api

        provider = health.get("provider", health) if isinstance(health, dict) else {}
        if not isinstance(provider, dict) or not provider.get("base_url"):
            return None  # Msty did not answer: nothing to measure
        try:
            # The address the health check reached, which may be a fallback (Codex review 2026-12-11).
            voters, sizes, base_url = tribunal_job.voter_models(config=config, base_url=str(provider["base_url"]))
            largest = tribunal_job.smallest_need(voters)
            if largest is None:
                return None
            agent, size = largest
            resident = sum(sizes.get(model, 0) for model in api.loaded_models(str(base_url)))
        except Exception:
            return None
        resident += BootProviderCheck._local_ai_resident(local_ai_url, str(base_url))
        return {
            "agent": str(agent),
            "needed_mb": (size + api.MEMORY_HEADROOM_BYTES) // 2**20,
            "resident_mb": resident // 2**20,
        }

    @staticmethod
    def _local_ai_resident(local_ai_url: str | None, voters_url: str) -> int:
        """Bytes of the models Msty Local AI holds, when it is a different server from the voters' one."""
        from urllib.parse import urlparse

        from core.llm import backends

        try:
            if not local_ai_url or urlparse(local_ai_url).port == urlparse(voters_url).port:
                return 0
            response = backends.requests.get(f"{local_ai_url.rstrip('/')}/api/ps", timeout=2)
            response.raise_for_status()
            return sum(int(model.get("size") or 0) for model in response.json().get("models", [])
                       if isinstance(model, dict))
        except Exception:
            return 0

    def wait(self, timeout: float) -> dict[str, Any] | None:
        """The status, waiting up to timeout seconds for it; None while the check is still running."""
        self._done.wait(max(0.0, timeout))
        return self._result if self._done.is_set() else None


def run_boot(
    *,
    safe: bool = False,
    seed: int | None = None,
    config_path: Path = CONFIG_PATH,
    launch_gui: Callable[..., Any] | None = None,
    render_bios: Callable[..., Any] | None = None,
    hide_console: Callable[[], Any] | None = None,
    unlock: Callable[[], Any] | None = None,
    start_provider_check: Callable[..., Any] | None = None,
) -> int:
    dependencies = build_dependency_report()
    print_human_report(dependencies)
    if dependencies["missing_required"]:
        return 1

    config_error = False
    try:
        config = load_runtime_config(config_path)
        theme_key = resolve_startup_theme(config.startup_theme, seed=seed)
        nodes = apply_node_overrides(DEFAULT_NODES, config.node_overrides)
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        if safe:
            print("CONFIGURATION: FAILED; correct the local configuration and retry")
            return 1
        config = RuntimeConfig(startup_theme="MILITARY")
        config_error = True
        theme_key = "military"
        nodes = dict(DEFAULT_NODES)
    config.theme = theme_key
    print(f"SELECTED THEME: {theme_key.upper()}")
    print("DIRECTORATE: configuration loaded" if not config_error else "DIRECTORATE: configuration failed; GUI retry available")
    print("DIRECTORATE: provider check pending in desktop worker")

    if safe:
        print("SAFE MODE: diagnostics only")
        report = run_health_check(config_path, config_override=config)
        print_health_report(report, verbose=True)
        return 0 if report["status"] != "fail" else 1

    # Msty's status is looked up from now on, while the identity check and the boot screen run, so the boot
    # screen can show it (10.21.0). Stand-in boot screens (the tests) get no check unless they bring one.
    provider_check = None
    if not config_error:
        if start_provider_check is None and render_bios is None:
            start_provider_check = BootProviderCheck
        if start_provider_check is not None:
            provider_check = start_provider_check(config, nodes).wait

    # Identity check, before anything of the War Room is shown. With no operator
    # profiles the lock is off and this passes straight through.
    if unlock is None:
        from core.identity.gate import unlock_console as unlock
    allowed, _operator = unlock()
    if not allowed:
        return 1

    # Preserve the themed animation on ordinary executable launches. The boot screen shows Msty's status when
    # the check above answers in time; the War Room checks again after the desktop mounts.
    # Configuration failures go straight to the recovery interface.
    if not config_error:
        renderer = render_bios or render_bios_boot_console
        renderer(theme_id=theme_key, speed="random", seed=seed,
                 provider_status={"status": "unknown", "active_backend": config.backend},
                 provider_check=provider_check)
        # Enter was pressed: the boot window goes away now, not once the War Room has finished mounting.
        # It is only hidden when CONSENSUS opened it, never a terminal the owner started it from.
        if hide_console is None:
            from ui.console_window import hide_boot_console as hide_console
        hide_console()
    if launch_gui is None:
        from ui.flet_app import run_flet_gui

        launch_gui = run_flet_gui
    kwargs: dict[str, Any] = {"compact_header": True, "window_mode": "maximized"}
    if config_error:
        kwargs.update(startup_config_error=True, startup_config_path=config_path)
    launch_gui(theme_key, config, nodes, **kwargs)
    return 0


def _run_command(args: list[str]) -> int:
    completed = subprocess.run(args, cwd=ROOT)
    return int(completed.returncode)


def run_release_validation() -> int:
    commands = [
        [sys.executable, str(ROOT / "tools" / "run_tests.py"), "--fast", "--timeout", "480"],
        [sys.executable, str(ROOT / "tools" / "compile_active_tree.py")],
        [sys.executable, str(ROOT / "tools" / "export_theme_gallery.py"), "--timeout", "90"],
    ]
    for command in commands:
        if sys.platform != "win32" and "export_theme_gallery.py" in command[1]:
            print("INCOMPLETE: automated theme screenshots require Windows. "
                  "Tests and compilation passed; manually validate the Linux desktop. "
                  "See docs/LINUX_MIGRATION.md.")
            return 2
        print(f"VALIDATE: {' '.join(command)}")
        code = _run_command(command)
        if code != 0:
            return code
    return 0


def run_theme_validation() -> int:
    for relative in THEME_VALIDATION_TESTS:
        command = [sys.executable, str(ROOT / relative)]
        print(f"THEME VALIDATE: {' '.join(command)}")
        code = _run_command(command)
        if code != 0:
            return code
    return 0


def run_self_test() -> int:
    from core.simulation.scenarios import create_scenario
    from ui.assets.registry import validate_graphic_registry
    from ui.assets.brand import validate_brand_assets
    from ui.assets.app_icon import validate_app_icon_assets
    from ui.animations.bios_boot import _theme_boot_logo_text, capture_boot_hardware_snapshot
    from ui.components.header import logo_runtime_diagnostics
    from voice.voice_profiles import get_voice_profile

    from config.names import ARBITER
    from config.nodes import DEFAULT_NODES
    from core.prompting.assembler import load_monolith_profile, assemble_monolith_prompt

    try:
        for agent_id in (*DEFAULT_NODES, ARBITER):
            load_monolith_profile(agent_id)
        for node in DEFAULT_NODES.values():
            assemble_monolith_prompt(node, "Runtime self-test proposal", {})
    except Exception as exc:
        print(f"PROMPT SUBSYSTEM: ERROR ({exc})")
        return 1
    print("PROMPT SUBSYSTEM: READY")

    failures = validate_graphic_registry() + validate_brand_assets()
    if validate_app_icon_assets()["status"] != "READY":
        failures.append("Desktop A3 icon is unavailable")
    if failures:
        print(f"ASSET SUBSYSTEM: ERROR ({'; '.join(failures)})")
        return 1
    profile = get_voice_profile("ARBITER_GLADOS")
    print(f"VOICE SUBSYSTEM: READY ({profile.name})")
    scenario = create_scenario(
        proposal_id=None,
        title="Runtime self-test",
        description="Deterministic scaffold validation only.",
        scenario_type="strategic_forecast",
        assumptions={"scope": "self-test only"},
        actors=["OPERATOR"],
        triggers=["SELF_TEST"],
        timeline_horizon="self-test",
        branch_depth=1,
        confidence_model="deterministic",
    )
    if not scenario.generated_branches:
        print("SIMULATION SUBSYSTEM: ERROR (initial branch missing)")
        return 1
    boot_logo = _theme_boot_logo_text("military")
    boot_lines = boot_logo.splitlines()
    boot_dimensions = (max((len(line) for line in boot_lines), default=0), len(boot_lines))
    if boot_dimensions != (38, 28):
        print(f"BOOT LOGO SUBSYSTEM: ERROR (expected EXALT 38x28, received {boot_dimensions[0]}x{boot_dimensions[1]})")
        return 1
    gui_logo = logo_runtime_diagnostics("military", header_width=1920)
    gui_contract = (
        gui_logo["renderer_mode"],
        int(gui_logo["logo_region_width"]),
        int(gui_logo["logo_region_height"]),
    )
    if gui_contract != ("supersampled_square", 162, 162):
        print(f"GUI LOGO SUBSYSTEM: ERROR (received {gui_contract!r})")
        return 1
    hardware = capture_boot_hardware_snapshot()
    if (
        hardware.total_memory_mb < 1
        or hardware.physical_cores < 1
        or hardware.logical_threads < hardware.physical_cores
    ):
        print(f"HARDWARE SUBSYSTEM: ERROR (received {hardware!r})")
        return 1
    print(f"SIMULATION SUBSYSTEM: READY ({scenario.generated_branches[0].branch_id})")
    print("ASSET SUBSYSTEM: READY")
    print(
        "HARDWARE SUBSYSTEM: READY "
        f"({hardware.total_memory_mb:,} MB RAM / "
        f"{hardware.physical_cores} physical cores / "
        f"{hardware.logical_threads} logical threads)"
    )
    print("BOOT LOGO SUBSYSTEM: READY (military 38x28)")
    print("GUI LOGO SUBSYSTEM: READY (military supersampled_square 162x162)")
    print("BRANDING SUBSYSTEM: READY (C2 corporate / A3 desktop)")
    return 0


def run_telemetry_layout_debug() -> int:
    from ui.components.header import logo_runtime_diagnostics
    from ui.components.telemetry_widgets import build_themed_telemetry, telemetry_control_signature
    from ui.themes.catalog import THEMES

    telemetry = {
        "status": "DEBUG",
        "latest": {
            "cpu": {"percent": 38.0},
            "ram": {"percent": 76.0},
            "disk": {"percent": 78.0},
            "gpu": {"status": "ready", "usage_percent": 33.0, "vram_percent": 35.0, "temperature_c": None},
            "cpu_package_temp_c": None,
            "gpu_core_temp_c": None,
            "thermal": {
                "cpu_package_temp_c": None,
                "gpu_core_temp_c": None,
                "gpu_hotspot_temp_c": None,
                "vram_temp_c": None,
                "storage_temp_c": None,
                "sensor_age_seconds": None,
                "thermal_state": "UNKNOWN",
            },
        },
        "history": {
            "cpu": [25.0, 31.0, 38.0],
            "ram": [68.0, 72.0, 76.0],
            "gpu": [21.0, 29.0, 33.0],
            "cpu_temp": [],
            "gpu_temp": [],
        },
    }
    for theme_key in ("janus", "arasaka", "eva", "wh40k", "helldivers", "military"):
        theme = THEMES[theme_key]
        control = build_themed_telemetry(theme_key, telemetry, None, theme)
        logo = logo_runtime_diagnostics(theme, header_width=1920)
        thermal = control.data.get("temperatures", {}) if isinstance(control.data, dict) else {}
        print(f"theme={theme_key}")
        print(f"telemetry_layout_id={control.data.get('telemetry_layout_id') if isinstance(control.data, dict) else 'unknown'}")
        print(f"control_signature={telemetry_control_signature(control)}")
        print(f"logo={logo}")
        print(f"cpu_temperature={thermal.get('cpu')}")
        print(f"cpu_temperature_source={thermal.get('cpu_source')}")
        print(f"gpu_temperature={thermal.get('gpu')}")
        print(f"gpu_temperature_source={thermal.get('gpu_source')}")
        print(f"gpu_hotspot_temperature={thermal.get('gpu_hotspot')}")
        print(f"vram_temperature={thermal.get('vram')}")
        print(f"storage_temperature={thermal.get('storage')}")
        print(f"sensor_age_seconds={thermal.get('sensor_age_seconds')}")
        print(f"thermal_state={thermal.get('thermal_state')}")
    return 0


def main() -> int:
    from ui.console_window import relaunch_in_classic_console

    if relaunch_in_classic_console():  # a taskbar or double-click start that landed in Windows Terminal
        return 0
    parser = argparse.ArgumentParser(description="Boot CONSENSUS War Room.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--safe", action="store_true", help="Run diagnostics without starting the GUI.")
    mode.add_argument("--validate", action="store_true", help="Run release validation: fast tests, active compile, and theme screenshots.")
    mode.add_argument("--test-theme", action="store_true", help="Run targeted theme/layout validation only.")
    mode.add_argument("--self-test", action="store_true", help="Validate packaged assets, voice config, and simulation scaffold.")
    mode.add_argument("--users", action="store_true", help="Manage operator profiles and PINs, then exit.")
    mode.add_argument("--telemetry-layout-debug", action="store_true", help="Print themed telemetry and logo layout diagnostics without starting the GUI.")
    parser.add_argument("--seed", type=int, default=None, help="Optional deterministic startup theme seed.")
    args = parser.parse_args()
    if args.self_test:
        return run_self_test()
    if args.users:
        from tools.users import run_menu

        return run_menu()
    if args.telemetry_layout_debug:
        return run_telemetry_layout_debug()
    if args.validate:
        return run_release_validation()
    if args.test_theme:
        return run_theme_validation()
    return run_boot(safe=args.safe, seed=args.seed)


if __name__ == "__main__":
    raise SystemExit(main())
