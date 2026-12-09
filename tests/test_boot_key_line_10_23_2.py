"""10.23.2: the key line stays on the console's last row on every theme.

Owner, 2026-12-09: "why only magi has the f12 and other options on the boot bios screen? make it avaliable for all
boot bios". Every theme had the line, as the first line under the logo, but it scrolled off the top within seconds.
"""

from __future__ import annotations

import io
import os
import re
from contextlib import redirect_stdout

import pytest

import tools.eva_boot_dummy as dummy

AGENTS = ("RATIONALIS", "AETERNUM", "BELLATOR", "ARBITER")
READY = {"status": "ready", "provider": {"status": "ready", "model_status": {agent: "ready" for agent in AGENTS}}}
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
THEMES = tuple(dummy.SUMMARY_FIELDS)
PIN = "\x1b[1;29r\x1b7\x1b[30;1H"
UNPIN = "\x1b7\x1b[r\x1b[30;1H\x1b[2K\x1b8"
CLEAR = "<CLEAR>"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\x1b[78]")


@pytest.fixture
def console(monkeypatch):
    """A 30 x 120 console with no waiting, no key presses and a visible clear."""
    monkeypatch.setattr(dummy, "_wait_with_controls", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(dummy, "_poll_controls", lambda _controls: None)
    monkeypatch.setattr(dummy, "capture_extended_boot_telemetry", lambda: TELEMETRY)
    monkeypatch.setattr(dummy, "_clear", lambda enabled: print(CLEAR) if enabled else None)
    monkeypatch.setattr(dummy, "_console_size", lambda: (30, 120))


def draw(theme: str, **options) -> str:
    settings = dict(speed="fast", width=120, clear=True, color=True, interactive=True, provider_status=READY,
                    hints=True)
    settings.update(options)
    out = io.StringIO()
    with redirect_stdout(out):
        dummy.render_theme_dummy(theme, **settings)
    return out.getvalue()


@pytest.mark.parametrize("theme", THEMES)
def test_every_theme_pins_the_key_line_to_the_last_row(console, theme) -> None:
    text = draw(theme)
    after_logo = text.rindex(CLEAR)
    pin_at = text.index(PIN)
    assert pin_at > after_logo  # pinned once the logo is gone, before the first line is typed
    assert text[pin_at + len(PIN):].startswith(("\x1b[", dummy.HINT_LINE))
    assert dummy.HINT_LINE in ANSI.sub("", text[pin_at:text.index("\x1b8", pin_at)])
    assert ANSI.sub("", text).count(dummy.HINT_LINE) == 1  # not typed again at the top
    assert text.rstrip("\n").endswith(UNPIN)  # the line is blanked and the whole console given back at the end


def test_the_typed_screen_starts_with_the_first_line_after_the_key_line(console) -> None:
    lines = dummy.build_theme_dummy_lines("military", width=120, telemetry=TELEMETRY, provider_status=READY,
                                          hints=True)
    at = len(dummy._logo_prefix("military", 120))
    assert lines[at:at + 2] == [dummy.HINT_LINE, ""]
    typed = ANSI.sub("", draw("military").split(UNPIN)[0].split("\x1b8", 1)[1]).splitlines()
    assert typed[0] == lines[at + 2]


def test_a_skip_gives_the_console_back_before_the_whole_screen_is_shown(console, monkeypatch) -> None:
    calls = {"n": 0}

    def wait(*_args, **_kwargs):
        calls["n"] += 1
        return calls["n"] < 4  # the owner presses Esc after a few bursts

    monkeypatch.setattr(dummy, "_wait_with_controls", wait)
    text = draw("eva")
    assert text.count(UNPIN) == 1
    assert text.index(UNPIN) < text.rindex(CLEAR)  # unpinned, then cleared, then everything at once
    assert dummy.HINT_LINE in ANSI.sub("", text[text.rindex(CLEAR):])  # the full screen keeps its key line


@pytest.mark.parametrize(
    "options",
    [
        {"hints": False},
        {"interactive": False},
        {"clear": False},
        {"color": False},
    ],
)
def test_no_pin_without_keys_a_cleared_console_or_colour(console, options) -> None:
    text = draw("janus", **options)
    assert PIN not in text and "\x1b[r" not in text


def test_no_pin_when_the_console_is_unknown_or_too_low(console, monkeypatch) -> None:
    monkeypatch.setattr(dummy, "_console_size", lambda: None)
    text = draw("wh40k")
    assert "\x1b[1;" not in text and "\x1b[r" not in text
    lines = ANSI.sub("", text).split(CLEAR)[-1].splitlines()
    assert dummy.HINT_LINE in lines[:3]  # the key line stays where it was, at the top


class FakeConsole(io.StringIO):
    def __init__(self, tty: bool = True) -> None:
        super().__init__()
        self.tty = tty

    def isatty(self) -> bool:
        return self.tty

    def fileno(self) -> int:
        return 1


@pytest.mark.parametrize(
    ("tty", "size", "expected"),
    [
        (True, (120, 30), (30, 120)),
        (True, (100, 12), (12, 100)),
        (True, (100, 11), None),
        (False, (120, 30), None),
    ],
)
def test_the_console_size_is_read_only_from_a_real_console(monkeypatch, tty, size, expected) -> None:
    monkeypatch.setattr(dummy.sys, "stdout", FakeConsole(tty))
    monkeypatch.setattr(dummy.os, "get_terminal_size", lambda _fd: os.terminal_size(size))
    assert dummy._console_size() == expected


def test_a_console_that_cannot_tell_its_size_is_not_pinned(monkeypatch) -> None:
    def fail(_fd):
        raise OSError("no console")

    monkeypatch.setattr(dummy.sys, "stdout", FakeConsole())
    monkeypatch.setattr(dummy.os, "get_terminal_size", fail)
    assert dummy._console_size() is None


def test_a_narrow_console_gets_a_shortened_key_line(monkeypatch) -> None:
    out = io.StringIO()
    with redirect_stdout(out):
        dummy._pin_hint_line(20, dummy._palette(False, "military"), 40)
    assert out.getvalue() == "\x1b[1;19r\x1b7\x1b[20;1H" + dummy.HINT_LINE[:39] + "\x1b8"
