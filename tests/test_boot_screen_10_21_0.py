"""10.21.0: the boot screen names Windows 11, shows the whole processor model and the drive CONSENSUS runs from,
and shows Msty's real status, looked up while the screen is drawn."""

from __future__ import annotations

import socket
import sys
import types
from collections import namedtuple
from pathlib import Path

import pytest

import tools.boot as boot
import tools.eva_boot_dummy as dummy
from config.runtime import RuntimeConfig

AGENTS = ("RATIONALIS", "AETERNUM", "BELLATOR", "ARBITER")
OFFLINE = {"status": "offline", "model_status": {agent: "offline" for agent in AGENTS}}
TELEMETRY = dummy.ExtendedBootTelemetry(
    total_memory_mb=32_000,
    physical_cores=8,
    logical_threads=16,
    available_memory_mb=16_000,
    cpu_model="Intel Core i7-11700K",
    gpu_model="Test Display Adapter",
    os_version="Windows 11 (AMD64)",
    system_drive_total_gib=1863.0,
    system_drive_free_gib=412.6,
    system_drive_label="E:",
)


def lines_for(theme: str, status: dict | None) -> list[str]:
    return dummy.build_theme_dummy_lines(theme, width=100, telemetry=TELEMETRY, provider_status=status)


@pytest.mark.parametrize(
    ("raw", "short"),
    [
        ("11th Gen Intel(R) Core(TM) i7-11700K", "Intel Core i7-11700K"),
        ("Intel(R) Core(TM) i7-8700K CPU @ 3.70GHz", "Intel Core i7-8700K"),
        ("AMD Ryzen 9 7950X 16-Core Processor", "AMD Ryzen 9 7950X 16-Core"),
        ("Apple M2", "Apple M2"),
    ],
)
def test_processor_names_lose_trade_marks_and_filler(raw: str, short: str) -> None:
    assert dummy.short_cpu_name(raw) == short
    assert len(dummy.short_cpu_name("11th Gen Intel(R) Core(TM) i7-11700K")) <= 24  # the narrowest column


@pytest.mark.parametrize(("build", "name"), [(22631, "Windows 11"), (22000, "Windows 11"), (19045, "Windows 10")])
def test_windows_11_is_told_apart_by_its_build_number(monkeypatch, build: int, name: str) -> None:
    monkeypatch.setattr(dummy.platform, "system", lambda: "Windows")
    monkeypatch.setattr(dummy.platform, "release", lambda: "10")
    monkeypatch.setattr(dummy.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(sys, "getwindowsversion", lambda: types.SimpleNamespace(build=build), raising=False)
    assert dummy.os_label() == f"{name} (AMD64)"


def test_other_systems_keep_their_own_release(monkeypatch) -> None:
    monkeypatch.setattr(dummy.platform, "system", lambda: "Linux")
    monkeypatch.setattr(dummy.platform, "release", lambda: "6.8.0")
    monkeypatch.setattr(dummy.platform, "machine", lambda: "x86_64")
    assert dummy.os_label() == "Linux 6.8.0 (x86_64)"


def test_the_drive_measured_is_the_one_consensus_runs_from(monkeypatch, tmp_path: Path) -> None:
    import core.paths

    measured: list[Path] = []
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(core.paths, "PORTABLE_DRIVE", tmp_path)
    monkeypatch.setattr(dummy.shutil, "disk_usage", lambda path: measured.append(Path(path)) or usage(2**40, 0, 2**39))
    telemetry = dummy.capture_extended_boot_telemetry()
    assert measured and str(measured[0]).startswith(str(tmp_path).rstrip("\\/"))
    assert telemetry.system_drive_total_gib == 1024.0
    assert telemetry.system_drive_label == Path(f"{tmp_path}\\").drive


def test_drive_lines_lead_with_the_letter() -> None:
    assert dummy.drive_text(TELEMETRY) == "E: 412.6/1863.0 GiB FREE"
    assert dummy.drive_text(TELEMETRY, free_only=True) == "E: 412.6 GiB FREE"
    assert dummy.drive_text(TELEMETRY, totals=True) == "E: 412.6 GiB FREE / 1863.0 GiB TOTAL"
    unlabelled = dummy.ExtendedBootTelemetry(total_memory_mb=1, physical_cores=1, logical_threads=1,
                                             system_drive_total_gib=2.0, system_drive_free_gib=1.0)
    assert dummy.drive_text(unlabelled) == "1.0/2.0 GiB FREE"
    for theme in dummy.SUPPORTED_THEME_KEYS:
        assert any("E: 412.6" in line for line in lines_for(theme, None)), theme


def test_unknown_status_leaves_every_monolith_line_alone() -> None:
    for theme in dummy.SUPPORTED_THEME_KEYS:
        unknown = lines_for(theme, {"status": "unknown"})
        assert dummy.mark_monolith_states(unknown, {"status": "unknown"}) == unknown
        assert dummy.mark_monolith_states(unknown, {"status": "ready", "model_status": {a: "ready" for a in AGENTS}}) == unknown


@pytest.mark.parametrize("theme", ["military", "eva", "arasaka", "wh40k", "janus"])
def test_offline_monoliths_say_so_in_every_theme_with_monolith_lines(theme: str) -> None:
    unknown, offline = lines_for(theme, {"status": "unknown"}), lines_for(theme, OFFLINE)
    assert len(unknown) == len(offline)
    changed = [(old, new) for old, new in zip(unknown, offline) if old != new and "PROVIDER" not in old]
    for agent in AGENTS:
        assert any(agent in new and "OFFLINE" in new for _old, new in changed), (theme, agent)
    for old, new in changed:
        assert "…" not in new, new  # nothing pushed past the screen's edge
        if theme != "military":  # framed and column themes keep every border in place
            assert len(old) == len(new), (old, new)


def test_one_missing_model_marks_only_its_monolith() -> None:
    status = {"provider": {"status": "degraded", "model_status": {"RATIONALIS": "ready", "AETERNUM": "missing",
                                                                   "BELLATOR": "ready", "ARBITER": "remapped"}}}
    lines = lines_for("military", status)
    assert "AETERNUM FORECAST ARRAY .............. MISSING" in lines
    assert "ARBITER QUORUM CONTROLLER ............ STAND-IN" in lines
    assert "RATIONALIS LOGIC MATRIX .............. OK" in lines
    assert "NVME PORT1: ARBITER AUDIT ARCHIVE" in lines  # a name without an all-clear word is left alone


def test_helldivers_only_changes_its_squad_and_provider_lines() -> None:
    changed = [new for old, new in zip(lines_for("helldivers", {"status": "unknown"}), lines_for("helldivers", OFFLINE))
               if old != new]
    # 10.22.0 added the squad list, whose monoliths are marked like the other themes'.
    assert [line.split()[0] for line in changed[:4]] == ["RATIONALIS", "AETERNUM", "BELLATOR", "ARBITER"]
    assert all(line.endswith(" OFFLINE") for line in changed[:4])
    assert changed[4:] == ['VERIFY "DEMOCRACY RUNTIME": [ERROR] MSTY PROVIDER OFFLINE']


def test_swapped_words_keep_columns() -> None:
    assert dummy._swap_word("NODE      ONLINE", 10, 16, "OFFLINE") == "NODE     OFFLINE"
    assert dummy._swap_word("|A : ARMED     |", 5, 10, "OFFLINE") == "|A : OFFLINE   |"
    assert dummy._swap_word("|A : COMPLIANT |", 5, 14, "OFFLINE") == "|A : OFFLINE   |"
    assert dummy._swap_word("X .... OK", 7, 9, "OFFLINE") == "X .... OFFLINE"


def test_unready_words_get_the_warning_colour() -> None:
    palette = dummy.EvaPalette(red="R", warning="W", cyan="C", white="H", orange="O", reset="0", theme_key="military")
    assert dummy._styled_segments("BELLATOR TACTICAL GRID ... OFFLINE", palette) == [
        ("R", "BELLATOR TACTICAL GRID ... "), ("W", "OFFLINE")]


@pytest.fixture
def quick_screen(monkeypatch):
    monkeypatch.setattr(dummy, "_wait_with_controls", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(dummy, "capture_extended_boot_telemetry", lambda: TELEMETRY)
    monkeypatch.setattr(dummy, "BOOT_PROVIDER_WAIT_SECONDS", 0.3)


def draw(check) -> str:
    import io
    from contextlib import redirect_stdout

    out = io.StringIO()
    with redirect_stdout(out):
        dummy.render_theme_dummy("military", speed="fast", width=100, clear=False, color=False, interactive=False,
                                 provider_status={"status": "unknown"}, provider_check=check)
    return out.getvalue()


def test_the_screen_takes_msty_status_once_it_answers(quick_screen) -> None:
    asked: list[float] = []

    def check(timeout: float):
        asked.append(timeout)
        return OFFLINE

    text = draw(check)
    assert "RATIONALIS LOGIC MATRIX .............. OFFLINE" in text
    assert "[ERROR] MSTY PROVIDER OFFLINE" in text
    assert "UNRESOLVED" not in text
    assert len(asked) == 1  # asked once, just before the first line that depends on it


def test_the_screen_goes_on_without_an_answer(quick_screen) -> None:
    text = draw(lambda timeout: None)
    assert "[WARN] PROVIDER STATUS UNRESOLVED" in text
    assert "RATIONALIS LOGIC MATRIX .............. OK" in text


def test_boot_starts_the_check_before_the_identity_check_and_hands_it_to_the_screen(monkeypatch, tmp_path) -> None:
    events: list[str] = []
    monkeypatch.setattr(boot, "build_dependency_report", lambda: {"missing_required": []})
    monkeypatch.setattr(boot, "print_human_report", lambda _report: None)
    monkeypatch.setattr(boot, "load_runtime_config", lambda _path: RuntimeConfig(backend="mock"))

    class Check:
        def __init__(self, config, nodes) -> None:
            events.append("check")

        def wait(self, timeout):
            return None

    def unlock():
        events.append("unlock")
        return True, None

    def render(**kwargs):
        events.append("bios")
        assert callable(kwargs["provider_check"])
        assert kwargs["provider_status"]["status"] == "unknown"

    assert boot.run_boot(config_path=tmp_path / "c.json", render_bios=render, unlock=unlock,
                         hide_console=lambda: None, launch_gui=lambda *a, **k: events.append("gui"),
                         start_provider_check=Check) == 0
    assert events == ["check", "unlock", "bios", "gui"]


def test_stand_in_screens_get_no_check_unless_given_one(monkeypatch, tmp_path) -> None:
    seen: list[object] = []
    monkeypatch.setattr(boot, "build_dependency_report", lambda: {"missing_required": []})
    monkeypatch.setattr(boot, "print_human_report", lambda _report: None)
    monkeypatch.setattr(boot, "load_runtime_config", lambda _path: RuntimeConfig(backend="mock"))
    boot.run_boot(config_path=tmp_path / "c.json", render_bios=lambda **kw: seen.append(kw["provider_check"]),
                  unlock=lambda: (True, None), hide_console=lambda: None, launch_gui=lambda *a, **k: None)
    assert seen == [None]


def test_nothing_listening_on_this_pc_means_offline_at_once(monkeypatch) -> None:
    from integrations.msty import api

    monkeypatch.setattr(boot, "local_port_open", lambda url, timeout=0.3: False)
    monkeypatch.setattr(api, "resolve_provider", lambda config: {"candidate_priority": [
        {"base_url": "http://127.0.0.1:11454"}, {"base_url": "http://127.0.0.1:11964"}]})
    status = boot.BootProviderCheck.check(RuntimeConfig(backend="msty-llama-cpp", mock_fallback_enabled=False), {})
    assert status["status"] == "offline"
    assert status["model_status"] == {"ARBITER": "offline"}
    assert dummy.monolith_states(status) == {"ARBITER": "OFFLINE"}


def test_the_boot_check_asks_by_number_and_leaves_the_settings_alone(monkeypatch) -> None:
    from integrations.msty import api

    asked: list[str] = []
    monkeypatch.setattr(boot, "local_port_open", lambda url, timeout=0.3: asked.append(url) or False)
    config = RuntimeConfig(backend="msty-llama-cpp", msty_llama_cpp_base_url="", msty_base_url="http://localhost:11964")
    boot.BootProviderCheck.check(config, {})
    assert asked and not any("localhost" in url for url in asked[:1])
    assert config.msty_llama_cpp_base_url == "" and config.msty_base_url == "http://localhost:11964"
    assert boot.numeric_local_url("http://localhost:11454") == "http://127.0.0.1:11454"
    assert boot.numeric_local_url("http://LOCALHOST/") == "http://127.0.0.1/"
    assert boot.numeric_local_url("http://example.org:80") == "http://example.org:80"
    assert api.MSTY_LLAMA_CPP_SERVICE  # still the default the rest of CONSENSUS uses


def test_port_probe_tells_open_from_closed_and_skips_other_hosts() -> None:
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(8)
        port = server.getsockname()[1]
        assert boot.local_port_open(f"http://127.0.0.1:{port}") is True
        assert boot.local_port_open(f"http://localhost:{port}") is True
    assert boot.local_port_open(f"http://127.0.0.1:{port}", timeout=0.3) is False
    assert boot.local_port_open("https://api.example.org") is None


def test_the_check_answers_in_the_background() -> None:
    check = boot.BootProviderCheck(RuntimeConfig(backend="mock"), {})
    status = check.wait(10)
    assert status is not None
    assert (status.get("provider") or status)["status"] == "ready"
