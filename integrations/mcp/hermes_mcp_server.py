"""Hermes stdio entry point for the existing shared CONSENSUS MCP backend.

Keep one implementation, tool catalog and store. Hermes may use cloud models,
so ordinary memory recall hides private facts and private recall needs consent.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.mcp import consensus_mcp_server as server


def main() -> None:
    server.main(["--origin", "hermes"])


if __name__ == "__main__":
    main()
