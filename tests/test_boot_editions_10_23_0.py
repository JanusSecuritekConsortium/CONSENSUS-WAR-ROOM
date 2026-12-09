"""10.23.0: anniversary editions of the start-up screen. New Year opens on Janus, CONSENSUS's anniversary (28 April)
on EVA, and the owner's own dates come from a local file outside Git, such as the Commander's birthday. Each
edition has a banner, its own lines and its own greeting."""

from __future__ import annotations

import io
import json
from contextlib import contextmanager, redirect_stdout
from datetime import date
from pathlib import Path

import pytest

import tools.boot as boot
import tools.eva_boot_dummy as dummy
import ui.animations.bios_boot as bios_boot
import voice.boot_greeting as greeting
from ui.boot import editions

AGENTS = ("RATIONALIS", "AETERNUM", "BELLATOR", "ARBITER")
READY = {"status": "ready", "provider": {"status": "ready", "model_status": {agent: "ready" for agent in AGENTS}}}
OFFLINE = {"status": "offline", "model_status": {agent: "offline" for agent in AGENTS}}
TELEMETRY = dummy.ExtendedBootTelemetry(
    total_memory_mb=16_000,
    physical_cores=8,
    logical_threads=16,
    available_memory_mb=9_000,
    cpu_model="Intel Core i7-11700K",
    gpu_model="Test Display Adapter",
    os_version="Windows 11",
)
BUILT_IN = editions.surprise_dates(Path("no-local-dates.json"))


def history(*votes: tuple[str, str], simulation: tuple[str, str] | None = None) -> list[dict]:
    records = [{"timestamp": when, "verdict": verdict} for when, verdict in votes]
    if simulation:
        records.append({"timestamp": simulation[0], "verdict": simulation[1], "simulation": True})
    return records


# --- the dates --------------------------------------------------------------------------------------------------


def test_the_built_in_dates_are_new_year_and_the_anniversary() -> None:
    assert BUILT_IN == {
        (1, 1): editions.Surprise("janus", "new_year"),
        (4, 28): editions.Surprise("eva", "anniversary"),
    }
    assert editions.CONCEIVED == date(2025, 4, 28)
    assert boot.resolve_startup_theme("RANDOM", today=date(2027, 4, 28), surprise_dates=BUILT_IN) == "eva"
    assert boot.resolve_startup_theme("RANDOM", today=date(2027, 1, 1), surprise_dates=BUILT_IN) == "janus"
    assert boot.resolve_startup_theme("ARASAKA", today=date(2027, 4, 28), surprise_dates=BUILT_IN) == "arasaka"


def test_the_owners_own_dates_come_from_a_local_file(tmp_path: Path) -> None:
    own = tmp_path / "boot-surprise-dates.json"
    own.write_text(json.dumps({
        "07-15": "birthday",  # an edition
        "08-20": "Helldivers",  # a theme only
        "1-1": "military",  # replaces New Year's edition
        "09-09": "NERV",  # an alias of a theme
        "10-10": "New Year",  # an edition by its spoken name
        "13-40x": "eva",
        "08-01": "no such theme",
        "11-11": 7,
    }), encoding="utf-8")
    dates = editions.surprise_dates(own)
    assert dates[(7, 15)] == editions.Surprise("military", "birthday")
    assert dates[(8, 20)] == editions.Surprise("helldivers")
    assert dates[(1, 1)] == editions.Surprise("military")
    assert dates[(9, 9)] == editions.Surprise("eva")
    assert dates[(10, 10)] == editions.Surprise("janus", "new_year")
    assert dates[(4, 28)] == editions.Surprise("eva", "anniversary")  # the built-in dates stay
    assert len(dates) == 6
    assert boot.resolve_startup_theme("RANDOM", today=date(2027, 7, 15), surprise_dates=dates) == "military"
    for broken in ("not json", "[1, 2]"):
        own.write_text(broken, encoding="utf-8")
        assert editions.surprise_dates(own) == BUILT_IN
    assert editions.surprise_dates(tmp_path / "missing.json") == BUILT_IN


def test_the_local_dates_file_sits_in_the_checkouts_ignored_local_folder() -> None:
    import subprocess

    path = editions.local_dates_path()
    root = Path(boot.__file__).resolve().parents[1]
    assert path == root / ".local" / "boot-surprise-dates.json"
    ignored = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=root, capture_output=True)
    assert ignored.returncode in (0, 128)  # 0: Git ignores it; 128: not a Git checkout (a copied folder)


# --- what each edition says -----------------------------------------------------------------------------------


def test_new_year_reviews_last_years_votes() -> None:
    records = history(
        ("2026-03-01T10:00:00", "APPROVE"), ("2026-06-01T10:00:00", "DENY"), ("2026-07-01T10:00:00", "NO_CONSENSUS"),
        ("2026-12-31T23:00:00", "HUMAN_REVIEW_REQUIRED"), ("2026-12-30T23:00:00", "STRANGE"),
        ("2025-12-31T10:00:00", "APPROVE"),  # the year before
        ("2027-01-01T00:30:00", "APPROVE"),  # this year
        simulation=("2026-05-01T10:00:00", "APPROVE"),
    )
    screen = editions.edition_screen("new_year", date(2027, 1, 1), records)
    assert screen.banner == ("JANUS NEW YEAR EDITION", "FACING 2026  ||  FACING 2027")
    assert screen.lines[:2] == ("2026 IN REVIEW: 5 VOTES", "  1 APPROVED, 1 DENIED, 1 ESCALATED, 1 NO CONSENSUS, 1 OTHER")
    assert screen.lines[-1] == "HAPPY NEW YEAR, COMMANDER."
    empty = editions.edition_screen("new_year", date(2027, 1, 1), [])
    assert empty.lines[0] == "2026 IN REVIEW: NO VOTES RECORDED"


@pytest.mark.parametrize(("year", "ordinal"), [(2026, "1ST"), (2027, "2ND"), (2028, "3RD"), (2029, "4TH"), (2036, "11TH"), (2046, "21ST")])
def test_the_anniversary_counts_the_years_since_consensus_was_conceived(year: int, ordinal: str) -> None:
    screen = editions.edition_screen("anniversary", date(year, 4, 28), [])
    assert screen.banner == ("CONSENSUS ANNIVERSARY EDITION", f"CONCEIVED 28 APRIL 2025  -  {ordinal} ANNIVERSARY")


def test_the_anniversary_names_the_first_vote_and_the_votes_since_the_last_one() -> None:
    records = history(("2026-04-27T10:00:00", "APPROVE"), ("2026-04-28T10:00:00", "APPROVE"), ("2027-04-27T22:00:00", "DENY"))
    lines = editions.edition_screen("anniversary", date(2027, 4, 28), records).lines
    assert 'FIRST VOTE: 27 MAY 2025, "AUTHORIZE EMERGENCY PROTOCOL ALPHA-7?" - DEADLOCK' in lines
    assert "SINCE THE LAST ANNIVERSARY: 2 VOTES" in lines and "  1 APPROVED, 1 DENIED" in lines
    assert lines[-1] == "HAPPY ANNIVERSARY, CONSENSUS."


def test_the_birthday_is_quiet_one_line_and_no_banner() -> None:
    # 10.23.1, owner: "Make it quieter".
    screen = editions.edition_screen("birthday", date(2027, 7, 15), [])
    assert screen.banner == ()
    assert screen.lines == ("EXCOMM SALUTES THE COMMANDER.",)
    plain = dummy.build_theme_dummy_lines("military", width=100, telemetry=TELEMETRY, provider_status=READY, hints=True)
    lines = dummy.build_theme_dummy_lines("military", width=100, telemetry=TELEMETRY, provider_status=READY, hints=True,
                                          edition=screen)
    assert len(lines) == len(plain) + 2  # the line and a blank one, nothing else
    assert not any(line.strip().startswith("====") for line in lines)
    with pytest.raises(ValueError):
        editions.edition_screen("no such edition", date(2027, 7, 15), [])


# --- on the screen ------------------------------------------------------------------------------------------------


def screens() -> list[editions.EditionScreen]:
    return [editions.edition_screen(key, date(2027, 4, 28), []) for key in editions.EDITIONS]


@pytest.mark.parametrize("theme", tuple(dummy.SUMMARY_FIELDS))
@pytest.mark.parametrize("width", (80, 120))
def test_every_theme_carries_every_edition(theme: str, width: int) -> None:
    for screen in screens():
        lines = dummy.build_theme_dummy_lines(theme, width=width, telemetry=TELEMETRY, provider_status=READY,
                                              hints=True, rare=True, edition=screen)
        at = len(dummy._logo_prefix(theme, width))
        assert lines[at] == dummy.HINT_LINE
        assert [line.strip() for line in lines[at + 3 : at + 3 + len(screen.banner)]] == list(screen.banner)
        loading = lines.index(dummy.get_loading_style(theme).label)
        assert lines[loading - len(screen.lines) - 1 : loading - 1] == list(screen.lines)
        assert dummy.RARE_LINES[theme] not in lines  # the edition takes the rare line's place
        assert not any("…" in line for line in lines if line.strip() in screen.lines or line.strip() in screen.banner)


def test_an_offline_monolith_does_not_change_an_editions_lines() -> None:
    screen = editions.EditionScreen("test", (), ("RATIONALIS : ONLINE AND OK", "ARBITER    : LOCKED"))
    lines = dummy.build_theme_dummy_lines("military", width=100, telemetry=TELEMETRY, provider_status=OFFLINE,
                                          edition=screen)
    assert all(line in lines for line in screen.lines)
    assert "RATIONALIS LOGIC MATRIX .............. OFFLINE" in lines


def test_the_screen_draws_the_edition() -> None:
    screen = editions.edition_screen("birthday", date(2027, 7, 15), [])
    out = io.StringIO()
    with redirect_stdout(out):
        dummy.render_theme_dummy("military", speed="fast", width=100, clear=False, color=False, interactive=False,
                                 reduced_motion=True, provider_status=READY, edition=screen)
    assert "EXCOMM SALUTES THE COMMANDER." in out.getvalue()


def test_the_start_up_finds_todays_edition(monkeypatch, tmp_path: Path) -> None:
    own = tmp_path / "boot-surprise-dates.json"
    own.write_text(json.dumps({"07-15": "birthday"}), encoding="utf-8")
    monkeypatch.setattr(editions, "local_dates_path", lambda: own)
    monkeypatch.setattr(dummy, "capture_vote_record", lambda: None)
    assert bios_boot._startup_extras(1, today=date(2027, 7, 15))["edition"].key == "birthday"
    assert bios_boot._startup_extras(1, today=date(2027, 4, 28))["edition"].key == "anniversary"
    assert bios_boot._startup_extras(1, today=date(2027, 7, 16))["edition"] is None


def test_the_start_up_greets_with_todays_edition(monkeypatch) -> None:
    screen = editions.edition_screen("new_year", date(2027, 1, 1), [])
    calls: list = []
    monkeypatch.setattr(dummy, "render_theme_dummy", lambda theme, **kwargs: OFFLINE)
    monkeypatch.setattr(dummy, "capture_vote_record", lambda: None)
    monkeypatch.setattr(bios_boot, "_todays_edition", lambda _today: screen)
    monkeypatch.setattr(greeting, "play_greeting", lambda theme, status, edition=None: calls.append((theme, edition)))
    monkeypatch.setattr(bios_boot, "await_user_interaction", lambda *_a, **_k: calls.append("enter"))
    bios_boot.render_bios_boot_console("JANUS", speed="fast", seed=1)
    assert calls == [("janus", "new_year"), "enter"]


# --- the greetings -------------------------------------------------------------------------------------------------


@pytest.fixture
def greeting_dir(monkeypatch, tmp_path: Path) -> Path:
    folder = tmp_path / "boot-voice"
    folder.mkdir()
    monkeypatch.setattr(greeting, "GREETING_DIR", folder)
    return folder


def test_every_edition_has_its_own_greeting() -> None:
    assert greeting.greetings() == {
        "military": "All systems nominal. Welcome back, Commander.",
        "new_year": "Happy New Year, Commander.",
        "anniversary": "Happy anniversary. CONSENSUS was conceived on this day.",
        "birthday": "Happy birthday, Commander.",
    }


def test_an_editions_greeting_plays_on_any_theme_whatever_msty_says(greeting_dir: Path) -> None:
    played: list[Path] = []
    (greeting_dir / "birthday-greeting.wav").write_bytes(b"RIFF")
    (greeting_dir / "military-greeting.wav").write_bytes(b"RIFF")
    assert greeting.play_greeting("eva", OFFLINE, edition="birthday", player=played.append)
    assert greeting.play_greeting("military", READY, edition="birthday", player=played.append)
    assert played == [greeting_dir / "birthday-greeting.wav"] * 2
    # Without the edition's file the usual rule applies: the military welcome when all systems are nominal.
    assert greeting.play_greeting("military", READY, edition="new_year", player=played.append)
    assert played[-1] == greeting_dir / "military-greeting.wav"
    assert not greeting.play_greeting("eva", READY, edition="new_year", player=played.append)


def test_the_greetings_are_made_in_one_run_and_only_when_missing(greeting_dir: Path) -> None:
    runs: list[list[str]] = []

    class Speaker:
        def _chatterbox_parts(self, voice, parts, folder, cancel, progress):
            runs.append(list(parts))
            for index, _text in enumerate(parts):
                made = folder / f"part-{index:02d}.wav"
                made.write_bytes(b"RIFF %d" % index)
                yield made

    @contextmanager
    def lock(_source: str):
        yield

    (greeting_dir / "military-greeting.wav").write_bytes(b"RIFF old")
    targets = greeting.make_greetings(speaker=Speaker(), lock=lock)
    assert runs == [["Happy New Year, Commander.", "Happy anniversary. CONSENSUS was conceived on this day.",
                     "Happy birthday, Commander."]]
    assert [path.name for path in targets] == ["military-greeting.wav", "new_year-greeting.wav",
                                               "anniversary-greeting.wav", "birthday-greeting.wav"]
    assert (greeting_dir / "military-greeting.wav").read_bytes() == b"RIFF old"
    assert (greeting_dir / "birthday-greeting.wav").read_bytes() == b"RIFF 2"
    greeting.make_greetings(speaker=Speaker(), lock=lock)
    assert len(runs) == 1  # nothing missing, nothing made
    greeting.make_greetings(["birthday"], force=True, speaker=Speaker(), lock=lock)
    assert runs[-1] == ["Happy birthday, Commander."]


def test_a_voice_run_that_falls_short_is_an_error(greeting_dir: Path) -> None:
    class Speaker:
        def _chatterbox_parts(self, voice, parts, folder, cancel, progress):
            made = folder / "part-00.wav"
            made.write_bytes(b"RIFF")
            yield made

    @contextmanager
    def lock(_source: str):
        yield

    with pytest.raises(RuntimeError):
        greeting.make_greetings(["new_year", "birthday"], speaker=Speaker(), lock=lock)
