"""10.38.2: the three minor fixes of the 20 Dec Codex review.

1. A desktop runtime-log line that cannot be written no longer stops a vote: `log_war_room_runtime` is best-effort.
2. The ARBITER RULE FLOW no longer shows MAJORITY as passed when the vote went to the tie-break: it shows "(none)".
3. The stricter long-brief rule of 10.38.0 applies to archive briefs only; news items keep the old rule.
"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest import mock

import flet as ft
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.data_sources.rss_backbone import RssIntelligenceBackbone
from core.voting.relevance import LONG_BRIEF_KEY_WORDS, key_words, materially_related
from core.voting.rule_flow import DECIDED, NONE_FOUND, PASSED, rule_flow
from ui import war_room_runtime
from ui.components.decision_explorer import build_explorer
from ui.themes.catalog import THEMES


# 1. The runtime log is best-effort.

def _unwritable_log(tmp_path: Path) -> Path:
    path = tmp_path / "war_room_runtime.log"
    path.mkdir()  # a folder where the log file should be: opening it for appending raises an OSError
    return path


def test_a_runtime_log_line_that_cannot_be_written_is_dropped(tmp_path) -> None:
    with mock.patch.object(war_room_runtime, "WAR_ROOM_RUNTIME_LOG_PATH", _unwritable_log(tmp_path)):
        war_room_runtime.log_war_room_runtime("x", {"a": 1})


def test_a_held_runtime_log_does_not_stop_a_state_change(tmp_path) -> None:
    def held(*_args, **_kwargs):
        raise PermissionError(13, "The file is used by another process")

    states = {"BELLATOR": "IDLE"}
    timeline: list = []
    with mock.patch.object(war_room_runtime, "WAR_ROOM_RUNTIME_LOG_PATH", tmp_path / "runtime.log"), \
            mock.patch.object(Path, "open", held):
        war_room_runtime.transition_state(states, "BELLATOR", "thinking", timeline, "thinking")
    assert states["BELLATOR"] == "THINKING"
    assert timeline


def test_the_runtime_log_still_writes_when_it_can(tmp_path) -> None:
    path = tmp_path / "logs" / "runtime.log"
    with mock.patch.object(war_room_runtime, "WAR_ROOM_RUNTIME_LOG_PATH", path):
        war_room_runtime.log_war_room_runtime("x", {"a": 1})
    assert '"event_type": "x"' in path.read_text(encoding="utf-8")


# 2. MAJORITY shows "(none)" on the tie-break branches.

def _states(flow) -> dict:
    return {stage["key"]: stage["state"] for stage in flow["stages"]}


@pytest.mark.parametrize("branch", ["tie_break_priority", "tie_break_all_abstain"])
def test_the_tie_break_branches_show_no_majority(branch) -> None:
    states = _states(rule_flow(branch))
    assert states["majority"] == NONE_FOUND
    assert states["tie_break"] == DECIDED
    assert states["evidence"] == PASSED


def test_a_majority_branch_is_unchanged() -> None:
    states = _states(rule_flow("majority", "APPROVE"))
    assert states["majority"] == DECIDED
    assert NONE_FOUND not in states.values()
    assert NONE_FOUND not in _states(rule_flow("configured_majority_no_consensus")).values()


def _walk(control):
    if control is None:
        return
    yield control
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            yield from _walk(child)


@pytest.mark.parametrize("theme_key", sorted(THEMES))
def test_the_decision_tab_draws_no_majority(theme_key) -> None:
    control = build_explorer(THEMES[theme_key], [], tab="DECISION", historical=True,
                             result={"verdict": "APPROVE", "terminal_branch": "tie_break_priority"})
    stage = next(c for c in _walk(control) if isinstance(c.data, dict)
                 and c.data.get("role") == "explorer_rule_stage" and c.data.get("stage") == "majority")
    assert stage.data["state"] == NONE_FOUND
    assert stage.content.value == "✗ MAJORITY (none)"
    assert stage.tooltip == "No majority: the vote went to the tie-break"


# 3. News keeps the old rule.

FILLER = " ".join(f"{chr(97 + i // 26)}{chr(97 + i % 26)}qvxk" for i in range(LONG_BRIEF_KEY_WORDS + 10))
QUERY = "Should insurers raise premiums after renewed attacks on Red Sea shipping lanes?"
LONG_ITEM = {"title": "Market wrap", "source": "Wire", "url": "https://example.org/a", "excerpt": f"Shipping costs rose. {FILLER} Several attacks were reported."}


def test_the_long_item_has_two_separated_shared_words() -> None:
    assert len(key_words(LONG_ITEM["excerpt"])) >= LONG_BRIEF_KEY_WORDS
    assert not materially_related(LONG_ITEM, QUERY)  # as an archive brief it is still left out


def test_a_long_news_item_keeps_the_old_rule() -> None:
    assert materially_related(LONG_ITEM, QUERY, long_rule=False)
    assert not materially_related({"title": "Weather", "excerpt": FILLER}, QUERY, long_rule=False)


class _Store:
    def sync_sources(self, _feeds) -> None:
        pass

    def search(self, _query, *, taxonomy_tags=None, limit=0):
        return [dict(LONG_ITEM)]


def test_the_news_search_keeps_a_long_news_item() -> None:
    backbone = RssIntelligenceBackbone({"feeds": []}, store=_Store())
    result = backbone.build_packet(QUERY)
    assert result["item_count"] == 1
