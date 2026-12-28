"""Proposal 124 (owner, 28 Dec 2026: "Yes, add it"): a command-line vote has one limit for a voter's whole answer."""
from __future__ import annotations

import http.server
import sys
import threading
import time

import pytest

from config.runtime import RuntimeConfig
from core import cli
from core.llm.generation import GenerationControl
from integrations.msty import api


class _Dribble(http.server.BaseHTTPRequestHandler):
    """A model server that keeps sending a space and never finishes."""

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        try:
            while not self.server.over.is_set():
                self.wfile.write(b" ")
                self.wfile.flush()
                time.sleep(0.05)
        except OSError:
            pass

    def log_message(self, *args):
        pass


@pytest.fixture
def dribble():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Dribble)
    server.over = threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.over.set()
    server.shutdown()
    server.server_close()


@pytest.fixture
def command_line(monkeypatch):
    """Run the command line on a question, with a Tribunal that only calls `deliberate`."""
    def run(deliberate, seconds):
        class Tribunal:
            def __init__(self, nodes, runtime, **kwargs):
                self.runtime = runtime

            def deliberate(self, query, **kwargs):
                return deliberate(self.runtime)

        monkeypatch.setattr(cli, "load_runtime_config", lambda *a, **k: RuntimeConfig(
            backend="msty-local", generation_timeout_seconds=seconds))
        monkeypatch.setattr(cli, "Tribunal", Tribunal)
        monkeypatch.setattr(cli, "render_node_roster", lambda *a, **k: None)
        monkeypatch.setattr(cli, "render_result", lambda *a, **k: None)
        monkeypatch.setattr(sys, "argv", ["consensus", "--no-boot", "Should", "we?"])
        cli.main()
    return run


def test_the_command_line_vote_uses_the_configured_limit(command_line):
    seen = []
    command_line(lambda runtime: seen.append(runtime.generation_control), 1500)
    assert isinstance(seen[0], GenerationControl)
    assert seen[0].timeout == 1500.0


def test_a_server_that_never_finishes_is_stopped_at_the_limit(command_line, dribble):
    started = time.monotonic()
    with pytest.raises(Exception, match="timed out"):
        command_line(lambda runtime: api.send_prompt("m", "p", base_url=dribble, control=runtime.generation_control), 1)
    assert time.monotonic() - started < 20
