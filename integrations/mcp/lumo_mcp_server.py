"""Lumo's stdio entry point for the existing shared CONSENSUS MCP backend (owner, 24 Dec 2026).

Lumo runs on Proton's servers and approves tool calls by itself unless told otherwise, so it is offered only
LUMO_TOOLS: reading, never private facts, and nothing that saves, sends or starts anything.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.mcp import consensus_mcp_server as server


def main() -> None:
    server.main(["--only", ",".join(server.LUMO_TOOLS), "--origin", "lumo"])


if __name__ == "__main__":
    main()
