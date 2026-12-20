"""ARBITER RULE FLOW (MAGI idea 8; owner, 2026-12-19): the Decision Explorer's DECISION tab shows ARBITER's fixed checks
in order, from the branch the vote recorded: passed, the one that decided, and those never reached."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import flet as ft
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.voting.rule_flow import BRANCHES, DECIDED, NONE_FOUND, NO_MAJORITY_BRANCHES, NOT_REACHED, PASSED, STAGES, rule_flow
from ui.components.decision_explorer import build_explorer
from ui.decision_inspection import decision_summary
from ui.themes.catalog import THEMES

TRIGGERS_ONLY = {"configured_majority_not_met", "domain_critical_risk_review_disabled",
                 "final_confidence_below_threshold", "domain_critical_evidence_starved"}


def walk(control):
    if control is None:
        return
    yield control
    for child in [getattr(control, "content", None), *(getattr(control, "controls", None) or [])]:
        if isinstance(child, ft.Control):
            yield from walk(child)


def find(control, role):
    return [c for c in walk(control) if isinstance(c.data, dict) and c.data.get("role") == role]


def test_every_branch_the_engine_can_end_on_is_in_the_flow() -> None:
    source = (ROOT / "core" / "voting" / "engine.py").read_text(encoding="utf-8")
    ends = set(re.findall(r'terminal_branch="([a-z_]+)"', source))
    ends |= set(re.findall(r'session_id, "([a-z_]+)"', source))
    ends |= set(re.findall(r'^\s+"([a-z_]+)",\s*$\s+classification_payload', source, re.M))
    for line in source.splitlines():
        if "branch = " in line or ("if decided else" in line and "classification_payload" in line):
            ends |= set(re.findall(r'"([a-z_]+)"', line))
    ends -= TRIGGERS_ONLY
    assert len(ends) >= 15, sorted(ends)
    assert ends == set(BRANCHES), (sorted(ends - set(BRANCHES)), sorted(set(BRANCHES) - ends))


@pytest.mark.parametrize("branch", sorted(BRANCHES))
def test_one_check_decides_and_the_order_holds(branch) -> None:
    flow = rule_flow(branch)
    states = [stage["state"] for stage in flow["stages"]]
    assert [stage["key"] for stage in flow["stages"]] == [key for key, _title, _asks in STAGES]
    at = states.index(DECIDED)
    assert states.count(DECIDED) == 1
    # 10.38.2: on the tie-break branches no majority was found, so MAJORITY shows "none" instead of passed.
    expected = [NONE_FOUND if key == "majority" and branch in NO_MAJORITY_BRANCHES else PASSED
                for key, _title, _asks in STAGES[:at]]
    assert states[:at] == expected
    assert all(state == NOT_REACHED for state in states[at + 1:])


def test_a_majority_verdict_passes_five_checks_and_skips_the_tie_break() -> None:
    flow = rule_flow("majority")
    assert flow["decided"] == "majority"
    assert [stage["state"] for stage in flow["stages"]] == [PASSED] * 5 + [DECIDED, NOT_REACHED]


def test_an_unknown_or_missing_branch_shows_no_flow() -> None:
    assert rule_flow("") is None
    assert rule_flow(None) is None
    assert rule_flow("something_new") is None


def test_the_summary_carries_the_recorded_branch() -> None:
    assert decision_summary({"verdict": "APPROVE", "terminal_branch": "majority"})["terminal_branch"] == "majority"
    assert decision_summary({"verdict": "APPROVE"})["terminal_branch"] == ""


@pytest.mark.parametrize("theme_key", sorted(THEMES))
def test_the_decision_tab_draws_the_flow_in_every_theme(theme_key) -> None:
    control = build_explorer(THEMES[theme_key], [], tab="DECISION", historical=True,
                             result={"verdict": "NO_CONSENSUS", "terminal_branch": "evidence_gate_no_consensus"})
    flow = find(control, "explorer_rule_flow")
    assert len(flow) == 1 and flow[0].data["decided"] == "evidence"
    stages = find(control, "explorer_rule_stage")
    assert [stage.data["stage"] for stage in stages] == [key for key, _title, _asks in STAGES]
    assert [stage.data["state"] for stage in stages].count(DECIDED) == 1
    text = " ".join(str(getattr(c, "value", "") or "") for c in walk(control))
    assert "Decided at EVIDENCE" in text


def test_an_older_record_without_a_branch_says_so() -> None:
    control = build_explorer(THEMES["military"], [], tab="DECISION", historical=True, result={"verdict": "APPROVE"})
    assert find(control, "explorer_rule_flow")[0].data["decided"] == ""
    assert not find(control, "explorer_rule_stage")
