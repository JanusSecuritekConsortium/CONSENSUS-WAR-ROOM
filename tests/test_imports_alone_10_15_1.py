"""10.15.1: every module a scheduled job or a tool loads first must import on its own.

10.15.0 imported core.voting.relevance at the top of core/data_sources/rss_backbone.py. Loading core.voting loads the
orchestrator, which loads rss_backbone again while it is still half-loaded, so `tools/poll_rss_feeds.py` (the
2-hourly "News feeds refresh" job) failed at import and BELLATOR's news stopped updating. The tests had not noticed:
inside one test run something else always loaded core.voting first. Each module here is imported in a new Python.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

LOADED_FIRST = [
    # What the Windows scheduled jobs under \CONSENSUS\ start (each module only defines main() at import).
    "tools.poll_rss_feeds",                      # News feeds refresh, every 2 hours
    "tools.backup_private_data",                 # Weekly data backup
    "integrations.attention.backup",             # Attention scan and briefings (backup)
    "integrations.msty.game_mode",               # AURELIUS game mode
    "integrations.msty.memory_learning",         # Aurelius memory learning
    "integrations.msty.personal.voice_watchdog",
    # Tools and library modules a caller may load first.
    "tools.runtime_snapshot", "tools.vote_timing",
    "tools.export_runtime_bundle",
    "core.data_sources.rss_backbone",
    "core.data_sources.rss_store",
    "core.intelligence.bellator_context_builder",
    "core.intelligence.feed_health",
    "core.intelligence.world_events",
    "core.memory.context",
    "core.voting.relevance",
    "core.voting.decision_points",
    "core.knowledge.ghostnotes", "core.scheduled_jobs",
    "integrations.mcp.tribunal_job",
    "integrations.mcp.consensus_mcp_server",
]


@pytest.mark.parametrize("module", LOADED_FIRST)
def test_the_module_imports_on_its_own(module):
    done = subprocess.run([sys.executable, "-c", f"import {module}"], cwd=ROOT, capture_output=True, text=True,
                          timeout=180)
    assert done.returncode == 0, done.stderr[-1500:]
