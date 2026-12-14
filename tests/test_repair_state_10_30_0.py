"""10.30.0: the repair state on the LIVE DELIBERATION board (owner, 13 Dec 2026: "now do the repair state"; idea 1 of
the MAGI screen ideas, after the "virus" and 修復作業中 of magi by gonzalo). While a voter's refused answer is asked
again or its backup model takes over, red blocks cover its panel and a plate names the repair; it clears when the
answer lands. Example data only; no window opens and no model is called."""
from __future__ import annotations

import threading
from pathlib import Path

import flet.canvas as cv
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS, TRIBUNAL_AGENT_IDS
from config.runtime import RuntimeConfig
from core.llm import online
from core.llm.generation import GenerationControl
from integrations.msty import api
from integrations.msty import runtime as runtime_module
from integrations.msty.runtime import MstyRuntime
from tests.argument_fixture import argument_fields
from ui.components import deliberation_board as db
from ui.components import magi_look
from ui.components.deliberation_style import STYLES, style_for
from ui.themes.catalog import THEMES

ROOT = Path(__file__).resolve().parents[1]
GOOD = ("VOTE: APPROVE\nCONFIDENCE: 0.90\nEVIDENCE_QUALITY: 0.80\nCRITICAL_RISK: false\n"
        "RATIONALE: Reviewed.\nRISKS: none\nCONDITIONS: none")
WORKING = {AETERNUM: "APPROVE", RATIONALIS: "DENY", BELLATOR: "GENERATING"}


def walk(control):
    stack = [control]
    while stack:
        item = stack.pop()
        yield item
        content = getattr(item, "content", None)
        if content is not None:
            stack.append(content)
        stack.extend(getattr(item, "controls", None) or [])


def shapes(board):
    return [shape for item in walk(board) if isinstance(item, cv.Canvas) for shape in item.shapes]


def role(board, name, agent=BELLATOR):
    return [s for s in shapes(board) if (s.data or {}).get("role") == name and s.data.get("agent") == agent]


# ---- the runtime says when a repair starts -----------------------------------------------------------------------

class Reports(GenerationControl):
    def __init__(self):
        super().__init__()
        self.seen = []
        self.on_repair = lambda agent, kind: self.seen.append((agent, kind))


@pytest.fixture(autouse=True)
def quiet_runtime(monkeypatch):
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    monkeypatch.setattr(runtime_module, "log_error", lambda *a, **kw: None)
    monkeypatch.setattr(api, "loaded_models", lambda *a, **kw: [])
    monkeypatch.setattr(api, "model_file_sizes", lambda *a, **kw: {})
    monkeypatch.setattr(api, "same_model_maker", lambda first, second: True)
    monkeypatch.delenv("CONSENSUS_ONLINE_TOKEN_BUDGET", raising=False)


def local_runtime(monkeypatch, send, models=("preferred",)):
    monkeypatch.setattr(online, "routes_for", lambda agent: [])
    monkeypatch.setattr(api, "health_check", lambda *a, **kw: {"status": "ready", "models": list(models),
                                                               "base_url": "http://localhost:1"})
    monkeypatch.setattr(api, "send_prompt", send)
    runtime = MstyRuntime(RuntimeConfig(base_model="preferred", agent_model_fallbacks={BELLATOR: ["backup"]}))
    runtime._record_telemetry = lambda *a, **kw: None
    runtime._make_room_for = lambda *a, **kw: None
    runtime._unload_when_stopped = lambda *a, **kw: threading.Event()
    runtime.generation_control = Reports()
    return runtime


def vote_context(**extra):
    return {"session_id": "repair-test", "model": "preferred", "require_real_model": True, **extra}


def test_a_refused_local_answer_reports_a_correction(monkeypatch):
    calls = []

    def send(model, prompt, *a, **kw):
        calls.append(model)
        return "I think it is fine." if len(calls) == 1 else GOOD + argument_fields("Reviewed", BELLATOR)
    runtime = local_runtime(monkeypatch, send)
    runtime.send_to_agent(BELLATOR, "Review prototype", vote_context())
    assert len(calls) == 2
    assert runtime.generation_control.seen == [(BELLATOR, "correction")]


def test_a_failed_local_model_reports_its_backup_taking_over(monkeypatch):
    def send(model, prompt, *a, **kw):
        if model == "preferred":
            raise RuntimeError("model crashed")
        return GOOD + argument_fields("Reviewed", BELLATOR)
    runtime = local_runtime(monkeypatch, send, models=("preferred", "backup"))
    runtime.send_to_agent(BELLATOR, "Review prototype", vote_context())
    assert runtime.last_execution[BELLATOR]["model"] == "backup"
    assert runtime.generation_control.seen == [(BELLATOR, "backup")]


def test_a_clean_answer_and_a_one_to_one_talk_report_no_repair(monkeypatch):
    runtime = local_runtime(monkeypatch, lambda *a, **kw: GOOD + argument_fields("Reviewed", BELLATOR))
    runtime.send_to_agent(BELLATOR, "Review prototype", vote_context())
    assert runtime.generation_control.seen == []

    def send(model, prompt, *a, **kw):
        if model == "preferred":
            raise RuntimeError("model crashed")
        return "Happy to talk."
    runtime = local_runtime(monkeypatch, send, models=("preferred", "backup"))
    runtime.send_to_agent(BELLATOR, "Hello", vote_context(conversation=True))
    assert runtime.generation_control.seen == []


def test_online_answers_report_a_correction_and_a_backup_route(monkeypatch):
    runtime = MstyRuntime(RuntimeConfig(base_model="base"))
    runtime.generation_control = Reports()
    runtime._record_telemetry = lambda *a, **kw: None
    first, second = (online.parse_route(BELLATOR, "deepseek:deepseek-chat"),
                     online.parse_route(BELLATOR, "deepseek:deepseek-reasoner"))
    answers = iter(["I think it is fine.", GOOD])
    monkeypatch.setattr(online, "complete", lambda *a, **kw: online.OnlineResult(next(answers), 10, 5))
    session = runtime.session_registry.get_or_create(BELLATOR)
    runtime._generate_online_response(first, session, "Synthetic prompt",
                                      {"session_id": "repair-online", "require_real_model": True}, "base")
    assert runtime.generation_control.seen == [(BELLATOR, "correction")]

    runtime.generation_control = Reports()

    def complete(route, *a, **kw):
        if route.label == first.label:
            raise online.OnlineModelError("route down")
        return online.OnlineResult(GOOD, 10, 5)
    monkeypatch.setattr(online, "complete", complete)
    monkeypatch.setattr(online, "routes_for", lambda agent: [first, second])
    runtime.send_to_agent(BELLATOR, "Synthetic prompt", {"session_id": "repair-online-2", "require_real_model": True})
    assert runtime.generation_control.seen == [(BELLATOR, "backup")]


def test_a_failing_window_never_costs_the_answer(monkeypatch):
    def send(model, prompt, *a, **kw):
        send.calls += 1
        return "I think it is fine." if send.calls == 1 else GOOD + argument_fields("Reviewed", BELLATOR)
    send.calls = 0
    runtime = local_runtime(monkeypatch, send)
    runtime.generation_control.on_repair = lambda *a: 1 / 0
    assert runtime.send_to_agent(BELLATOR, "Review prototype", vote_context()).startswith("VOTE: APPROVE")


# ---- the board ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", sorted(magi_look.MAGI_THEMES))
def test_magi_board_shows_red_blocks_and_the_japanese_headline_with_english_under_it(key):
    board = db.build_deliberation_board(THEMES[key], WORKING, repairs={BELLATOR: ("correction", 1.0)})
    assert role(board, "board_repair_block")
    assert all(block.paint.color.startswith(db.MAGI_ALERT) for block in role(board, "board_repair_block"))
    assert [s.text for s in role(board, "board_repair_word")] == ["修復作業中"]
    assert [s.text for s in role(board, "board_repair_reason")] == ["REPAIR · ANSWER RE-ASKED"]
    backup = db.build_deliberation_board(THEMES[key], WORKING, repairs={BELLATOR: ("backup", 1.0)})
    assert [s.text for s in role(backup, "board_repair_reason")] == ["REPAIR · BACKUP MODEL"]
    assert not role(board, "board_repair_block", agent=AETERNUM)


@pytest.mark.parametrize("key", [key for key in THEMES if key not in magi_look.MAGI_THEMES])
def test_other_themes_use_their_own_words_and_red(key):
    theme = THEMES[key]
    board = db.build_deliberation_board(theme, WORKING, repairs={BELLATOR: ("backup", 1.0)})
    assert [s.text for s in role(board, "board_repair_word")] == [style_for(theme).repair]
    assert [s.text for s in role(board, "board_repair_reason")] == ["BACKUP MODEL"]
    assert all(block.paint.color.startswith(theme.error_color) for block in role(board, "board_repair_block"))
    assert not magi_look.has_japanese(style_for(theme).repair)


def test_each_theme_has_its_own_repair_words():
    assert {key: style.repair for key, style in STYLES.items()} == {
        "military": "COMSEC BREACH", "eva": "修復作業中", "nerv": "修復作業中", "wh40k": "SCRAPCODE PURGE",
        "helldivers": "SIGNAL JAMMED", "arasaka": "ICE BREACH", "janus": "INTEGRITY FAULT"}


@pytest.mark.parametrize("status", ["APPROVE", "DENY", "ABSTAIN", "ERROR", "CANCELLED", ""])
def test_the_repair_shows_only_while_the_voter_answers(status):
    board = db.build_deliberation_board(THEMES["eva"], {**WORKING, BELLATOR: status},
                                        repairs={BELLATOR: ("correction", 1.0)})
    assert not role(board, "board_repair") and not role(board, "board_repair_block")


@pytest.mark.parametrize("long_name", [False, True])
@pytest.mark.parametrize("agent", TRIBUNAL_AGENT_IDS)
def test_blocks_stay_inside_the_panel_and_clear_of_the_plate_and_the_words(agent, long_name):
    points = db.PANELS[agent]
    left, top, right, bottom = db.repair_plate(agent)
    assert all(db._inside(corner, points) for corner in [(left, top), (right, top), (right, bottom), (left, bottom)])
    cells = [cell for wave in db.repair_cells(agent, long_name) for cell in wave]
    assert len(cells) >= (6 if agent == AETERNUM and long_name else 12)
    assert len(db.repair_cells(agent, long_name)) == db.REPAIR_WAVES
    size = db.REPAIR_BLOCK
    for x, y in cells:
        assert all(db._inside((x + dx, y + dy), points) for dx in (0, size) for dy in (0, size))
        assert x + size <= left or x >= right or y + size <= top or y >= bottom
        assert not any(db._in_zone((x + size / 2, y + size / 2), zone, size / 2)
                       for zone in db.repair_text_zones(agent, long_name))


def test_magi_blocks_spread_in_three_steps_and_the_headline_blinks():
    board = db.build_deliberation_board(THEMES["eva"], WORKING, now=10.0, repairs={BELLATOR: ("backup", 10.0)})
    parts = [part for part in db.motion_parts(board) if part.data.get("agent") == BELLATOR]
    waves = sorted((p for p in parts if p.data["kind"] == "repair"), key=lambda p: p.data["wave"])
    assert [p.data["wave"] for p in waves] == list(range(db.REPAIR_WAVES))
    assert [db.motion_state(p.data, 10.6)[0] for p in waves] == [True, True, False]
    assert all(db.motion_state(p.data, 11.0)[0] for p in waves)
    assert any(p.data["kind"] == "sync" for p in parts)  # the headline blinks on the beat
    assert any(p.data["kind"] == "still" for p in parts)  # the plate and its English line stay readable
    calm = db.build_deliberation_board(THEMES["eva"], WORKING, now=10.0, reduced_motion=True,
                                       repairs={BELLATOR: ("backup", 10.0)})
    assert not db.motion_parts(calm) and role(calm, "board_repair_block")


@pytest.mark.parametrize("key", sorted(THEMES))
def test_no_repair_shape_is_blurred(key):
    for now in (None, 3.0):
        board = db.build_deliberation_board(THEMES[key], WORKING, now=now, repairs={BELLATOR: ("correction", 1.0)})
        assert all(getattr(getattr(s, "paint", None), "blur_image", None) is None for s in shapes(board))


def test_the_mincho_has_the_repair_characters():
    fonttools = pytest.importorskip("fontTools.ttLib")
    cmap = fonttools.TTFont(str(ROOT / "static" / "fonts" / "ConsensusMagiMincho.ttf")).getBestCmap()
    assert all(ord(character) in cmap for character in "修復作業中")


# ---- the window ----------------------------------------------------------------------------------------------------

def test_a_live_vote_shows_the_repair_until_the_answer_lands(monkeypatch):
    from ui import flet_app as gui
    state = gui.create_gui_state("EVA", RuntimeConfig(theme="eva", backend="mock"))
    state.generation_control = GenerationControl()
    seen = []
    original = MstyRuntime.send_to_agent

    def send(self, agent_id, prompt, context=None):
        if agent_id == BELLATOR and not seen:
            self.generation_control.repair(agent_id, "correction")
            self.generation_control.repair(agent_id, "backup")
            seen.append(dict(state.deliberation_repairs))
            seen.append([str(line) for line in state.reasoning_stream][-2:])
        return original(self, agent_id, prompt, context)
    monkeypatch.setattr(MstyRuntime, "send_to_agent", send)
    gui.submit_proposal_live_for_gui(state, "Approve a repair state test.", skip_animations=True)
    assert list(seen[0]) == [BELLATOR] and seen[0][BELLATOR][0] == "backup"  # the reason follows; the start stays
    assert state.deliberation_repairs == {}
    assert "answer refused, asked again" in seen[1][0] and "backup model taking over" in seen[1][1]
    source = (ROOT / "ui" / "flet_app.py").read_text(encoding="utf-8")
    assert "repairs=state.deliberation_repairs" in source
