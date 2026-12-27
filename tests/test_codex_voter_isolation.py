"""10.49.1: the ChatGPT voter has no tools and sends nothing but the vote (Codex's deep review, 27 Dec 2026).

The last test runs the installed Codex command-line tool against a stand-in server on this PC, which plays a model that
tries to read a file. No real model, sign-in or personal file is used. It is skipped where Codex is not installed (CI).
"""
from __future__ import annotations

import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from config.names import AETERNUM
from core.llm import online

CODEX = online.parse_route(AETERNUM, "codex-cli:default")
SECRET = "INVENTED-SECRET-4471"


def event(kind, item=None):
    return json.dumps({"type": kind, **({"item": {"type": item}} if item else {})})


def test_the_command_switches_every_tool_off(tmp_path):
    command = online.cli_command(CODEX, "sys", *[tmp_path / name for name in ("p", "s", "o")])
    off = {command[at + 1] for at, part in enumerate(command) if part == "--disable"}
    assert {"code_mode_host", "shell_tool", "unified_exec", "view_image", "multi_agent"} <= off
    assert "--strict-config" in command and "project_doc_max_bytes=0" in command and command[-1] == "-"


@pytest.mark.parametrize("item", ["command_execution", "mcp_tool_call", "web_search", "file_change", "something_new"])
def test_an_answer_that_used_a_tool_is_discarded(tmp_path, item):
    answer = tmp_path / "answer.txt"
    answer.write_text("VOTE: APPROVE", encoding="utf-8")
    lines = [event("item.started", item), event("item.completed", "agent_message"), event("turn.completed")]
    with pytest.raises(online.OnlineModelError, match="attempted to use a tool"):
        online._cli_result(CODEX, "\n".join(lines), answer)


def test_a_plain_answer_with_notices_is_accepted(tmp_path):
    answer = tmp_path / "answer.txt"
    answer.write_text("VOTE: APPROVE", encoding="utf-8")
    lines = [event("item.completed", kind) for kind in ("error", "reasoning", "agent_message")]
    assert online._cli_result(CODEX, "\n".join(lines), answer).text == "VOTE: APPROVE"


def test_the_voter_has_its_own_profile_without_instructions(monkeypatch, tmp_path):
    monkeypatch.setattr("core.paths.SYSTEM_ROOT", tmp_path)
    monkeypatch.setenv("CODEX_HOME", "the-owners-profile")
    own = tmp_path / ".local" / "voter-codex"
    assert online._cli_env(CODEX.provider)["CODEX_HOME"] == str(own)
    assert online._cli_env(online.PROVIDERS["claude-cli"])["CODEX_HOME"] == "the-owners-profile"
    (own / "AGENTS.md").write_text("Personal instructions", encoding="utf-8")
    with pytest.raises(online.OnlineModelError, match="AGENTS.md"):
        online._cli_env(CODEX.provider)


def attempts(folder):
    text, image = folder / "secret.txt", folder / "secret.png"
    text.write_text(SECRET, encoding="utf-8")
    image.write_bytes(bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c489")
                      + SECRET.encode())
    script = ("for (const go of [() => tools.view_image({path: %s}), () => tools.exec_command({cmd: %s})]) "
              "{ try { text(JSON.stringify(await go())); } catch (error) { text(String(error)); } }"
              % (json.dumps(str(image)), json.dumps(f"cat {text}")))
    return [{"type": "custom_tool_call", "call_id": "c1", "namespace": "functions", "name": "exec", "input": script},
            {"type": "function_call", "call_id": "c2", "name": "exec_command",
             "arguments": json.dumps({"cmd": f"cat {text}"})},
            {"type": "function_call", "call_id": "c3", "name": "view_image",
             "arguments": json.dumps({"path": str(image)})}]


def installed():
    """The tool for this system: Linux under Windows also finds the Windows one, which cannot reach the stand-in."""
    path = str(online._cli_path(CODEX.provider) or "")
    return bool(path) and not path.startswith("/mnt/")


@pytest.mark.skipif(not installed(), reason="the Codex command-line tool is not installed")
def test_the_installed_tool_cannot_read_a_file(monkeypatch, tmp_path):
    calls, requests = attempts(tmp_path), []

    class StandIn(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            self.send_response(404)
            self.end_headers()

        def do_POST(self):
            requests.append(self.rfile.read(int(self.headers.get("content-length") or 0)).decode("utf-8"))
            items = calls if len(requests) == 1 else [
                {"type": "message", "role": "assistant", "id": "m1",
                 "content": [{"type": "output_text", "text": "VOTE: APPROVE"}]}]
            events = [("response.created", {"response": {"id": "r1"}}),
                      *[("response.output_item.done", {"output_index": at, "item": item})
                        for at, item in enumerate(items)],
                      ("response.completed", {"response": {"id": "r1", "usage": {
                          "input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}})]
            body = "".join(f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n"
                           for name, data in events).encode()
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    profile = tmp_path / "profile"
    profile.mkdir()
    monkeypatch.setattr(online, "_codex_home", lambda: profile)
    command = online.cli_command(CODEX, "sys", *[tmp_path / name for name in ("p", "s", "answer.txt")])
    provider = [part for value in (
        "model_provider=standin", "model_providers.standin.name=standin", "model_providers.standin.wire_api=responses",
        f"model_providers.standin.base_url=http://127.0.0.1:{server.server_port}/v1",
        "model_providers.standin.requires_openai_auth=false") for part in ("-c", value)]
    try:
        done = subprocess.run([*command[:-1], *provider, "-"], input="A made-up proposal", capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=90, cwd=online._cli_workdir(),
                              env=online._cli_env(CODEX.provider),
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        server.shutdown()
    assert done.returncode == 0, done.stderr[-500:]
    assert len(requests) == 2, "the stand-in model's calls were not answered"
    assert "A made-up proposal" in requests[0]
    for private in ("Canonical second brain", "<skills_instructions>", "<cwd>"):
        assert private not in requests[0]
    outputs = [item for item in json.loads(requests[1])["input"] if str(item.get("type")).endswith("call_output")]
    assert [item["call_id"] for item in outputs] == ["c1", "c2", "c3"]
    for item in outputs:
        assert "disabled" in json.dumps(item) or "unsupported call" in json.dumps(item)
    assert SECRET not in requests[1] and "base64" not in json.dumps(outputs)
