"""10.2.1: the phone page can start at Windows sign-in (owner, 30 Nov 2026: "Yes, start it").

At sign-in the page may start before Tailscale has its address, so it waits for it; and it finds tailscale.exe in
its install folder when a window does not have it on PATH yet (the page's first start after the install failed so).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from integrations.phone import server


class Clock:
    def __init__(self):
        self.now, self.slept = 0.0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def test_the_page_waits_for_tailscale_to_connect():
    clock, notes = Clock(), []
    answers = iter(["", "", "100.101.102.103"])
    host = server.resolve_host("tailscale", find_tailscale=lambda: next(answers), wait=300,
                               sleep=clock.sleep, clock=clock, notice=notes.append)
    assert host == "100.101.102.103"
    assert clock.slept == [server.TAILSCALE_POLL_SECONDS] * 2
    assert len(notes) == 1 and "Waiting for Tailscale" in notes[0]


def test_the_page_gives_up_after_the_wait():
    clock = Clock()
    with pytest.raises(RuntimeError, match="Tailscale"):
        server.resolve_host("tailscale", find_tailscale=lambda: "", wait=20, sleep=clock.sleep, clock=clock)
    assert clock.now >= 20


def test_without_a_wait_it_answers_at_once_as_before():
    clock = Clock()
    with pytest.raises(RuntimeError, match="Tailscale"):
        server.resolve_host("tailscale", find_tailscale=lambda: "", sleep=clock.sleep, clock=clock)
    assert clock.slept == []


def test_tailscale_is_found_in_its_install_folder_when_not_on_path(tmp_path, monkeypatch):
    program = tmp_path / "Tailscale" / "tailscale.exe"
    program.parent.mkdir()
    program.write_bytes(b"")
    monkeypatch.setattr(server.shutil, "which", lambda name: None)
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    assert server.tailscale_command() == str(program)
    seen = []

    class Done:
        returncode, stdout = 0, "100.101.102.103\n"
    assert server.tailscale_address(run=lambda args, **kw: seen.append(args) or Done()) == "100.101.102.103"
    assert seen[0][0] == str(program)


def test_tailscale_on_path_is_used_first(monkeypatch):
    monkeypatch.setattr(server.shutil, "which", lambda name: r"D:\tools\tailscale.exe")
    assert server.tailscale_command() == r"D:\tools\tailscale.exe"


def test_the_launcher_waits_for_tailscale():
    launcher = Path(__file__).resolve().parents[1] / "tools" / "launchers" / "start_phone_page.cmd"
    # 10.20.1: through Tailscale Serve (tests/test_phone_serve_10_20_1.py); it still waits for Tailscale
    assert "--host tailscale-serve --wait-for-tailscale 300" in launcher.read_text(encoding="utf-8")
