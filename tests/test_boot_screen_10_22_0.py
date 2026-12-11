"""10.22.0: the boot screen names its keys (and DEL works), shows graphics memory and warns when a vote's biggest
model would not fit, puts real vote figures in place of invented percentages, lists the Helldivers squad, has a
New Year theme and rare lines, and the military theme greets the Commander when every system is ready."""

from __future__ import annotations

import io
import json
import random
import sys
import types
from contextlib import contextmanager, redirect_stdout
from datetime import date
from pathlib import Path

import pytest

import tools.boot as boot
import tools.eva_boot_dummy as dummy
import ui.animations.bios_boot as bios_boot
import voice.boot_greeting as greeting

AGENTS = ("RATIONALIS", "AETERNUM", "BELLATOR", "ARBITER")
READY = {"status": "ready", "provider": {"status": "ready", "model_status": {agent: "ready" for agent in AGENTS}}}
OFFLINE = {"status": "offline", "model_status": {agent: "offline" for agent in AGENTS}}
ONE_MISSING = {
    "status": "degraded",
    "provider": {"status": "degraded", "model_status": {**{agent: "ready" for agent in AGENTS}, "BELLATOR": "missing"}},
}
TELEMETRY = dummy.ExtendedBootTelemetry(
    total_memory_mb=16_000,
    physical_cores=8,
    logical_threads=16,
    available_memory_mb=9_000,
    cpu_model="Intel Core i7-11700K",
    gpu_model="Test Display Adapter",
    os_version="Windows 11",
    system_drive_total_gib=1863.0,
    system_drive_free_gib=412.6,
    system_drive_label="E:",
    gpu_memory_free_mb=7_000,
    gpu_memory_total_mb=8_192,
)
RECORD = dummy.VoteRecord(recent_votes=7, last_verdict="REJECT", last_day=date(2027, 3, 2), today=date(2027, 3, 5))
THEMES = tuple(dummy.SUMMARY_FIELDS)


def lines_for(theme: str, status=READY, width: int = 120, **extras) -> list[str]:
    return dummy.build_theme_dummy_lines(theme, width=width, telemetry=TELEMETRY, provider_status=status, **extras)


# --- the key line and DEL -------------------------------------------------------------------------------------


@pytest.mark.parametrize("theme", THEMES)
def test_the_key_line_comes_first_after_the_logo_only_when_asked(theme: str) -> None:
    lines = lines_for(theme, hints=True)
    at = len(dummy._logo_prefix(theme, 120))
    assert lines[at] == dummy.HINT_LINE
    assert dummy.HINT_LINE not in lines_for(theme)


@pytest.fixture
def keys(monkeypatch):
    def press(*sequence: str) -> dummy.PreviewControls:
        queue = list(sequence)
        monkeypatch.setitem(sys.modules, "msvcrt", types.SimpleNamespace(kbhit=lambda: bool(queue), getwch=lambda: queue.pop(0)))
        monkeypatch.setattr(dummy, "os", types.SimpleNamespace(name="nt"))
        controls = dummy.PreviewControls()
        dummy._poll_controls(controls)
        return controls

    return press


def test_del_opens_the_extended_diagnostics_like_f2(keys) -> None:
    assert keys("\xe0", chr(83)).extended  # DEL, which the military screen offers
    assert keys("\x00", chr(60)).extended  # F2
    assert keys("\x00", chr(134)).static  # F12
    assert keys(" ").skip and keys("\x1b").skip


# --- graphics memory and the memory warning -------------------------------------------------------------------


@pytest.mark.parametrize("theme", THEMES)
def test_every_theme_shows_graphics_memory_when_it_can_be_read(theme: str) -> None:
    assert any("7,000" in line and "8,192" in line for line in lines_for(theme))
    without = dummy.ExtendedBootTelemetry(**{**TELEMETRY.__dict__, "gpu_memory_free_mb": 0, "gpu_memory_total_mb": 0})
    plain = dummy.build_theme_dummy_lines(theme, width=120, telemetry=without, provider_status=READY)
    assert not any("8,192" in line for line in plain)


def test_the_extended_diagnostics_name_graphics_memory() -> None:
    rows = dummy._extended_diagnostics_lines("military", TELEMETRY, 100)
    assert "GRAPHICS MEMORY : 7,000 MB FREE / 8,192 MB TOTAL" in rows


def test_graphics_memory_adds_up_every_card_and_is_zero_without_nvidia_smi(monkeypatch) -> None:
    import subprocess

    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: types.SimpleNamespace(stdout="4000, 8192\n1000, 4096\n"))
    assert dummy._gpu_memory_mb() == (5000, 12288)

    def missing(*_args, **_kwargs):
        raise FileNotFoundError("nvidia-smi")

    monkeypatch.setattr(subprocess, "run", missing)
    assert dummy._gpu_memory_mb() == (0, 0)


def short_of_memory(needed_mb: int, resident_mb: int = 0) -> dict:
    return {**READY, "boot_memory": {"agent": "AETERNUM", "needed_mb": needed_mb, "resident_mb": resident_mb}}


def test_the_memory_warning_weighs_the_biggest_model_against_free_memory() -> None:
    # 9,000 MB of RAM and 7,000 MB of graphics memory are free: 16,000 MB.
    assert dummy.memory_warning(short_of_memory(15_000), TELEMETRY) == ""
    warning = dummy.memory_warning(short_of_memory(20_480), TELEMETRY)
    assert warning == "[WARN] LOW MEMORY: 16 GB FREE, AETERNUM NEEDS 20 GB - CLOSE PROGRAMS BEFORE A VOTE"
    # A model Msty holds now is unloaded for the vote, so its memory counts as free.
    assert dummy.memory_warning(short_of_memory(20_480, resident_mb=6_000), TELEMETRY) == ""
    assert dummy.memory_warning(READY, TELEMETRY) == ""


@pytest.mark.parametrize("theme", THEMES)
def test_every_theme_shows_the_memory_warning_beside_msty_status(theme: str) -> None:
    lines = lines_for(theme, short_of_memory(40_000))
    warned = [index for index, line in enumerate(lines) if "LOW MEMORY" in line]
    assert len(warned) == 1
    assert warned[0] < lines.index(dummy.get_loading_style(theme).label)
    assert not any("LOW MEMORY" in line for line in lines_for(theme))


def test_the_boot_check_works_out_what_the_biggest_model_needs(monkeypatch) -> None:
    # 10.24.0 (proposal 54): the voters as the phone's memory check measures them, each by its smallest allowed model.
    from integrations.mcp import tribunal_job
    from integrations.msty import api

    gib = 2**30
    sizes = {"small.gguf": 5 * gib, "big.gguf": 16 * gib, "backup.gguf": 12 * gib, "chat.gguf": 6 * gib}
    voters = {"AETERNUM": [("big.gguf", 16 * gib), ("backup.gguf", 12 * gib)], "BELLATOR": [("small.gguf", 5 * gib)]}
    monkeypatch.setattr(tribunal_job, "voter_models", lambda **_kw: (voters, sizes, "http://127.0.0.1:9"))
    monkeypatch.setattr(api, "loaded_models", lambda _url: ["chat.gguf"])
    health = {"provider": {"base_url": "http://127.0.0.1:9"}}
    assert boot.BootProviderCheck.memory_need(health) == {
        "agent": "AETERNUM",
        "needed_mb": (12 * gib + api.MEMORY_HEADROOM_BYTES) // 2**20,
        "resident_mb": 6 * 1024,
    }
    assert boot.BootProviderCheck.memory_need({"provider": {"status": "offline"}}) is None


def test_the_boot_check_counts_msty_local_ai_models_a_vote_would_unload(monkeypatch) -> None:
    from core.llm import backends
    from integrations.msty import api

    from integrations.mcp import tribunal_job

    gib = 2**30
    monkeypatch.setattr(tribunal_job, "voter_models", lambda **_kw: ({"AETERNUM": [("big.gguf", 16 * gib)]},
                                                                      {"big.gguf": 16 * gib}, "http://127.0.0.1:9101"))
    monkeypatch.setattr(api, "loaded_models", lambda _url: [])
    asked: list[str] = []

    class Answer:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"models": [{"name": "assistant:9b", "size": 6 * gib}]}

    monkeypatch.setattr(backends.requests, "get", lambda url, timeout: asked.append(url) or Answer())
    health = {"provider": {"base_url": "http://127.0.0.1:9101", "resolved_required_models": {"AETERNUM": "big.gguf"}}}
    assert boot.BootProviderCheck.memory_need(health, "http://127.0.0.1:9102")["resident_mb"] == 6 * 1024
    assert asked == ["http://127.0.0.1:9102/api/ps"]
    # Voters that run on Local AI itself: nothing else to unload there.
    assert boot.BootProviderCheck.memory_need(health, "http://127.0.0.1:9101")["resident_mb"] == 0


# --- real figures instead of invented percentages -------------------------------------------------------------


def write_history(path: Path, records: list[dict]) -> Path:
    path.write_text(json.dumps(records), encoding="utf-8")
    return path


def test_the_vote_record_counts_real_votes_of_the_last_30_days(tmp_path: Path) -> None:
    history = write_history(tmp_path / "history.json", [
        {"verdict": "APPROVE", "timestamp": "2027-01-20T10:00:00"},  # older than 30 days
        {"verdict": "REJECT", "timestamp": "2027-02-20T10:00:00"},
        {"verdict": "ESCALATE", "timestamp": "2027-03-02T23:30:00+00:00"},
        {"verdict": "APPROVE", "timestamp": "2027-03-04T09:00:00", "simulation": True},  # a simulation
        {"verdict": "APPROVE", "timestamp": "not a date"},
    ])
    record = dummy.capture_vote_record(history, today=date(2027, 3, 5))
    assert record == dummy.VoteRecord(recent_votes=2, last_verdict="ESCALATE", last_day=date(2027, 3, 2), today=date(2027, 3, 5))
    empty = dummy.capture_vote_record(tmp_path / "none.json", today=date(2027, 3, 5))
    assert empty.last_day is None and empty.recent_votes == 0


def test_the_summary_follows_msty_and_says_when_the_last_vote_was() -> None:
    assert dummy.summary_text("military", READY, RECORD) == (
        "THREATCON: GREEN   VOTES IN 30 DAYS: 7   LAST VERDICT: REJECT, 2 MAR (3 DAYS AGO)")
    assert dummy.summary_text("military", ONE_MISSING, RECORD).startswith("THREATCON: AMBER")
    assert dummy.summary_text("military", OFFLINE, RECORD).startswith("THREATCON: RED")
    assert dummy.summary_text("military", {"status": "unknown"}, RECORD).startswith("THREATCON: GREEN")
    today = dummy.VoteRecord(recent_votes=1, last_verdict="approve", last_day=date(2027, 3, 5), today=date(2027, 3, 5))
    assert dummy.summary_text("eva", READY, today).endswith("LAST RESOLUTION: APPROVE, 5 MAR (TODAY)")
    yesterday = dummy.VoteRecord(recent_votes=1, last_verdict="REJECT", last_day=date(2027, 3, 4), today=date(2027, 3, 5))
    assert "(1 DAY AGO)" in dummy.summary_text("janus", READY, yesterday)
    assert dummy.summary_text("wh40k", READY, dummy.VoteRecord(today=date(2027, 3, 5))).endswith("LAST JUDGEMENT: NONE YET")


def test_a_narrow_screen_gets_a_shorter_summary() -> None:
    assert len(dummy.summary_text("eva", READY, RECORD, limit=76)) <= 76
    assert dummy.summary_text("eva", READY, RECORD, limit=76).endswith("LAST: REJECT, 2 MAR")


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("width", (80, 120))
def test_every_theme_shows_the_real_figures_in_place_of_the_invented_ones(theme: str, width: int) -> None:
    lines = lines_for(theme, ONE_MISSING, width=width, record=RECORD)
    summary = [line for line in lines if "IN 30 DAYS: 7" in line]
    assert len(summary) == 1
    assert "REJECT, 2 MAR" in summary[0] and "…" not in summary[0]
    assert not any("INTEGRITY: 99." in line for line in lines)
    assert len(lines) == len(lines_for(theme, ONE_MISSING, width=width))  # the layout stays as it was
    assert any("INTEGRITY: 99." in line for line in lines_for(theme, ONE_MISSING, width=width))  # without a record


# --- the Helldivers squad ---------------------------------------------------------------------------------------


def test_the_helldivers_screen_lists_the_squad_and_marks_a_missing_model() -> None:
    lines = lines_for("helldivers", ONE_MISSING)
    squad = [line for line in lines if line.split(" ")[0] in AGENTS and "...." in line]
    assert [line.split()[0] for line in squad] == list(AGENTS)
    assert squad[2].startswith("BELLATOR") and squad[2].endswith(" MISSING")
    assert all(line.endswith(" ARMED") for index, line in enumerate(squad) if index != 2)


# --- surprises ----------------------------------------------------------------------------------------------------


def test_new_year_always_opens_on_janus_when_the_theme_is_random() -> None:
    from ui.boot.editions import surprise_dates

    dates = surprise_dates(Path("no-local-dates.json"))  # the built-in dates only, not this PC's own
    assert boot.resolve_startup_theme("RANDOM", today=date(2027, 1, 1), surprise_dates=dates) == "janus"
    assert boot.resolve_startup_theme("RANDOM", seed=4, today=date(2027, 1, 2), surprise_dates=dates) == (
        boot.pick_random_gui_theme(random.Random(4)))
    assert boot.resolve_startup_theme("MILITARY", today=date(2027, 1, 1), surprise_dates=dates) == "military"


@pytest.mark.parametrize("theme", THEMES)
def test_each_theme_has_its_own_rare_line_before_the_loading_bar(theme: str) -> None:
    lines = lines_for(theme, rare=True)
    assert lines.index(dummy.RARE_LINES[theme]) < lines.index(dummy.get_loading_style(theme).label)
    assert dummy.RARE_LINES[theme] not in lines_for(theme)


def test_the_start_up_shows_a_rare_line_about_once_in_500_starts(monkeypatch) -> None:
    monkeypatch.setattr(dummy, "capture_vote_record", lambda: RECORD)
    monkeypatch.setattr(bios_boot, "_todays_edition", lambda _today: None)
    rare = sum(bios_boot._startup_extras(seed)["rare"] for seed in range(20_000))
    assert dummy.RARE_LINE_ODDS == 500 and 20 <= rare <= 60
    assert bios_boot._startup_extras(1)["record"] == RECORD


def test_an_unreadable_history_keeps_the_theme_summary(monkeypatch) -> None:
    def broken():
        raise OSError("unreadable")

    monkeypatch.setattr(dummy, "capture_vote_record", broken)
    monkeypatch.setattr(bios_boot, "_todays_edition", lambda _today: None)
    assert bios_boot._startup_extras(1)["record"] is None


# --- the screen and the greeting --------------------------------------------------------------------------------


@pytest.fixture
def quick_screen(monkeypatch):
    monkeypatch.setattr(dummy, "_wait_with_controls", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(dummy, "capture_extended_boot_telemetry", lambda: TELEMETRY)
    monkeypatch.setattr(dummy, "BOOT_PROVIDER_WAIT_SECONDS", 0.3)


def draw(check, **extras):
    out = io.StringIO()
    with redirect_stdout(out):
        shown = dummy.render_theme_dummy("military", speed="fast", width=100, clear=False, color=False,
                                         interactive=False, provider_status={"status": "unknown"},
                                         provider_check=check, **extras)
    return shown, out.getvalue()


def test_the_screen_returns_the_status_it_showed_and_adds_the_memory_warning(quick_screen) -> None:
    status = short_of_memory(40_000)
    shown, text = draw(lambda _timeout: status, record=RECORD, hints=True)
    assert shown is status
    assert "LOW MEMORY" in text and "VOTES IN 30 DAYS: 7" in text and dummy.HINT_LINE in text
    assert text.count("LOW MEMORY") == 1


def test_a_screen_that_never_heard_from_msty_returns_no_ready_status(quick_screen) -> None:
    shown, _text = draw(lambda _timeout: None)
    assert not greeting.all_systems_nominal(shown)


@pytest.mark.parametrize(
    ("theme", "status", "greets"),
    [
        ("military", READY, True),
        ("military", ONE_MISSING, False),
        ("military", OFFLINE, False),
        ("military", {"status": "unknown"}, False),
        ("military", None, False),
        ("military", {"status": "ready", "provider": {"status": "ready", "model_status": {"ARBITER": "remapped"}}}, False),
        ("eva", READY, False),
        ("helldivers", READY, False),
    ],
)
def test_only_the_military_theme_greets_and_only_when_all_systems_are_nominal(theme, status, greets) -> None:
    assert greeting.should_greet(theme, status) is greets


@pytest.fixture
def greeting_dir(monkeypatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(greeting, "GREETING_DIR", tmp_path / "boot-voice")
    return tmp_path / "boot-voice"


def test_the_greeting_plays_its_file_when_present(greeting_dir: Path) -> None:
    played: list[Path] = []
    assert greeting.play_greeting("military", READY, player=played.append) is False  # no file yet
    greeting_dir.mkdir()
    (greeting_dir / "military-greeting.wav").write_bytes(b"RIFF")
    assert greeting.play_greeting("military", READY, player=played.append) is True
    assert played == [greeting_dir / "military-greeting.wav"]
    assert greeting.play_greeting("military", ONE_MISSING, player=played.append) is False
    assert len(played) == 1


def test_a_sound_that_cannot_play_never_stops_the_start_up(greeting_dir: Path) -> None:
    greeting_dir.mkdir()
    (greeting_dir / "military-greeting.wav").write_bytes(b"RIFF")

    def broken(_path: Path) -> None:
        raise RuntimeError("no sound device")

    assert greeting.play_greeting("military", READY, player=broken) is False


def test_the_greeting_is_made_once_in_the_drake_voice(greeting_dir: Path) -> None:
    asked: list[tuple[str, list[str]]] = []
    held: list[str] = []

    class Speaker:
        def _chatterbox_parts(self, voice, parts, folder, cancel, progress):
            asked.append((voice, parts))
            made = folder / "part-00.wav"
            made.write_bytes(b"RIFF voice")
            yield made

    @contextmanager
    def lock(source: str):
        held.append(source)
        yield

    target = greeting.make_greeting(speaker=Speaker(), lock=lock)
    assert target == greeting_dir / "military-greeting.wav" and target.read_bytes() == b"RIFF voice"
    assert asked == [("aeternum", ["All systems nominal. Welcome back, Commander."])]
    assert held == ["the boot greeting"]
    assert greeting.make_greeting(speaker=Speaker(), lock=lock) == target and len(asked) == 1  # kept, not remade
    greeting.make_greeting(speaker=Speaker(), lock=lock, force=True)
    assert len(asked) == 2


def test_the_start_up_screen_greets_with_the_status_it_showed(monkeypatch) -> None:
    calls: list[tuple] = []
    monkeypatch.setattr(dummy, "render_theme_dummy", lambda theme, **kwargs: READY)
    monkeypatch.setattr(dummy, "capture_vote_record", lambda: RECORD)
    monkeypatch.setattr(bios_boot, "_todays_edition", lambda _today: None)
    monkeypatch.setattr(greeting, "play_greeting", lambda theme, status, edition=None: calls.append((theme, status)))
    monkeypatch.setattr(bios_boot, "await_user_interaction", lambda *_a, **_k: calls.append("enter"))
    bios_boot.render_bios_boot_console("MILITARY", speed="fast", seed=1)
    assert calls == [("military", READY), "enter"]  # the greeting starts before the Enter prompt
