"""Pictures of the War Room for the project's description (docs/screenshots/).

Every picture is staged in memory from example data: the mock backend, no real vote, no decision history, no
archive, no personal data. Nothing is saved anywhere except the pictures.

    python tools/capture_doc_screenshots.py --list            # the scenes, in the order of the docs page
    python tools/capture_doc_screenshots.py --check           # build every scene in memory; no window opens
    python tools/capture_doc_screenshots.py --all             # one window per scene, saved as PNG
    python tools/capture_doc_screenshots.py theme-eva vote-2-deliberating

Opening windows takes over the screen for a few seconds per scene: run it only when the owner is away from the
PC or has said yes (see the project's visual-check rules).
"""
from __future__ import annotations

import argparse
import ctypes
import getpass
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, Iterable, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUTPUT_DIR = ROOT / "docs" / "screenshots"
WINDOW_TITLE = "CONSENSUS War Room"
WINDOW_SIZE = (1900, 1030)  # nearly a maximised window on a 1920 x 1080 screen, kept fully on screen

PROPOSAL = ("Run a 90-day pilot that moves the town library's card catalogue to an open-source digital catalogue. "
            "The paper catalogue stays in place as a backup, and the pilot ends early if lending figures fall.")
EXAMPLE_SESSION = "example-0003"
EXAMPLE_TIME = "2026-12-12T10:16:40"


# ---- example data -----------------------------------------------------------------------------------------------

def example_votes(nodes) -> Dict[str, Any]:
    from core.models import Vote, VoteValue

    def vote(agent: str, value, confidence: float, reasoning: str, claim: str, objection: str, change: str,
             risks=(), conditions=(), suggestions=(), peers=(), seconds: float = 0.0) -> Vote:
        return Vote(node_key=agent, role=nodes[agent].role, vote=value, confidence=confidence, reasoning=reasoning,
                    evidence_quality=0.7, risks=list(risks), conditions=list(conditions),
                    suggestions=list(suggestions), model=nodes[agent].model, response_time=seconds,
                    timestamp=EXAMPLE_TIME, backend="mock",
                    argument={"claim": claim, "strongest_objection": objection, "change_condition": change},
                    peer_responses=[{"stance": s, "peer": p, "reason": r} for s, p, r in peers])

    return {
        "RATIONALIS": vote(
            "RATIONALIS", VoteValue.APPROVE, 0.84,
            "The pilot is small, time-limited and fully reversible: the paper catalogue stays, so a failure costs "
            "staff time but loses no records.",
            "A 90-day pilot gives measured lending and search figures instead of opinions.",
            "Staff must keep two catalogues in step during the pilot.",
            "Lending falls by more than a tenth in the first month.",
            risks=["Double entry while both catalogues run."],
            conditions=["Report lending and search figures every 30 days."], seconds=41.2),
        "AETERNUM": vote(
            "AETERNUM", VoteValue.APPROVE, 0.78,
            "Libraries that moved step by step, with the old system kept running, rarely lost readers. The backup "
            "catalogue is what makes this safe.",
            "Keeping the paper catalogue preserves the library's memory whatever the outcome.",
            "Older readers may find the digital catalogue harder to use.",
            "No volunteer help desk is available during opening hours.",
            conditions=["Offer a help desk for readers during the pilot."],
            suggestions=["Ask readers for feedback cards at the desk."],
            peers=[("support", "RATIONALIS", "The 30-day figures give a clear stopping rule.")], seconds=63.8),
        "BELLATOR": vote(
            "BELLATOR", VoteValue.APPROVE, 0.74,
            "The main risk is the reader data in the new system. Open-source software with local hosting keeps "
            "that data in the library's hands.",
            "Local hosting avoids sending reader records to an outside company.",
            "A misconfigured server could expose borrowing records.",
            "The catalogue would have to be hosted outside the library.",
            risks=["Reader records on a new server."],
            conditions=["Back up the catalogue nightly and restrict staff accounts."],
            peers=[("support", "AETERNUM", "The paper backup also covers an outage.")], seconds=52.5),
    }


def example_result(theme_key: str, nodes):
    from core.models import FinalVerdict, TribunalResult

    votes = example_votes(nodes)
    return TribunalResult(
        query=PROPOSAL, verdict=FinalVerdict.APPROVE, confidence=0.81,
        reason=("All three voters approve. The pilot is limited to 90 days, keeps the paper catalogue as a backup "
                "and stops early on falling lending figures. Conditions: monthly figures, a reader help desk, "
                "nightly backups and restricted staff accounts."),
        votes=votes, vote_distribution={"APPROVE": 3}, quorum_met=True, review_triggers=[],
        session_id=EXAMPLE_SESSION, theme=theme_key, timestamp=EXAMPLE_TIME, deliberation_complete=True,
        simulation=True)


def earlier_results(theme_key: str):
    """Two earlier example decisions for the DIRECTORATE, so its report roll is not empty."""
    from core.models import FinalVerdict, TribunalResult

    return [
        TribunalResult(query="Replace the volunteer rota spreadsheet with a shared calendar for the community garden open day.",
                       verdict=FinalVerdict.APPROVE, confidence=0.88,
                       reason="Cheap, easy to undo and already used by most volunteers.", votes={},
                       vote_distribution={"APPROVE": 3}, quorum_met=True, review_triggers=[],
                       session_id="example-0001", theme=theme_key, timestamp="2026-12-10T18:02:11", simulation=True),
        TribunalResult(query="Sign a five-year printer leasing contract for the community centre office.",
                       verdict=FinalVerdict.DENY, confidence=0.71,
                       reason="Five years is too long a commitment for the office's falling print volume.", votes={},
                       vote_distribution={"DENY": 2, "APPROVE": 1}, quorum_met=True, review_triggers=[],
                       session_id="example-0002", theme=theme_key, timestamp="2026-12-11T09:40:57", simulation=True),
    ]


def example_world_map() -> Dict[str, Any]:
    events = [
        ("feed", 7.5, "MARITIME", "Shipping lane incident, Red Sea", 15.5, 41.5),
        ("feed", 6.2, "CYBER", "Port logistics outage, North Sea coast", 53.5, 6.0),
        ("news", 8.1, "MILITARY", "Naval exercise, South China Sea", 14.0, 114.0),
        ("news", 6.9, "PROTEST", "Transport strike, Western Europe", 48.8, 2.3),
        ("news", 5.4, "DIPLOMACY", "Border talks, Central Asia", 41.3, 69.2),
        ("news", 7.2, "MILITARY", "Air patrols, Korean peninsula", 38.3, 127.5),
        ("news", 4.1, "ECONOMY", "Grain export delay, Black Sea", 46.5, 30.7),
        ("news", 3.6, "AID", "Flood relief convoy, Horn of Africa", 2.0, 45.3),
        ("news", 5.9, "PROTEST", "Fuel price protest, Andes", -12.0, -77.0),
        ("news", 2.8, "DIPLOMACY", "Trade forum, Southeast Asia", 1.3, 103.8),
        ("news", 6.4, "MARITIME", "Fishing fleet dispute, East China Sea", 29.0, 125.0),
        ("news", 3.2, "ECONOMY", "Mine closure, Southern Africa", -26.2, 28.0),
    ]
    points = [{"layer": layer, "severity": severity, "event_type": kind, "place": place, "lat": lat, "lon": lon,
               "summary": "Example event for the documentation"} for layer, severity, kind, place, lat, lon in events]
    return {"points": points, "feed_count": 2, "news_count": len(points) - 2, "news_status": "example data",
            "news_fetched_at": "2026-12-12T09:30:00"}


def example_provider_status(nodes) -> Dict[str, Any]:
    from config.names import TRIBUNAL_AGENT_IDS

    required = {agent: nodes[agent].model for agent in TRIBUNAL_AGENT_IDS if agent in nodes}
    report = [{"agent_id": agent, "required_model": model, "resolved_model": model, "status": "ready"}
              for agent, model in required.items()]
    provider = {
        "status": "ready", "backend": "mock", "active_backend": "mock", "requested_backend": "mock",
        "base_url": None, "latency_ms": 0, "models": list(required.values()), "model_count": len(required),
        "missing_required_models": {}, "required_models": required, "resolved_required_models": required,
        "model_status": {agent: "ready" for agent in required}, "model_availability_report": report,
        "health_endpoint": {"valid": True, "reason": "example data (mock backend)"},
        "mock_fallback_enabled": True, "strict_provider_mode": False,
    }
    return {"status": "ready", "provider": provider, "fallback_enabled": False, "strict_provider_mode": False}


def example_telemetry() -> Dict[str, Any]:
    return {
        "status": "READY", "timestamp": EXAMPLE_TIME, "source": "example",
        "latest": {"cpu": {"percent": 18.0}, "ram": {"percent": 41.0}, "disk": {"percent": 37.0},
                   "gpu": {"status": "ready", "usage_percent": 22.0, "vram_percent": 48.0, "temperature_c": 51.0}},
        "history": {"cpu": [12.0, 15.0, 22.0, 18.0, 16.0, 18.0], "ram": [39.0, 40.0, 41.0, 41.0],
                    "gpu": [10.0, 35.0, 60.0, 22.0]},
    }


# ---- the state of each scene ------------------------------------------------------------------------------------

def base_state(theme_key: str):
    """An idle War Room with example data only; never reads the owner's history, archive or settings."""
    from config.names import ARBITER, TRIBUNAL_AGENT_IDS
    from config.nodes import DEFAULT_NODES
    from config.runtime import RuntimeConfig
    from ui.flet_app import GuiState, ambient_message, append_timeline, refresh_telemetry_for_gui

    config = RuntimeConfig(theme=theme_key, startup_theme=theme_key, backend="mock")
    nodes = dict(DEFAULT_NODES)
    state = GuiState(theme_key=theme_key, config=config, nodes=nodes, window_mode="maximized")
    state.provider_status = example_provider_status(nodes)
    state.memory_status = "AVAILABLE"
    state.session_memory_status = "ACTIVE"
    state.context_retrieval_status = "NONE"
    state.monolith_statuses = {**{agent: "ONLINE" for agent in TRIBUNAL_AGENT_IDS}, ARBITER: "ONLINE"}
    state.directorate_animation = True
    state.reduced_motion = False
    state.telemetry_snapshot = example_telemetry()
    try:
        refresh_telemetry_for_gui(state)
    except Exception:
        pass
    state.telemetry_snapshot = example_telemetry()  # never the PC's own figures
    state.heartbeat_text = ambient_message(theme_key, 0)
    state.timeline_events = [
        append_timeline([], "SYSTEM", f"{state.theme.display_name} interface online")[0],
        "[10:12:03] PROVIDER example models ready (mock backend)",
    ]
    state.logs = ["[10:12:01] War Room started with example data", "[10:12:03] Three voters online"]
    state.runtime_snapshot_cache = {
        "health_badge": {"label": "READY", "color_role": "primary"},
        "integrity_status": {"status": "CLEAN"},
        "visual_review": {"path": "--", "pending_count": 0, "action_required_count": 0},
        "voice_status": {"status": "READY", "backend": "example voice",
                         "last_voice_announcement": {"proposal_id": EXAMPLE_SESSION, "terminal_state": "APPROVE",
                                                     "status": "played"}},
        "data_sources_status": {"status": "READY", "enabled_sources": ["example news feed", "example archive"]},
        "proposal_history_status": {"recent_count": 3, "last_proposal_id": EXAMPLE_SESSION},
        "proposal_lifecycle_summary": {"decided_total": 3, "no_consensus_total": 0, "escalated_total": 0,
                                       "error_total": 0},
        "latest_verdict_export": {"latest_json": "exports/verdict_example-0003.json"},
        "latest_dossier_export": {"latest_json": "exports/dossier_example-0003.json"},
    }
    state.operator_status = "OPERATOR READY"
    for component in ("CONFIG", "INTERFACE", "PROVIDER", "MEMORY", "AURELIUS", "SCHEDULED JOBS"):
        state.directorate.emit(component, "STARTUP_CHECK", "AVAILABLE", CHECK_TEXT[component], check=True)
    return state


CHECK_TEXT = {
    "CONFIG": "Runtime configuration loaded",
    "INTERFACE": "War Room interface ready",
    "PROVIDER": "Example models ready (mock backend)",
    "MEMORY": "Local decision/session stores readable",
    "AURELIUS": "Local runtime constructed; agent enabled: True; voice input: True; TTS: True",
    "SCHEDULED JOBS": "All scheduled jobs ran on time",
}


def with_history(state, *, current: bool = True, world_map: bool = True):
    """Earlier example decisions in the logs and the DIRECTORATE; optionally the finished example vote."""
    from ui.flet_app import _vote_detail

    for result in earlier_results(state.theme_key):
        state.directorate.record_decision(result)
    state.recent_decisions = [f"{r.session_id} {r.verdict.value} {r.query[:60]}" for r in earlier_results(state.theme_key)]
    if world_map:
        state.world_map_data = example_world_map()
    if current:
        result = example_result(state.theme_key, state.nodes)
        state.current_result = result
        state.current_proposal = result.query
        state.directorate.record_decision(result)
        state.recent_decisions.append(f"{result.session_id} {result.verdict.value} {result.query[:60]}")
        state.lifecycle_state = "EXPORT_READY"
        state.displayed_synthesis = result.reason
        state.displayed_confidence = result.confidence
        state.consensus_locked = True
        state.convergence_percent = 100.0
        state.prior_decisions_used = 2
        state.context_summary = "2 earlier example decisions used as context"
        state.monolith_statuses.update({agent: vote.vote.value for agent, vote in result.votes.items()})
        state.monolith_vote_details = {agent: _vote_detail(vote) for agent, vote in result.votes.items()}
        state.phase_durations = {"CLASSIFYING": 2.1, "DISPATCHING": 0.4, "ANALYZING": 157.5, "DELIBERATING": 214.0,
                                 "SYNTHESIZING": 18.2}
        state.reasoning_stream = ["Round 1/3: assessment", "RATIONALIS assessment: APPROVE",
                                  "AETERNUM assessment: APPROVE", "BELLATOR assessment: APPROVE",
                                  "Round 2/3: critique", "ARBITER synthesis: APPROVE"]
        state.timeline_events.append(f"[10:16:40] ARBITER verdict {result.verdict.value} ({result.session_id})")
    return state


def scene_theme(theme_key: str) -> Callable[[], Any]:
    def build():
        state = with_history(base_state(theme_key))
        state.directorate_collapsed = False
        return state
    return build


def scene_proposal():
    state = with_history(base_state("military"), current=False)
    state.proposal_input_text = PROPOSAL
    state.watch_deliberation = True
    return state


def _deliberating(theme_key: str):
    from config.names import ARBITER
    from ui.components import activity_clock
    from ui.deliberation import assessment_record

    state = with_history(base_state(theme_key), current=False)
    votes = example_votes(state.nodes)
    state.current_proposal = PROPOSAL
    state.lifecycle_state = "ANALYZING"
    state.deliberation_viewer_open = True
    state.deliberation_round = "Round 1/3: assessment"
    state.monolith_statuses.update({"RATIONALIS": "APPROVE", "AETERNUM": "WAITING", "BELLATOR": "ONLINE",
                                    ARBITER: "ONLINE"})
    state.deliberation_records = [assessment_record(votes["RATIONALIS"], 1, "assessment", simulation=True)]
    state.deliberation_pending = {"AETERNUM": "round 1 / assessment | Waiting for provider (queue, model load or "
                                              "prompt preparation)"}
    # The clock is set when the window opens (time.monotonic of that process): 2 min 17 s of 15 min used.
    state.deliberation_clocks = {"AETERNUM": activity_clock.Clock(-137.37, 900.0)}
    state.submission_message = "AETERNUM: Waiting for provider (queue, model load or prompt preparation)."
    return state


def scene_deliberating():
    return _deliberating("military")


def scene_deliberating_magi():
    return _deliberating("eva")


def scene_board_verdict():
    from ui.deliberation import assessment_record

    state = with_history(base_state("military"))
    votes = state.current_result.votes
    state.deliberation_viewer_open = True
    state.deliberation_round = "Round 3/3: revision"
    state.deliberation_records = [assessment_record(votes[a], 1, "assessment", simulation=True) for a in votes]
    return state


def scene_verdict():
    state = with_history(base_state("military"))
    return state


def scene_explorer():
    """Decision Explorer (10.36.0) on the example vote: the evidence pane, with one voter's assessment open."""
    state = scene_board_verdict()
    state.deliberation_viewer_open = False
    state.explorer_open = True
    state.explorer_tab = "EVIDENCE"
    state.explorer_selection = "agent:RATIONALIS"
    return state


def scene_explorer_decision():
    """The DECISION tab (10.38.0): the verdict and ARBITER RULE FLOW. The example vote is three approvals, which the
    engine records as decided by the majority."""
    state = scene_explorer()
    state.explorer_tab = "DECISION"
    state.explorer_selection = ""
    state.current_result.terminal_branch = state.current_result.terminal_branch or "majority"
    return state


def scene_cable():
    state = with_history(base_state("military"))
    state.directorate_cable = True
    return state


def scene_directorate():
    from core.directorate import Directorate

    state = with_history(base_state("military"))
    state.directorate = Directorate()  # only the full example report, so the roll opens on a complete one
    state.directorate.record_decision(state.current_result)
    state.directorate_open = True
    return state


def scene_system_checks():
    state = base_state("military")
    state.directorate_boot_open = True
    return state


def scene_world_map():
    state = with_history(base_state("military"), current=False)
    state.world_map_open = True
    return state


def scene_talk():
    from core.monolith_chat import ChatTurn

    state = with_history(base_state("military"), current=False)
    state.talk_open = True
    state.talk_agent = "RATIONALIS"
    turns = [
        ChatTurn("OWNER", "In two sentences: what makes a pilot project worth running?", at="10:21"),
        ChatTurn("RATIONALIS", "A pilot is worth running when it answers a question you cannot settle by argument, "
                 "at a cost you can afford to lose. Fix the measure and the stopping rule before it starts, so the "
                 "result decides and not the mood.", model=state.nodes["RATIONALIS"].model, at="10:21"),
        ChatTurn("OWNER", "And the most common mistake?", at="10:22"),
        ChatTurn("RATIONALIS", "Changing the success measure halfway through. Then every result can be read as a "
                 "success and the pilot proves nothing.", model=state.nodes["RATIONALIS"].model, at="10:22"),
    ]
    state.talk_conversations = {"RATIONALIS": SimpleNamespace(conversation_id="talk-example", turns=turns)}
    state.talk_draft = "Which figure would you watch first?"
    return state


def scene_online_voters():
    state = base_state("military")
    state.online_voters_open = True
    state.online_voter_tests = {"RATIONALIS": "Test answer received in 4.2 s"}
    return state


def scene_diagnostics():
    state = with_history(base_state("military"))
    state.diagnostics_drawer_open = True
    return state


def scene_command_palette():
    state = with_history(base_state("military"))
    state.command_palette_open = True
    return state


@dataclass(frozen=True)
class Scene:
    name: str
    build: Callable[[], Any]
    caption: str
    # A screen drawn over the main screen is cut out on its own (owner, 12 Dec 2026: "each screen separately,
    # not all mashed together"): its box in the window, from the window's inside width and height.
    crop: Callable[[int, int], tuple[int, int, int, int]] | None = None
    # A screen that moves is taken at a moment when this holds (10.27.2: the MAGI board, lit amber).
    moment: Callable[[float], bool] | None = None


def _footer() -> int:
    from ui.layout_contract import FOOTER_HEIGHT
    return FOOTER_HEIGHT


def overlay_box(width: int, height: int) -> tuple[int, int, int, int]:
    """LIVE DELIBERATION, DIRECTORATE, system checks, talk and online voters: 24 px in from the window, above
    the command bar."""
    return 24, 24, width - 24, height - _footer() - 24


def world_map_box(width: int, height: int) -> tuple[int, int, int, int]:
    return 6, 6, width - 6, height - _footer() - 6


def explorer_box(width: int, height: int) -> tuple[int, int, int, int]:
    """Decision Explorer: 12 px in from the window, above the command bar."""
    return 12, 12, width - 12, height - _footer() - 12


def diagnostics_box(width: int, height: int) -> tuple[int, int, int, int]:
    return width - 8 - 380, 8, width - 8, height - _footer() - 8


def command_palette_box(width: int, height: int) -> tuple[int, int, int, int]:
    from ui.flet_app import command_palette_geometry
    side = command_palette_geometry(width, height)["side"]
    left, top = (width - side) // 2, (height - _footer() - side) // 2
    return left, top, left + side, top + side


def magi_lit(agent: str) -> Callable[[float], bool]:
    """On a MAGI board the computing core flickers amber and 審議中 blinks (10.27.0). A still picture shows one
    moment, so it is taken while the core is lit and 審議中 fully on, as the board is most of the time."""
    from ui.components import deliberation_board as board

    def lit(now: float) -> bool:
        return board.flicker_lit(agent, now) and now % (2 * board.BEAT) < board.SYNC_ON * 2 * board.BEAT
    return lit


def next_moment(moment: Callable[[float], bool], start: float, hold: float = 0.2, within: float = 30.0) -> float | None:
    """The first time from `start` at which `moment` holds for `hold` seconds, or None within `within` seconds."""
    t = start
    while t < start + within:
        if all(moment(t + step / 100) for step in range(int(hold * 100) + 1)):
            return t
        t += 0.01
    return None


def show_moment(state, moment: Callable[[float], bool], at: float | None = None) -> float | None:
    """Set the board's moving parts as the app's fast tick would show them at the next such moment (or at `at`),
    and return that moment. The tick runs only in the full app, so in this window the board otherwise keeps
    whatever moment it was last built at."""
    from ui.components.deliberation_board import motion_parts, motion_state
    registered = state.live_panels.get("deliberation_board")
    at = next_moment(moment, time.monotonic()) if at is None else at
    if not registered or at is None:
        return None
    for part in motion_parts(registered[0]):
        part.visible, part.opacity = motion_state(part.data, at + 0.1)
    return at


THEME_ORDER = ("military", "eva", "nerv", "wh40k", "helldivers", "arasaka", "janus")
SCENES: List[Scene] = [
    *[Scene(f"theme-{key}", scene_theme(key), f"Main screen, {key} theme") for key in THEME_ORDER],
    Scene("vote-1-proposal", scene_proposal, "Writing a proposal"),
    Scene("vote-2-deliberating", scene_deliberating, "LIVE DELIBERATION during the vote, with the countdown",
          overlay_box),
    Scene("vote-3-deliberating-magi", scene_deliberating_magi, "LIVE DELIBERATION in a MAGI theme (eva)",
          overlay_box, magi_lit("AETERNUM")),
    Scene("vote-4-board-verdict", scene_board_verdict, "LIVE DELIBERATION after the verdict", overlay_box),
    Scene("vote-5-verdict", scene_verdict, "The verdict on the main screen"),
    Scene("vote-6-report", scene_cable, "The verdict as a report (cable)"),
    Scene("screen-decision-explorer", scene_explorer, "Decision Explorer: evidence and assessments", explorer_box),
    Scene("screen-decision-rule-flow", scene_explorer_decision, "Decision Explorer: the verdict and ARBITER RULE FLOW",
          explorer_box),
    Scene("screen-directorate", scene_directorate, "DIRECTORATE: the decision reports", overlay_box),
    Scene("screen-system-checks", scene_system_checks, "System checks at start-up", overlay_box),
    Scene("screen-world-map", scene_world_map, "BELLATOR world map", world_map_box),
    Scene("screen-talk", scene_talk, "TALK TO A MONOLITH", overlay_box),
    Scene("screen-online-voters", scene_online_voters, "Online voters", overlay_box),
    Scene("screen-diagnostics", scene_diagnostics, "Diagnostics drawer", diagnostics_box),
    Scene("screen-command-palette", scene_command_palette, "Command palette", command_palette_box),
]
SCENE_BY_NAME = {scene.name: scene for scene in SCENES}


# ---- example data for the parts that read local settings while drawing -----------------------------------------

EXAMPLE_ONLINE_ROWS = [
    ("RATIONALIS", "claude-cli:sonnet", True, "online"),
    ("AETERNUM", "codex-cli:default", True, "online"),
    ("BELLATOR", "antigravity-cli:gemini-4-hydrogen-medium", True, "online"),
    ("BACKUP", "deepseek:deepseek-flash", True, "ready"),
]


def use_example_settings() -> None:
    """The Online voters screen and the activity clock read the local .env while drawing; give them examples."""
    from core.llm import online
    from ui.components import activity_clock

    online.voter_overview = lambda: [
        {"key": key, "env": f"CONSENSUS_ONLINE_{key}", "value": value, "label": online.choice_label(value),
         "ready": ready, "state": words, "overridden": False} for key, value, ready, words in EXAMPLE_ONLINE_ROWS]
    online.online_enabled = lambda: True
    online.share_personal_context = lambda: False
    example = {key: value for key, value, _ready, _words in EXAMPLE_ONLINE_ROWS}
    online.routes_for = lambda agent: [route for route in (online.parse_route(agent, example.get(agent, "")),
                                                           online.parse_route(agent, example["BACKUP"]))
                                       if route is not None] if agent in example else []
    activity_clock.answer_limit = lambda _agent, _local: 900.0


def start_clocks(state) -> None:
    """Clock times in the scenes are offsets; turn them into this process's monotonic time."""
    from ui.components import activity_clock

    now = time.monotonic()
    state.deliberation_clocks = {agent: activity_clock.Clock(now + clock.started, clock.limit,
                                                             None if clock.stopped is None else now + clock.stopped)
                                 for agent, clock in state.deliberation_clocks.items()}


# ---- personal-data guard ----------------------------------------------------------------------------------------

def private_words() -> List[str]:
    """This PC's user name, computer name and home folder: none may appear in a picture. Read at run time, so
    no personal value is written in this file."""
    words = set()
    for value in (getpass.getuser(), os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME"),
                  socket.gethostname(), str(Path.home())):
        if value and len(value) >= 3:
            words.add(value.casefold())
    return sorted(words)


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def control_texts(control: Any, seen: set | None = None) -> Iterable[str]:
    """Every piece of text a control tree can show: values, spans, labels, hints, tooltips, options."""
    seen = seen if seen is not None else set()
    if control is None or id(control) in seen:
        return
    seen.add(id(control))
    for attr in ("value", "text", "label", "hint_text", "tooltip", "title", "key"):
        try:
            value = getattr(control, attr, None)
        except Exception:
            value = None
        if isinstance(value, str):
            yield value
    for span in getattr(control, "spans", None) or []:
        yield getattr(span, "text", "") or ""
    for option in getattr(control, "options", None) or []:
        yield str(getattr(option, "text", "") or getattr(option, "key", "") or "")
    for attr in ("content", "controls", "shapes", "actions", "leading", "trailing", "elements"):
        child = getattr(control, attr, None)
        if isinstance(child, (list, tuple)):
            for item in child:
                yield from control_texts(item, seen)
        elif child is not None and not isinstance(child, (str, int, float, bool)):
            yield from control_texts(child, seen)


def find_private_text(texts: Iterable[str]) -> List[str]:
    words = private_words()
    found = []
    for text in texts:
        folded = text.casefold()
        if any(word in folded for word in words) or EMAIL.search(text):
            found.append(text[:120])
    return found


# ---- drawing ----------------------------------------------------------------------------------------------------

class CheckPage:
    """Enough of a Flet page to render a scene in memory (no window)."""

    def __init__(self, width: int, height: int) -> None:
        self.controls: list = []
        self.overlay: list = []
        self.width, self.height = width, height
        self.window = SimpleNamespace(full_screen=False, maximized=False, resizable=True, width=width, height=height)
        self.title = ""
        self.updated = 0

    def add(self, control) -> None:
        self.controls.append(control)

    def update(self, *_controls) -> None:
        self.updated += 1

    def close(self, *_args) -> None:
        return None

    def run_thread(self, *_args) -> None:
        return None


def check_scene(scene: Scene) -> List[str]:
    from ui.flet_app import _render_page

    use_example_settings()
    state = scene.build()
    start_clocks(state)
    page = CheckPage(*WINDOW_SIZE)
    _render_page(page, state)  # type: ignore[arg-type]
    if not page.controls:
        raise RuntimeError(f"{scene.name}: nothing was drawn")
    texts = [text for control in [*page.controls, *page.overlay] for text in control_texts(control)]
    return find_private_text(texts)


def serve_scene(name: str, marker: Path) -> None:
    import flet as ft
    from ui.components import magi_look
    from ui.flet_app import _render_page

    use_example_settings()
    scene = SCENE_BY_NAME[name]

    def target(page: ft.Page) -> None:
        state = scene.build()
        page.window.left, page.window.top = 10, 0
        page.window.width, page.window.height = WINDOW_SIZE  # the size of a maximised window, as the owner uses it
        page.update()
        time.sleep(1.5)  # let the window take its size, so the board and map fit the real page
        start_clocks(state)
        _render_page(page, state)
        at = show_moment(state, scene.moment) if scene.moment is not None else None
        if scene.moment is not None and at is None:
            print(f"NOTE {name}: no moving board found; taken as it is", flush=True)
        page.title = f"{WINDOW_TITLE} [DOCS {name}]"
        page.update()
        time.sleep(1.5)
        marker.write_text("ready", encoding="utf-8")
        # The window can still grow to its full size after this, and the app then redraws the board for the new
        # size at a random moment: hold the chosen moment until the picture is taken and this window is closed.
        stop = time.monotonic() + 60
        while at is not None and time.monotonic() < stop:
            with state.render_lock:
                show_moment(state, scene.moment, at)
            page.update()
            time.sleep(0.2)

    # 10.28.1: the MAGI fonts (Shippori Mincho, Barlow Condensed, League Gothic) are read from static/fonts, the
    # app's assets folder; without it the MAGI pictures fall back to the default font.
    ft.app(target=target, view=ft.AppView.FLET_APP, assets_dir=str(magi_look.ASSETS_DIR))


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def capture_inside(hwnd: int):
    """The window's inside only (no title bar or frame), drawn by the window itself; the screen as a fallback."""
    from PIL import Image, ImageGrab
    from tools.export_theme_gallery import _bring_window_to_front, _looks_blank_capture

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    _bring_window_to_front(hwnd)
    client = _RECT()
    user32.GetClientRect(hwnd, ctypes.byref(client))
    width, height = max(1, client.right), max(1, client.bottom)
    client_dc = user32.GetDC(hwnd)
    memory_dc = gdi32.CreateCompatibleDC(client_dc)
    bitmap = gdi32.CreateCompatibleBitmap(client_dc, width, height)
    old = gdi32.SelectObject(memory_dc, bitmap)
    try:
        if user32.PrintWindow(hwnd, memory_dc, 1 | 2):  # PW_CLIENTONLY | PW_RENDERFULLCONTENT
            buffer = ctypes.create_string_buffer(width * height * 4)
            if gdi32.GetBitmapBits(bitmap, len(buffer), buffer):
                image = Image.frombuffer("RGB", (width, height), buffer, "raw", "BGRX", 0, 1).copy()
                if not _looks_blank_capture(image):
                    return image
    finally:
        gdi32.SelectObject(memory_dc, old)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(hwnd, client_dc)
    origin = _POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return ImageGrab.grab(bbox=(origin.x, origin.y, origin.x + width, origin.y + height))


def capture_scene(name: str, output_dir: Path, timeout: float = 40.0) -> Path:
    from tools.export_theme_gallery import _cleanup_spawned_flet_processes, _enum_windows, _flet_process_ids

    marker = Path(tempfile.gettempdir()) / f"consensus_docs_{name}_{time.time_ns()}.ready"
    before = _flet_process_ids()
    process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--serve", name, "--marker", str(marker)],
                               cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + timeout
        while not marker.exists():
            if process.poll() is not None:
                out, err = process.communicate(timeout=2)
                raise RuntimeError(f"{name}: the window closed early: {out[-800:]} {err[-1500:]}")
            if time.monotonic() > deadline:
                raise TimeoutError(f"{name}: the window did not open within {timeout:.0f} s")
            time.sleep(0.2)
        title = f"{WINDOW_TITLE} [DOCS {name}]"
        found: list = []
        size_deadline = time.monotonic() + 10
        while time.monotonic() < size_deadline:  # wait until the window has its full size
            found = [(hwnd, rect) for hwnd, text, rect in _enum_windows() if title in text]
            if found and found[0][1][2] - found[0][1][0] >= WINDOW_SIZE[0] - 40:
                break
            time.sleep(0.3)
        if not found:
            raise RuntimeError(f"{name}: window {title!r} not found")
        time.sleep(0.8)
        hwnd = [h for h, text, _r in _enum_windows() if title in text][0]
        scene = SCENE_BY_NAME[name]
        image = capture_inside(hwnd)
        if scene.crop is not None:
            image = image.crop(scene.crop(*image.size))
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{name}.png"
        image.save(path, optimize=True)
        return path
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        marker.unlink(missing_ok=True)
        _cleanup_spawned_flet_processes(before)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture example-data pictures of the War Room for the docs.")
    parser.add_argument("scenes", nargs="*", help="scene names (see --list)")
    parser.add_argument("--list", action="store_true", help="list the scenes")
    parser.add_argument("--check", action="store_true", help="build the scenes in memory only; no window opens")
    parser.add_argument("--all", action="store_true", help="every scene")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--serve", help=argparse.SUPPRESS)
    parser.add_argument("--marker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.serve:
        serve_scene(args.serve, args.marker)
        return 0
    if args.list:
        for scene in SCENES:
            print(f"{scene.name:<28} {scene.caption}")
        return 0
    names = [scene.name for scene in SCENES] if args.all or (args.check and not args.scenes) else args.scenes
    unknown = [name for name in names if name not in SCENE_BY_NAME]
    if unknown or not names:
        parser.error(f"unknown or missing scene: {', '.join(unknown) or '(none given)'}; see --list")
    failed = False
    for name in names:
        private = check_scene(SCENE_BY_NAME[name])
        if private:
            failed = True
            print(f"PRIVATE TEXT in {name}: {private}")
            continue
        if args.check:
            print(f"OK    {name}")
            continue
        saved = capture_scene(name, args.output)
        print(f"SAVED {saved.relative_to(ROOT) if saved.is_relative_to(ROOT) else saved}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
