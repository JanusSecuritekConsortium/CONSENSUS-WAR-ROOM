"""10.38.1: the two minor fixes of the 19 Dec Codex review.

1. A system-log line that cannot be written (log held by another program, disk full) no longer stops a vote:
   `core.logging.log_event` is best-effort.
2. The ARBITER RULE FLOW no longer marks checks as passed that never ran: a denying majority skips REVIEW AND RISK
   and EVIDENCE, and a low-stakes approval can have the evidence gate waived.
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

from config.runtime import RuntimeConfig
from core import logging as system_logging
from core.voting.orchestrator import VotingOrchestrator
from core.voting.rule_flow import DECIDED, DENIAL_NOTE, NOT_REACHED, PASSED, SKIPPED, WAIVED, rule_flow
from integrations.msty.runtime import MstyRuntime
from monoliths.registry import DEFAULT_NODES
from ui.components.decision_explorer import build_explorer
from ui.decision_inspection import decision_summary
from ui.themes.catalog import THEMES


def _unwritable_log(tmp_path: Path) -> Path:
    # A folder where the log file should be: opening it for appending raises an OSError on Windows and Linux.
    path = tmp_path / "system.log"
    path.mkdir()
    return path


def test_a_log_line_that_cannot_be_written_is_dropped_quietly(tmp_path) -> None:
    with mock.patch.object(system_logging, "SYSTEM_LOG_PATH", _unwritable_log(tmp_path)):
        system_logging.log_event("x", {})
        system_logging.log_error("y", RuntimeError("boom"))


def test_a_disk_full_error_on_write_is_dropped_quietly(tmp_path) -> None:
    path = tmp_path / "system.log"

    def full(*_args, **_kwargs):
        raise OSError(28, "No space left on device")

    with mock.patch.object(system_logging, "SYSTEM_LOG_PATH", path), mock.patch.object(Path, "open", full):
        system_logging.log_event("x", {"a": 1})


def test_a_vote_finishes_while_the_system_log_cannot_be_written(tmp_path) -> None:
    with mock.patch.object(system_logging, "SYSTEM_LOG_PATH", _unwritable_log(tmp_path)):
        orchestrator = VotingOrchestrator(DEFAULT_NODES, MstyRuntime(RuntimeConfig(backend="mock")))
        votes = orchestrator.cast_votes("Should the team label the spare cable drawer?", "s1", "military",
                                        include_enrichment=False)
    assert orchestrator.complete
    assert len(votes) == 3


def _states(flow):
    return {stage["key"]: stage["state"] for stage in flow["stages"]}


def test_a_denying_majority_skips_review_and_evidence() -> None:
    states = _states(rule_flow("majority", "DENY"))
    assert states["review"] == SKIPPED and states["evidence"] == SKIPPED
    assert states["majority"] == DECIDED and states["tie_break"] == NOT_REACHED
    assert states["answers"] == states["classification"] == states["quorum"] == PASSED


def test_a_waived_evidence_gate_is_shown_as_waived() -> None:
    states = _states(rule_flow("majority", "APPROVE", ["low_stakes_evidence_gate_waived"]))
    assert states["evidence"] == WAIVED and states["review"] == PASSED and states["majority"] == DECIDED


def test_old_callers_with_only_the_branch_keep_the_old_result() -> None:
    flow = rule_flow("majority")
    assert [stage["state"] for stage in flow["stages"]] == [PASSED] * 5 + [DECIDED, NOT_REACHED]
    assert "note" not in flow
    assert [stage["state"] for stage in rule_flow("majority", "APPROVE")["stages"]] == [PASSED] * 5 + [DECIDED, NOT_REACHED]


def test_a_denial_decided_elsewhere_is_unchanged() -> None:
    # Only a denying majority skips the checks; a priority tie-break denial went through them.
    assert SKIPPED not in _states(rule_flow("tie_break_priority", "DENY")).values()


def test_a_majority_short_of_confidence_says_a_denial_skips_two_checks() -> None:
    flow = rule_flow("confidence_threshold_final", "NO_CONSENSUS")
    assert flow["note"] == DENIAL_NOTE
    assert SKIPPED not in _states(flow).values()


def test_the_summary_carries_the_review_triggers() -> None:
    summary = decision_summary({"verdict": "APPROVE", "review_triggers": ["low_stakes_evidence_gate_waived", "", None]})
    assert summary["review_triggers"] == ["low_stakes_evidence_gate_waived"]
    assert decision_summary({})["review_triggers"] == []


def _walk(control):
    if control is None:
        return
    yield control
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            yield from _walk(child)


def _role(control, role):
    return [c for c in _walk(control) if isinstance(c.data, dict) and c.data.get("role") == role]


@pytest.mark.parametrize("theme_key", sorted(THEMES))
def test_the_decision_tab_draws_skipped_and_waived_checks(theme_key) -> None:
    denied = build_explorer(THEMES[theme_key], [], tab="DECISION", historical=True,
                            result={"verdict": "DENY", "terminal_branch": "majority"})
    stages = {c.data["stage"]: c for c in _role(denied, "explorer_rule_stage")}
    assert stages["review"].data["state"] == SKIPPED and stages["evidence"].data["state"] == SKIPPED
    assert stages["review"].content.value == "– REVIEW AND RISK (skipped)"
    waived = build_explorer(THEMES[theme_key], [], tab="DECISION", historical=True,
                            result={"verdict": "APPROVE", "terminal_branch": "majority",
                                    "review_triggers": ["low_stakes_evidence_gate_waived"]})
    evidence = next(c for c in _role(waived, "explorer_rule_stage") if c.data["stage"] == "evidence")
    assert evidence.data["state"] == WAIVED and evidence.content.value == "~ EVIDENCE (waived)"


def test_the_decision_tab_shows_the_denial_note() -> None:
    control = build_explorer(THEMES["military"], [], tab="DECISION", historical=True,
                             result={"verdict": "NO_CONSENSUS", "terminal_branch": "confidence_threshold_final"})
    notes = _role(control, "explorer_rule_note")
    assert len(notes) == 1 and notes[0].value == DENIAL_NOTE
