"""10.6.1: CONSENSUS MCP agrees on the client's protocol version (owner, 1 Dec 2026: "Yes, fix it").

Msty Go showed "Connected using an older MCP version" because the server always answered 2024-11-05. The server
offers only tools with text results, which work the same in every version, so it now answers with the version the
client asks for when it knows it, and with the newest it knows otherwise.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from config.version import SYSTEM_VERSION
from integrations.mcp import consensus_mcp_server as server


def initialize(params):
    message = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
    if params is not None:
        message["params"] = params
    return server.handle_jsonrpc(message)["result"]


@pytest.mark.parametrize("version", ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"])
def test_a_known_version_is_answered_with_the_same_version(version):
    assert initialize({"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})[
        "protocolVersion"] == version


@pytest.mark.parametrize("params", [{"protocolVersion": "2099-01-01"}, {}, None])
def test_an_unknown_or_missing_version_gets_the_newest_the_server_knows(params):
    assert initialize(params)["protocolVersion"] == server.SUPPORTED_PROTOCOL_VERSIONS[0] == "2025-11-25"


def test_the_server_names_the_consensus_version_and_only_the_tools_capability():
    result = initialize({"protocolVersion": "2025-11-25"})
    assert result["serverInfo"]["version"] == SYSTEM_VERSION
    assert result["capabilities"] == {"tools": {"listChanged": False}}


def test_ping_is_answered():
    assert server.handle_jsonrpc({"jsonrpc": "2.0", "id": 7, "method": "ping"}) == {"jsonrpc": "2.0", "id": 7, "result": {}}


def test_a_memory_only_client_such_as_claude_still_connects_over_stdio(tmp_path):
    """The way Claude Code and Codex start it: handshake, ping and the tool list; no tool is called."""
    lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             {"jsonrpc": "2.0", "id": 2, "method": "ping"},
             {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}]
    done = subprocess.run([sys.executable, server.__file__, "--only", "memory", "--origin", "claude"],
                          input="\n".join(json.dumps(line) for line in lines) + "\n", capture_output=True, text=True,
                          timeout=60, env={**__import__("os").environ, "CONSENSUS_MCP_LOG": str(tmp_path / "mcp.log")})
    replies = {reply["id"]: reply for reply in map(json.loads, done.stdout.splitlines()) if "id" in reply}
    assert replies[1]["result"]["protocolVersion"] == "2025-06-18"
    assert replies[2]["result"] == {}
    assert {tool["name"] for tool in replies[3]["result"]["tools"]} == set(server.MEMORY_TOOLS)
