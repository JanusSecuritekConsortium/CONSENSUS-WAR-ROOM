"""10.20.1: the phone page through Tailscale Serve (owner, 7 Dec 2026: "Yes, use Tailscale Serve").

The phone could not open the page: Windows puts the Tailscale network on its Private profile, and the firewall let
the page's Python in on Public networks only. The launcher now has the page listen on this PC only and Tailscale
pass the phone's visits on to it, so no firewall rule (and no administrator) is needed.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from integrations.phone import server


class Done:
    def __init__(self, code=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = code, out, err


def test_serve_passes_the_port_on_to_this_pc_only():
    seen = []
    assert server.tailscale_serve(8891, run=lambda args, **kw: seen.append((args, kw)) or Done(),
                                  command="tailscale") == ""
    args, options = seen[0]
    assert args == ["tailscale", "serve", "--bg", "--tcp=8891", "tcp://127.0.0.1:8891"]
    assert "funnel" not in " ".join(args)  # never the open internet
    assert options["timeout"] == server.SERVE_SECONDS


@pytest.mark.parametrize("outcome, expected", [
    (Done(1, err="serve: access denied\n"), "access denied"),
    (Done(2), "exit code 2"),
])
def test_a_refused_serve_says_why(outcome, expected):
    problem = server.tailscale_serve(8891, run=lambda args, **kw: outcome, command="tailscale")
    assert problem.startswith("Tailscale Serve could not start") and expected in problem


@pytest.mark.parametrize("error", [FileNotFoundError("tailscale"), subprocess.TimeoutExpired("tailscale", 30)])
def test_a_missing_or_stuck_tailscale_says_so(error):
    def run(args, **kw):
        raise error
    assert server.tailscale_serve(8891, run=run, command="tailscale").startswith("Tailscale Serve could not start")


@pytest.fixture
def started(monkeypatch):
    """main() with Tailscale, the app and uvicorn replaced; returns what each was asked."""
    import uvicorn

    from core.llm import online
    calls = {"serve": [], "listen": [], "hosts": []}
    monkeypatch.setattr(online, "setting", lambda name, default=None: default)

    def resolve(configured, **kw):
        calls["hosts"].append((configured, kw.get("wait")))
        return "100.101.102.103"
    monkeypatch.setattr(server, "resolve_host", resolve)
    monkeypatch.setattr(server, "create_app", lambda: "app")
    monkeypatch.setattr(server, "tailscale_serve", lambda port: calls["serve"].append(port) or "")
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port, **kw: calls["listen"].append((app, host, port)))
    return calls


def test_serve_mode_listens_on_this_pc_and_shows_the_tailscale_address(started, capsys):
    assert server.main(["--host", "tailscale-serve", "--wait-for-tailscale", "300"]) == 0
    assert started["hosts"] == [("tailscale", 300.0)]  # still waits for Tailscale at sign-in
    assert started["serve"] == [server.DEFAULT_PORT]
    assert started["listen"] == [("app", "127.0.0.1", server.DEFAULT_PORT)]
    assert f"http://100.101.102.103:{server.DEFAULT_PORT}/" in capsys.readouterr().out


def test_the_tailscale_mode_is_unchanged(started):
    assert server.main(["--host", "tailscale"]) == 0
    assert started["serve"] == []
    assert started["listen"] == [("app", "100.101.102.103", server.DEFAULT_PORT)]


def test_a_refused_serve_does_not_open_the_page(started, monkeypatch, capsys):
    monkeypatch.setattr(server, "tailscale_serve", lambda port: "Tailscale Serve could not start: access denied")
    assert server.main(["--host", "tailscale-serve"]) == 1
    assert started["listen"] == []
    assert "access denied" in capsys.readouterr().out


def test_a_page_that_cannot_start_leaves_tailscale_alone(started, monkeypatch):
    def no_profiles():
        raise RuntimeError("No operator profiles: run tools\\launchers\\manage_users.cmd")
    monkeypatch.setattr(server, "create_app", no_profiles)
    assert server.main(["--host", "tailscale-serve"]) == 1
    assert started["serve"] == [] and started["listen"] == []


def test_the_launcher_uses_tailscale_serve():
    launcher = Path(__file__).resolve().parents[1] / "tools" / "launchers" / "start_phone_page.cmd"
    assert "--host tailscale-serve --wait-for-tailscale 300" in launcher.read_text(encoding="utf-8")
