"""10.31.0: EVA-UI's countdown, synchronization, phase harmonics, synapse connectors, alert flash, switch, progress and
line chart on the MAGI themes (owner, 14 Dec 2026, about https://www.ff.bio/ui/evangelion: the countdown "exactly like
the one I'm referring to"; the rest "use it literally or if it can't be used literally as inspiration")."""
from types import SimpleNamespace

import flet as ft
import flet.canvas as cv

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.directorate import Directorate
from ui.components import activity_clock as ac
from ui.components import deliberation_board as db
from ui.components import magi_alert_flash as af
from ui.components import magi_connectors as mcon
from ui.components import magi_countdown as mc
from ui.components import magi_parts as mp
from ui.components import magi_sync as ms
from ui.themes.catalog import THEMES


def walk(control):
    out, stack = [], [control]
    while stack:
        c = stack.pop()
        out.append(c)
        for attr in ("content", "controls"):
            child = getattr(c, attr, None)
            if isinstance(child, list):
                stack.extend(child)
            elif isinstance(child, ft.Control):
                stack.append(child)
    return out


def shapes_of(control):
    return [s for c in walk(control) if isinstance(c, cv.Canvas) for s in c.shapes]


def roles(control, role):
    return [s for s in shapes_of(control) if isinstance(s.data, dict) and s.data.get("role") == role]


# ---- ACTIVE TIME REMAINING ----------------------------------------------------------------------------------------

def test_the_countdown_digits_sit_exactly_where_eva_ui_puts_them():
    assert mc.digits(61.25, False) == "1:01:25" and mc.digits(61.25, True) == "01:01:25"
    xs = [x for _, x, _, _ in mc.items("1:01:25")[0]]
    assert xs == [6, 66, 86, 150, 212, 230, 280]  # seven-seg.tsx
    assert mc.items("1:01:25")[1] == 338 and mc.items("01:01:25")[1] == 402


def test_the_tempo_lamps_follow_the_request():
    assert mc.tempo("stopped", 500, 1500, "GENERATING") == "STOP"
    assert mc.tempo("counting", 1400, 1500, "WAITING") == "SLOW"
    assert mc.tempo("counting", 1400, 1500, "GENERATING") == "NORMAL"
    assert mc.tempo("counting", 300, 1500, "GENERATING") == "RACING"
    assert mc.tempo("counting", 30, 1500, "GENERATING") == "DANGER"
    assert mc.tempo("reached", 0, 1500, "GENERATING") == "DANGER"


def test_an_online_route_lights_external_power_and_a_local_model_internal():
    from core.llm.generation import GenerationControl
    control = GenerationControl(timeout=1500.0)
    control.progress("WAITING", limit=180.0, route="online")
    assert control.request_route == "online"
    control.progress("GENERATING")
    assert control.request_route == "online"
    clock = ac.build_activity_clock(THEMES["eva"], ac.Clock(0.0, 180.0, external=True), "x", 10.0)
    lit = {s.data["power"].lower() for s in roles(clock, "countdown_power") if s.data["lit"]}
    assert lit == {"external"} and clock.data["power"].lower() == "external"


def test_the_window_passes_the_route_to_the_clock(monkeypatch):
    from tests.helpers.gui_harness import make_gui_state
    from ui import flet_app as gui
    state = make_gui_state("eva")
    state.deliberation_clocks = {BELLATOR: ac.Clock(10.0, 180.0, external=True)}
    monkeypatch.setattr(gui.time, "monotonic", lambda: 200.0)
    gui._clock_progress(state, BELLATOR, "WAITING", 1500.0, "local")
    assert state.deliberation_clocks[BELLATOR] == ac.Clock(200.0, 1500.0, external=False)
    gui._clock_progress(state, BELLATOR, "GENERATING")
    assert state.deliberation_clocks[BELLATOR].external is False


def test_an_online_call_reports_its_route():
    from core.llm import online
    from core.llm.generation import GenerationControl
    control = GenerationControl(timeout=1500.0)
    route = SimpleNamespace(provider=SimpleNamespace(subscription=False, name="example"), model="m")

    def post(url, headers, body, timeout):
        raise RuntimeError("no network in tests")

    try:
        online.complete(route, "system", "prompt", timeout=60.0, control=control, post=post)
    except Exception:
        pass
    assert control.request_route == "online"


def test_with_no_voter_answering_the_magi_countdown_stands_at_rest():
    idle = ac.idle_clock(THEMES["eva"])
    assert idle.data["state"] == "idle" and idle.data["lamp"] == "STOP" and idle.data["digits"] == "-:--:--"
    assert ac.idle_clock(THEMES["wh40k"]) is None


def test_the_last_minute_still_blinks_on_the_magi_countdown():
    late = ac.Clock(0.0, 100.0)
    lit = ac.build_activity_clock(THEMES["eva"], late, "x", 50.2)
    dim = ac.build_activity_clock(THEMES["eva"], late, "x", 50.7)
    calm = ac.build_activity_clock(THEMES["eva"], late, "x", 50.7, reduced_motion=True)
    assert roles(lit, "clock_glow") and not roles(dim, "clock_glow") and roles(calm, "clock_glow")


# ---- the board's three columns ------------------------------------------------------------------------------------

def test_the_magi_board_stands_between_synchronization_and_the_countdown():
    theme = THEMES["eva"]
    sync = ms.build_sync_panel(theme, ms.reading({}, []), {}, 0.0, moving=False)
    clock = ac.idle_clock(theme)
    board = db.build_deliberation_board(theme, {}, clock=clock, sync=sync)
    stack = board.content
    assert stack.width == mc.TOTAL_WIDTH == 2 * mc.WIDTH + 760 + 2 * mc.GAP
    canvas = stack.controls[0]
    assert isinstance(canvas, cv.Canvas) and canvas.left == mc.BOARD_LEFT
    assert sync in stack.controls and clock in stack.controls and clock.left == mc.LEFT
    plain = db.build_deliberation_board(THEMES["wh40k"], {})
    assert plain.content.width == db.WIDTH  # the other themes keep their board as it was


def test_the_wider_board_shrinks_as_a_whole():
    assert db.board_scale(1444, None, mc.TOTAL_WIDTH) == 1.0
    assert abs(db.board_scale(722, None, mc.TOTAL_WIDTH) - 0.5) < 0.01
    assert db.board_scale(760, None) == 1.0


# ---- SYNCHRONIZATION and PHASE HARMONICS ----------------------------------------------------------------------------

def test_voters_in_tune_are_in_phase_and_a_dissenter_is_out_of_phase():
    agree = {AETERNUM: {"vote": "APPROVE", "confidence": 0.8}, RATIONALIS: {"vote": "APPROVE", "confidence": 0.75},
             BELLATOR: {"vote": "APPROVE", "confidence": 0.82}}
    result = ms.reading(agree, [])
    assert result.state == "lock" and result.ratio > 0.99 and not result.out
    split = {**agree, RATIONALIS: {"vote": "DENY", "confidence": 0.7}}
    result = ms.reading(split, [ms.offsets_of(agree)])
    assert result.state == "out" and result.states[RATIONALIS] == "out" and result.drift[0] == RATIONALIS
    assert ms.reading({}, []).state == "standby"


def test_the_sync_panel_has_english_beside_every_japanese_word_and_its_waves_can_stand_still():
    panel = ms.build_sync_panel(THEMES["nerv"], ms.reading({}, []), {}, 1.0, moving=False)
    texts = [s.text for s in shapes_of(panel) if isinstance(s, cv.Text)]
    assert "SYNCHRONIZATION" in texts and "同期" in texts and "PHASE HARMONICS //" in texts
    waves = ms.find_harmonics(panel)
    assert waves is not None and waves.data["moving"] is False


# ---- SYNAPSE CONNECTORS -------------------------------------------------------------------------------------------

CHECKS = [("CONFIG", "AVAILABLE"), ("INTERFACE", "AVAILABLE"), ("PROVIDER", "FAILED"), ("MEMORY", "DEGRADED"),
          ("AURELIUS", "AVAILABLE"), ("SCHEDULED JOBS", "AVAILABLE")]


def test_passed_checks_seat_their_connectors_and_failed_ones_sever_them():
    good = mcon.build_wall([(name, "AVAILABLE") for name, _ in CHECKS])
    assert good.data["seated"] == good.data["total"] > 60
    mixed = mcon.build_wall(CHECKS)
    bars = roles(mixed, "connector")
    assert not [b for b in bars if b.data["check"] == "PROVIDER" and b.data["seated"]]
    memory = [b.data["seated"] for b in bars if b.data["check"] == "MEMORY"]
    assert True in memory and False in memory  # degraded: every other one
    assert mixed.data["seated"] < mixed.data["total"]
    names = [s.text for s in roles(mixed, "connector_check")]
    assert names == ["CONFIG", "INTERFACE", "PROVIDER", "MEMORY", "AURELIUS", "SCHEDULED JOBS"]


def test_more_checks_than_columns_share_them_and_show_the_worst():
    many = [(f"CHECK {k}", "AVAILABLE") for k in range(13)] + [("LAST", "FAILED")]
    shared = mcon.shares(many)
    assert len(shared) == len(mcon.CLUSTERS) and shared[-1] == ("CHECK 12 +1", "FAILED")


def test_the_magi_checks_screen_has_the_wall_switches_and_the_eva_progress_bar():
    from ui.directorate import build_boot
    seen = []
    boot = build_boot(THEMES["eva"], Directorate(), True, change_animation=seen.append)
    controls = walk(boot)
    data = [c.data for c in controls if isinstance(getattr(c, "data", None), dict)]
    assert any(d.get("role") == mcon.ROLE for d in data)
    assert any(d.get("role") == "boot_progress" for d in data)
    rows = [c for c in controls if isinstance(getattr(c, "data", None), dict)
            and c.data.get("role") in ("magi_switch_row", "magi_tones_switch")]
    assert len(rows) == 3 and not [c for c in controls if isinstance(c, ft.Checkbox)]
    animate = [r for r in rows if any(isinstance(c, ft.Text) and c.value == "Animate observed changes" for c in walk(r))]
    animate[0].on_click(None)
    assert seen[0].control.value is False  # animation was on; a click turns it off
    plain = walk(build_boot(THEMES["wh40k"], Directorate(), True))
    assert len([c for c in plain if isinstance(c, ft.Checkbox)]) == 3
    assert not [c for c in plain if isinstance(getattr(c, "data", None), dict) and c.data.get("role") == mcon.ROLE]


# ---- ALERT FLASH --------------------------------------------------------------------------------------------------

def test_a_vote_that_needs_the_owner_raises_the_right_card():
    assert af.flash_for("APPROVE", False, False, 0.0) is None
    assert af.flash_for("ESCALATE", False, False, 0.0).variant == "alert"
    assert af.flash_for("HUMAN_REVIEW_REQUIRED", False, False, 0.0).variant == "alert"
    assert af.flash_for("APPROVE", True, False, 0.0).variant == "danger"
    assert af.flash_for("", False, True, 0.0).variant == "emergency"
    flash = af.flash_for("ESCALATE", False, False, 10.0)
    assert af.showing(flash, 11.0) and not af.showing(flash, 10.0 + af.FLASH_SECONDS)


def test_the_cards_blink_at_most_three_times_a_second_and_their_japanese_has_english():
    beats = [af.blink_on(k / 100, 10.0) for k in range(100)]
    assert sum(1 for a, b in zip(beats, beats[1:]) if a and not b) <= 3
    for variant in (("", False, True), ("APPROVE", True, False)):
        card = af.build_flash(af.flash_for(*variant, 0.0), 0.3)
        plates = roles(card, "alert_flash_plate")
        assert plates and len(roles(card, "alert_flash_plate_english")) == len(plates)


def test_the_card_takes_the_countdowns_place_for_a_few_seconds_and_not_with_reduced_motion(monkeypatch):
    from tests.helpers.gui_harness import make_gui_state
    from ui import flet_app as gui
    state = make_gui_state("eva")
    state.reduced_motion, state.directorate_animation = False, True
    state.magi_flash = af.flash_for("ESCALATE", False, False, 100.0)
    monkeypatch.setattr(gui.time, "monotonic", lambda: 101.0)
    assert gui._board_clock(state).data["state"] == "flash"
    monkeypatch.setattr(gui.time, "monotonic", lambda: 100.0 + af.FLASH_SECONDS + 1)
    assert gui._board_clock(state).data["state"] == "idle"
    monkeypatch.setattr(gui.time, "monotonic", lambda: 101.0)
    state.reduced_motion = True
    assert gui._board_clock(state).data["state"] == "idle"


# ---- LINE CHART, PROGRESS ------------------------------------------------------------------------------------------

def test_the_load_chart_raises_its_alarm_boxes_at_the_limit():
    calm = mp.line_chart([("CPU", [10, 40, 60], "amber")], limit=90, title="SYSTEM LOAD")
    hot = mp.line_chart([("CPU", [10, 95, 60], "amber"), ("GPU", [5, 6], "mint")], limit=90, title="SYSTEM LOAD")
    assert not calm.data["tripped"] and not roles(calm, "line_chart_alarm")
    assert [s.text for s in roles(hot, "line_chart_alarm")] == ["NEAR LIMIT", "DANGER"]
    assert sorted(s.data["series"] for s in roles(hot, "line_chart_status")) == ["CPU", "GPU"]


def test_the_telemetry_snapshot_draws_the_chart_only_on_the_magi_themes():
    from ui import flet_app as gui
    telemetry = {"history": {"cpu": [10, 20, "x"], "gpu": []}}
    text = lambda value, *a, **k: ft.Text(value)  # noqa: E731
    magi = gui._telemetry_history(THEMES["nerv"], telemetry, text)
    assert len(magi) == 1 and magi[0].data["role"] == "magi_line_chart"
    plain = gui._telemetry_history(THEMES["wh40k"], telemetry, text)
    assert plain and all(isinstance(c, ft.Text) for c in plain)


def test_the_progress_bar_counts_or_sweeps():
    assert mp.progress("x", 3, total=6).data["share"] == 0.5
    sweeping = mp.progress("x", None)
    assert sweeping.data["share"] is None and [c for c in walk(sweeping) if isinstance(c, ft.ProgressBar)]


def test_no_new_part_is_blurred():
    built = [ac.idle_clock(THEMES["eva"]), mcon.build_wall(CHECKS),
             ms.build_sync_panel(THEMES["eva"], ms.reading({}, []), {}, 0.0, moving=True),
             af.build_flash(af.flash_for("ESCALATE", False, False, 0.0), 0.5),
             mp.line_chart([("CPU", [10, 95], "amber")], limit=90, title="T")]
    for part in built:
        assert not [s for s in shapes_of(part) if getattr(getattr(s, "paint", None), "blur_image", None) is not None]

# ---- 10.31.1: the owner's look at the real window --------------------------------------------------------------------

def test_every_gradient_with_more_than_two_colours_names_its_stops():
    """Flutter stops a canvas at a gradient of three colours without stops: the external chassis drew black."""
    built = [mc.build_chassis(THEMES["eva"], "4:59:12", who="x", lamp="NORMAL", external=external,
                              state="counting", left=0) for external in (True, False)]
    built += [ac.idle_clock(THEMES["nerv"]), mcon.build_wall(CHECKS),
              ms.build_sync_panel(THEMES["eva"], ms.reading({}, []), {}, 0.0, moving=True),
              af.build_flash(af.flash_for("", False, True, 0.0), 0.5),
              mp.line_chart([("CPU", [10, 95], "amber")], limit=90, title="T")]
    gradients = [s.paint.gradient for part in built for s in shapes_of(part)
                 if getattr(getattr(s, "paint", None), "gradient", None) is not None]
    assert any(len(g.colors) == 3 for g in gradients)
    for g in gradients:
        assert len(g.colors) == 2 or (g.color_stops and len(g.color_stops) == len(g.colors))


def test_the_synchronization_waves_move_when_idle_and_with_motion_off():
    from tests.helpers.gui_harness import make_gui_state
    from ui import flet_app as gui
    state = make_gui_state("eva")
    state.reduced_motion, state.directorate_animation = False, True
    assert ms.find_harmonics(gui._board_sync(state)).data["moving"] is True
    state.reduced_motion = True  # 10.36.1: the owner wants them always moving
    assert ms.find_harmonics(gui._board_sync(state)).data["moving"] is True
