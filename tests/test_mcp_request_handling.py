"""Shared MCP transport contracts, without live data, models or tool side effects."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from integrations.mcp import consensus_mcp_server as server


@pytest.fixture(autouse=True)
def isolated_server(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "MCP_LOG_PATH", tmp_path / "mcp.jsonl")
    monkeypatch.setattr(server, "ONLY_TOOLS", None)
    monkeypatch.setattr(server, "FORCED_ORIGIN", None)


def request(method, **params):
    return {"jsonrpc": "2.0", "id": "test", "method": method, "params": params}


@pytest.mark.parametrize("message", [None, [], 7, "text", {},
    {"jsonrpc": "1.0", "id": 1, "method": "ping"},
    {"jsonrpc": "2.0", "id": 1, "method": []},
    {"jsonrpc": "2.0", "id": [], "method": "ping"},
    {"jsonrpc": "2.0", "id": True, "method": "ping"},
    {"jsonrpc": "2.0", "id": None, "method": "ping"},
])
def test_invalid_envelopes_return_invalid_request(message):
    response = server.handle_jsonrpc(message)
    assert response["error"]["code"] == -32600
    assert response["jsonrpc"] == "2.0"


@pytest.mark.parametrize("params", [[], "text", False, {"name": []},
    {"name": "probe", "arguments": []}, {"name": "probe", "arguments": False},
    {"name": "probe", "arguments": None}, {},
])
def test_invalid_call_params_never_reach_a_handler(monkeypatch, params):
    calls = []
    monkeypatch.setitem(server.TOOL_HANDLERS, "probe", lambda args: calls.append(args) or {})
    response = server.handle_jsonrpc({**request("tools/call"), "params": params})
    assert response["id"] == "test"
    assert response["error"]["code"] == -32602
    assert calls == []


def test_unknown_methods_and_hidden_tools_have_protocol_errors(monkeypatch):
    assert server.handle_jsonrpc(request("does/not/exist"))["error"]["code"] == -32601
    assert server.handle_jsonrpc(request("tools/call", name="missing"))["error"]["code"] == -32602
    monkeypatch.setattr(server, "ONLY_TOOLS", set())
    response = server.handle_jsonrpc(request("tools/call", name="aurelius_memory_remember"))
    assert response["error"]["code"] == -32602


def test_zero_request_id_is_answered_and_missing_arguments_default_to_an_object(monkeypatch):
    monkeypatch.setitem(server.TOOL_HANDLERS, "probe", lambda args: {"arguments": args})
    response = server.handle_jsonrpc({**request("tools/call", name="probe"), "id": 0})
    assert response["id"] == 0
    assert json.loads(response["result"]["content"][0]["text"]) == {"arguments": {}}


@pytest.mark.parametrize("method", ["ping", "notifications/initialized", "tools/call"])
def test_notifications_have_no_reply_or_tool_side_effects(monkeypatch, method):
    calls = []
    monkeypatch.setitem(server.TOOL_HANDLERS, "probe", lambda args: calls.append(args) or {})
    notification = request(method, name="probe")
    del notification["id"]
    assert server.handle_jsonrpc(notification) is None
    assert calls == []


def test_tool_failure_is_an_mcp_error_and_logs_do_not_copy_its_details(monkeypatch):
    detail = "synthetic-private-content"

    def fail(_args):
        raise RuntimeError(detail)

    monkeypatch.setitem(server.TOOL_HANDLERS, "probe", fail)
    response = server.handle_jsonrpc(request("tools/call", name="probe"))
    assert response["id"] == "test"
    assert response["result"]["isError"] is True
    assert detail in response["result"]["content"][0]["text"]
    assert detail not in server.MCP_LOG_PATH.read_text(encoding="utf-8")


def test_internal_errors_are_generic_and_do_not_log_exception_contents(monkeypatch):
    def fail():
        raise RuntimeError("synthetic-private-content")

    monkeypatch.setattr(server, "visible_tools", fail)
    response = server.handle_jsonrpc(request("tools/list"))
    assert response["error"] == {"code": -32603, "message": "Internal error"}
    assert "synthetic-private-content" not in server.MCP_LOG_PATH.read_text(encoding="utf-8")


def test_stdio_recovers_after_bad_input_and_only_answers_requests(monkeypatch):
    calls = []
    monkeypatch.setitem(server.TOOL_HANDLERS, "probe", lambda args: calls.append(args) or {"ok": True})
    lines = ["{bad-json", "null", json.dumps({"jsonrpc": "2.0", "method": "ping"}),
             json.dumps(request("tools/call", name="probe")), json.dumps(request("ping"))]
    output = io.StringIO()
    monkeypatch.setattr(server.sys, "stdin", io.StringIO("\n".join(lines) + "\n"))
    monkeypatch.setattr(server.sys, "stdout", output)
    server.serve_stdio()
    responses = [json.loads(line) for line in output.getvalue().splitlines()]
    assert len(responses) == 4
    assert [r["error"]["code"] for r in responses[:2]] == [-32700, -32600]
    assert json.loads(responses[2]["result"]["content"][0]["text"]) == {"ok": True}
    assert responses[3]["result"] == {}
    assert calls == [{}]


def test_hermes_uses_shared_memory_with_its_own_origin_and_private_filter(monkeypatch):
    from integrations.msty import aurelius_memory as memory
    calls = []

    class Memory:
        def recall(self, query, **kwargs):
            calls.append(("recall", kwargs))
            return {"facts": []}

        def remember(self, key, value, origin, private=None):
            calls.append(("remember", origin))
            return {"saved": True}

    monkeypatch.setattr(server, "_shared_memory", lambda: Memory())
    server.configure("memory", "hermes")
    server.call_tool("aurelius_memory_recall", {})
    server.call_tool("aurelius_memory_remember", {"key": "tea", "value": "Earl Grey", "origin": "desktop"})
    assert calls == [("recall", {"include_private": False}), ("remember", "hermes")]
    assert "hermes" in memory.ORIGINS


def test_hermes_entry_point_offers_the_same_tools_over_stdio_without_calling_them(tmp_path):
    entry = Path(server.__file__).with_name("hermes_mcp_server.py")
    lines = [request("initialize", protocolVersion="2025-11-25"),
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             {**request("tools/list"), "id": 2}, {**request("ping"), "id": 3}]
    done = subprocess.run([sys.executable, str(entry)],
        input="\n".join(json.dumps(line) for line in lines) + "\n", text=True,
        capture_output=True, timeout=30,
        env={**os.environ, "CONSENSUS_MCP_LOG": str(tmp_path / "hermes-mcp.jsonl")})
    assert done.returncode == 0, done.stderr
    replies = [json.loads(line) for line in done.stdout.splitlines()]
    assert len(replies) == 3
    assert replies[0]["result"]["protocolVersion"] == "2025-11-25"
    tools = replies[1]["result"]["tools"]
    assert {tool["name"] for tool in tools} == {tool["name"] for tool in server.TOOLS}
    assert all("origin" not in tool["inputSchema"].get("properties", {})
        for tool in tools if tool["name"] in server.MEMORY_TOOLS)
    assert "explicitly said yes" in next(tool["description"] for tool in tools
        if tool["name"] == "aurelius_memory_recall_private")
    assert replies[2]["result"] == {}
