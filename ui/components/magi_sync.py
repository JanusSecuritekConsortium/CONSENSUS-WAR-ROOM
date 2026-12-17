"""EVA-UI's SYNCHRONIZATION 同期 panel and PHASE HARMONICS 同調波形 beside the MAGI board (10.31.0).

Owner, 14 Dec 2026, about https://www.ff.bio/ui/evangelion: "I don't know in which case we could use Synapse connector,
synchronization, or phase harmonics, but think a bit and proceed." On the original page they watch how far a unit's
channels drift out of phase. Here the channels are the three voters, and the panel shows how in tune they are, from
their answers only: it changes no vote.

Each voter that has answered stands at an angle: its confidence towards APPROVE (+90 degrees at full confidence) or
DENY (-90); an abstention or another hold stands at 0. The reference is the voters' mean angle, and a voter's offset is
how far it stands from it. As on EVA-UI: SYNC RATIO is the mean of max(0, cos offset) in per cent; past 30 degrees a
voter is OUT OF PHASE 位相逸脱, past 15 PHASE DRIFT 位相偏差, otherwise IN PHASE 同期. WORST OFFSET names the voter furthest
out, DRIFT the biggest change one answer made, OUT OF PHASE counts the voters past the limit. The PHASE CONVERGENCE plot
bends each voter's line down to its offset, inside or outside the limit band. PHASE HARMONICS draws the same as EVA-UI's
waveform: the signal tube, and the offset tube moved by the worst voter's offset, red past the limit. It runs all the
time (10.32.1) and stands still only with reduced motion. Before the first answer the panel says STANDBY 待機.

10.34.0 (owner, 15 Dec 2026: "Yes, follow GPU"): the waves' speed and height follow the graphics card's load, the
same reading as the telemetry's GPU gauge (CASPER on the MAGI themes): slow and low when the card is quiet, faster and
taller as it works harder, so a local model answering shows. The shown load eases towards each new reading instead of
jumping. Without a GPU reading the waves keep 10.31.0's fixed pace and height. The voters' offset still moves the
offset tube as before.

Credit: EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT License: the sync block
(sync-block.tsx, phase-plot.tsx, model.ts's reading, evangelion-sync.css's colours) and waveform.tsx (tubes, rings,
rails, crosshairs and the Original skin); full text in THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import flet as ft
import flet.canvas as cv

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.models import Theme
from ui.components import magi_look

WIDTH, HEIGHT = 330, 310
ROLE = "magi_sync"
HARMONICS_ROLE = "magi_harmonics"
PULSES_ROLE = "magi_sync_pulses"  # 10.37.0: the pulses running along the synchronization lines
CHANNELS = (AETERNUM, RATIONALIS, BELLATOR)
LIMIT = 30.0          # degrees: past it a voter is out of phase; past half of it, drifting (EVA-UI's threshold)
RANGE = 90.0          # the plot's scale runs from -90 to +90 degrees

# evangelion-sync.css, Original theme
FRAME = "#f08724"
INK = "#f4e8dc"
MUTED = ft.Colors.with_opacity(0.58, INK)
BG = "#060405"
LOCK, DRIFT, OUT, MINT = "#f3d76a", "#f08724", "#e31c18", "#5ee39b"
OUT_INK = "#3a0603"
FRAME_SOFT = ft.Colors.with_opacity(0.34, FRAME)
GRID = ft.Colors.with_opacity(0.2, FRAME)
BAND = ft.Colors.with_opacity(0.1, MINT)
BAND_EDGE = ft.Colors.with_opacity(0.55, MINT)
STATE_COLOUR = {"lock": LOCK, "drift": DRIFT, "out": OUT}
PLATES = {"standby": ("STANDBY", "待機", FRAME_SOFT, INK), "lock": ("IN PHASE", "同期", MINT, BG),
          "drift": ("PHASE DRIFT", "位相偏差", DRIFT, BG), "out": ("OUT OF PHASE", "位相逸脱", OUT, OUT_INK)}

# waveform.tsx's Original skin (HARMONICS_SKIN.original)
WAVE_BG = "#060405"
CROSS = ft.Colors.with_opacity(0.72, INK)
CARRIER = ft.Colors.with_opacity(0.42, "#af1610")
SIGNAL = (ft.Colors.with_opacity(0.9, "#487cff"), ft.Colors.with_opacity(0.9, "#d84eb4"),
          ft.Colors.with_opacity(0.92, "#f86024"))
TRIM = (ft.Colors.with_opacity(0.65, "#f06e34"), ft.Colors.with_opacity(0.92, "#e31c18"))
RAIL = INK

# 10.34.0: the waves follow the GPU load. Radians a second and the wave's height as a share of its box, at 0 % and
# 100 % load; FIXED_* is 10.31.0's look, kept when there is no GPU reading.
SPEED_IDLE, SPEED_FULL, FIXED_SPEED = 0.45, 3.6, 1.55
HEIGHT_IDLE, HEIGHT_FULL, FIXED_HEIGHT = 0.12, 0.44, 0.36
EASE_SECONDS = 1.2    # how quickly the shown load catches up with a new reading
PULSE_SECONDS = 2.4  # 10.37.0: the time a pulse takes from a voter's name to its point on the scale

APPROVING = {"APPROVE", "APPROVED", "CONDITIONAL", "CONDITIONAL_APPROVAL"}
DENYING = {"DENY", "DENIED"}


@dataclass(frozen=True)
class Reading:
    offsets: Dict[str, float] = field(default_factory=dict)   # degrees, for the voters that have answered
    ratio: Optional[float] = None
    worst: Optional[Tuple[str, float]] = None
    drift: Optional[Tuple[str, float]] = None
    states: Dict[str, str] = field(default_factory=dict)
    state: str = "standby"

    @property
    def out(self) -> List[str]:
        return [agent for agent, kind in self.states.items() if kind == "out"]


def angle(detail: Dict[str, object]) -> Optional[float]:
    """Where a voter's latest answer stands: +-90 degrees times its confidence, 0 for a hold; None without one."""
    if not detail or detail.get("validation_errors") or detail.get("backend") == "not-asked":
        return None
    vote = str(detail.get("vote") or "").upper()
    try:
        confidence = min(1.0, max(0.0, float(detail.get("confidence") or 0.0)))
    except (TypeError, ValueError):
        confidence = 0.0
    if vote in APPROVING:
        return RANGE * confidence
    if vote in DENYING:
        return -RANGE * confidence
    return 0.0 if vote else None


def offsets_of(details: Dict[str, Dict[str, object]]) -> Dict[str, float]:
    angles = {agent: angle(details.get(agent) or {}) for agent in CHANNELS}
    known = {agent: value for agent, value in angles.items() if value is not None}
    if not known:
        return {}
    reference = sum(known.values()) / len(known)
    return {agent: round(value - reference, 1) for agent, value in known.items()}


def state_of(offset: float) -> str:
    size = abs(offset)
    return "out" if size > LIMIT else "drift" if size > LIMIT / 2 else "lock"


def reading(details: Dict[str, Dict[str, object]], history: Sequence[Dict[str, float]] = ()) -> Reading:
    """The panel's numbers from the voters' latest answers; `history` holds the offsets after each earlier answer."""
    offsets = offsets_of(details)
    if not offsets:
        return Reading()
    ratio = 100.0 * sum(max(0.0, math.cos(math.radians(value))) for value in offsets.values()) / len(offsets)
    worst = max(offsets.items(), key=lambda item: abs(item[1]))
    drift = None
    earlier = [h for h in history if h != offsets]
    if earlier:
        before = earlier[-1]
        changes = {agent: value - before.get(agent, 0.0) for agent, value in offsets.items()}
        agent = max(changes, key=lambda key: abs(changes[key]))
        drift = (agent, round(changes[agent], 1))
    states = {agent: state_of(value) for agent, value in offsets.items()}
    order = {"lock": 0, "drift": 1, "out": 2}
    return Reading(offsets, round(ratio, 1), worst, drift, states, max(states.values(), key=order.get))


def signed(value: float) -> str:
    return f"+{value:g}" if value > 0 else "±0" if value == 0 else f"−{abs(value):g}"


def _family(text: str) -> str:
    return magi_look.family_for(text, bold=True)


def _text(x, y, value, color, size, *, align=None, data=None, max_width=None, family=None) -> cv.Text:
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=color, font_family=family or _family(value)),
                   alignment=align or ft.alignment.top_left, max_width=max_width,
                   max_lines=1 if max_width else None, ellipsis="…" if max_width else None, data=data)


def _poly(points, paint, data=None) -> cv.Path:
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=paint, data=data)


def _box(left, top, width, height, color, *, stroke=0.0, data=None) -> cv.Path:
    paint = (ft.Paint(color=color, stroke_width=stroke, style=ft.PaintingStyle.STROKE) if stroke
             else ft.Paint(color=color, style=ft.PaintingStyle.FILL))
    return _poly([(left, top), (left + width, top), (left + width, top + height), (left, top + height)], paint, data)


def _line(x1, y1, x2, y2, color, width=1.0, data=None) -> cv.Line:
    return cv.Line(x1, y1, x2, y2, ft.Paint(color=color, stroke_width=width), data=data)


# The phase plot in panel units (EVA-UI's 470 x 266 drawing made to fit the panel's width).
PLOT_LEFT, PLOT_RIGHT, PLOT_AXIS, PLOT_ROW0, PLOT_PITCH, PLOT_LEAD = 14, 316, 190, 124, 17, 72


def plot_x(offset: float) -> float:
    middle, half = (PLOT_LEFT + PLOT_RIGHT) / 2, (PLOT_RIGHT - PLOT_LEFT) / 2
    return middle + max(-RANGE, min(RANGE, offset)) / RANGE * half


def _readouts(result: Reading, names: Dict[str, str]) -> List[cv.Shape]:
    tiles = [
        ("SYNC RATIO", "同期率", "—" if result.ratio is None else f"{result.ratio:.1f}", "%", "MEAN COS OFFSET", INK),
        ("WORST OFFSET", "最大偏差", "—" if result.worst is None else signed(result.worst[1]), "°",
         names.get(result.worst[0], "") if result.worst else "", STATE_COLOUR.get(result.state, INK)
         if result.state in {"drift", "out"} else INK),
        ("DRIFT", "偏差速度", "—" if result.drift is None else signed(result.drift[1]), "°",
         names.get(result.drift[0], "") if result.drift else "", INK),
        ("OUT OF PHASE", "逸脱", f"{len(result.out)}/{len(CHANNELS)}", "", f"LIMIT ±{LIMIT:g}°",
         OUT if result.out else INK),
    ]
    width = (WIDTH - 4) / 4
    shapes: List[cv.Shape] = []
    for index, (label, japanese, value, unit, caption, ink) in enumerate(tiles):
        x = 2 + index * width
        if index:
            shapes.append(_line(x, 42, x, 94, FRAME_SOFT))
        shapes += [
            _text(x + 6, 45, label, MUTED, 8, data={"role": "sync_tile_label"}),
            _text(x + width - 6, 45, japanese, FRAME, 8, align=ft.alignment.top_right),
            _text(x + 6, 55, value + (unit if value != "—" else ""), ink, 24, family=magi_look.GOTHIC, data={"role": "sync_tile", "tile": label,
                                                                                  "value": value}),
            _text(x + 6, 83, caption, MUTED, 7, max_width=width - 10),
        ]
    return shapes


def _plot(result: Reading, names: Dict[str, str]) -> List[cv.Shape]:
    shapes: List[cv.Shape] = [
        _text(10, 101, "PHASE CONVERGENCE", FRAME, 10),
        _text(98, 102, "位相収束", FRAME, 9),
        _text(320, 102, "OFFSET °", FRAME, 9, align=ft.alignment.top_right),
        _box(plot_x(-LIMIT), PLOT_AXIS - 8, plot_x(LIMIT) - plot_x(-LIMIT), 8, BAND),
        _line(plot_x(-LIMIT), PLOT_AXIS - 8, plot_x(-LIMIT), PLOT_AXIS + 5, BAND_EDGE, 1.5),
        _line(plot_x(LIMIT), PLOT_AXIS - 8, plot_x(LIMIT), PLOT_AXIS + 5, BAND_EDGE, 1.5),
    ]
    for k, agent in enumerate(CHANNELS):
        y = PLOT_ROW0 + k * PLOT_PITCH
        offset = result.offsets.get(agent)
        kind = result.states.get(agent, "lock")
        colour = STATE_COLOUR[kind] if offset is not None else FRAME_SOFT
        shapes.append(_text(10, y - 6, names.get(agent, agent), OUT if kind == "out" and offset is not None else INK,
                            10, max_width=PLOT_LEAD - 14, data={"role": "sync_channel", "agent": agent}))
        start, corner, (end, _axis) = _line_points(k, offset)
        width = {"lock": 1.3, "drift": 1.5, "out": 1.8}[kind] if offset is not None else 1.0
        paint = ft.Paint(color=colour, stroke_width=width, style=ft.PaintingStyle.STROKE,
                         stroke_join=ft.StrokeJoin.ROUND, stroke_cap=ft.StrokeCap.ROUND)
        shapes.append(cv.Path([cv.Path.MoveTo(*start), cv.Path.LineTo(*corner), cv.Path.LineTo(end, PLOT_AXIS)],
                              paint=paint, data={"role": "sync_line", "agent": agent, "state": kind,
                                                 "offset": offset}))
        if offset is not None:
            shapes.append(_box(end - 3, PLOT_AXIS - 3, 6, 6, colour))
    shapes.append(_line(PLOT_LEFT, PLOT_AXIS, PLOT_RIGHT, PLOT_AXIS, FRAME, 2))
    for value in range(-90, 91, 15):
        x = plot_x(value)
        major = value % 30 == 0
        shapes.append(_line(x, PLOT_AXIS, x, PLOT_AXIS + (8 if value == 0 else 5 if major else 3),
                            INK if value == 0 else FRAME, 2 if value == 0 else 1.2))
        if major:
            shapes.append(_text(x, PLOT_AXIS + 7, signed(float(value)), INK if value == 0 else MUTED, 8,
                                align=ft.alignment.top_center))
    return shapes


HARMONICS_TOP, HARMONICS_BOTTOM = 230, 306


def gpu_load(telemetry: object) -> Optional[float]:
    """The GPU load from a telemetry snapshot, 0 to 1, or None when there is no usable reading."""
    latest = telemetry.get("latest") if isinstance(telemetry, dict) else None
    gpu = latest.get("gpu") if isinstance(latest, dict) else None
    value = gpu.get("usage_percent") if isinstance(gpu, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value):
        return None
    return min(1.0, max(0.0, float(value) / 100.0))


def wave_speed(load: Optional[float]) -> float:
    """Radians a second: slow at no load, fast at full load, 10.31.0's pace without a reading."""
    return FIXED_SPEED if load is None else SPEED_IDLE + (SPEED_FULL - SPEED_IDLE) * load


def wave_height(load: Optional[float]) -> float:
    """The wave's height as a share of its box: low at no load, tall at full load."""
    return FIXED_HEIGHT if load is None else HEIGHT_IDLE + (HEIGHT_FULL - HEIGHT_IDLE) * load


def ease_load(shown: Optional[float], target: Optional[float], seconds: float) -> Optional[float]:
    """The load the waves show after `seconds`, moving smoothly from `shown` towards the latest reading `target`."""
    if target is None or shown is None:
        return target
    return shown + (target - shown) * (1.0 - math.exp(-max(0.0, seconds) / EASE_SECONDS))


def _line_points(k: int, offset: Optional[float]) -> List[Tuple[float, float]]:
    """A synchronization line's corners: from the voter's name, along its row, then down to its point on the axis."""
    y = PLOT_ROW0 + k * PLOT_PITCH
    return [(PLOT_LEAD, y), (104 + k * 4, y), (plot_x(offset if offset is not None else 0.0), PLOT_AXIS)]


def _along(points: Sequence[Tuple[float, float]], share: float) -> Tuple[float, float]:
    """The point `share` (0 to 1) of the way along a line through `points`."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    left = max(0.0, min(1.0, share)) * sum(lengths)
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        if left <= length and length > 0:
            t = left / length
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        left -= length
    return points[-1]


def build_sync_pulses(result: Reading, now: float) -> ft.Container:
    """10.37.0 (owner, 18 Dec 2026: "Move all the time"): a pulse runs along each synchronization line, from the
    voter's name to its point on the scale, in the line's own colour. The lines stay where the reading puts them;
    only the pulses move. A voter that has not answered gets a faint pulse on its grey line."""
    shapes: List[cv.Shape] = []
    shares = {}
    for k, agent in enumerate(CHANNELS):
        offset = result.offsets.get(agent)
        colour = STATE_COLOUR[result.states.get(agent, "lock")] if offset is not None else FRAME_SOFT
        share = (now / PULSE_SECONDS + k / len(CHANNELS)) % 1.0
        shares[agent] = round(share, 3)
        x, y = _along(_line_points(k, offset), share)
        shapes += [cv.Circle(x, y, 5.0, ft.Paint(color=ft.Colors.with_opacity(0.28, colour))),
                   cv.Circle(x, y, 2.2, ft.Paint(color=colour if offset is not None else FRAME_SOFT),
                             data={"role": "sync_pulse", "agent": agent})]
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=PLOT_AXIS + 10)
    return ft.Container(canvas, left=0, top=0, width=WIDTH, height=PLOT_AXIS + 10,
                        data={"role": PULSES_ROLE, "shares": shares})


def build_harmonics(result: Reading, now: float, *, moving: bool, load: Optional[float] = None,
                    phase: Optional[float] = None) -> ft.Container:
    """PHASE HARMONICS: waveform.tsx's tubes for the voters' worst offset, one frame (still when not moving).

    10.34.0: `load` (0 to 1, the GPU load) sets the waves' height, and `phase` is how far they have run, which the
    window advances at `wave_speed(load)`; without a phase they run at that speed from `now`."""
    width, height = WIDTH - 4, HARMONICS_BOTTOM - HARMONICS_TOP
    top, bottom = 8.0, height - 8.0
    middle = (top + bottom) / 2
    amplitude = (bottom - top) * wave_height(load)
    span = math.pi * 2 * 1.25
    worst = result.worst[1] if result.worst else 0.0
    drift = math.radians(worst)
    run = (phase if phase is not None else now * wave_speed(load)) if moving else 0.0
    shapes: List[cv.Shape] = [_box(0, 0, width, height, WAVE_BG)]
    for column in range(1, 5):
        cx = width * column / 5
        for cy in (top + 10, middle, bottom - 10):
            shapes += [_line(cx - 5, cy, cx + 5, cy, CROSS, 1.2), _line(cx, cy - 5, cx, cy + 5, CROSS, 1.2)]

    def tube(offset: float, colours: Sequence[str], line_width: float, strands: int, rings: int, role: str):
        steps = 48
        for k in range(strands):
            f = k / max(1, strands - 1)
            colour = colours[0] if len(colours) == 1 else colours[0] if f < 0.35 else colours[1] if f < 0.7 \
                else colours[2]
            points = [(i / steps * width, middle + math.sin(i / steps * span - run + offset + f * 1.25)
                       * amplitude) for i in range(steps + 1)]
            shapes.append(cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]]],
                                  paint=ft.Paint(color=colour, stroke_width=line_width,
                                                 style=ft.PaintingStyle.STROKE),
                                  data={"role": role}))
        for i in range(rings, steps, rings or steps + 1):
            if not rings:
                break
            u = i / steps
            angle = u * span - run + offset
            y0, y1 = middle + math.sin(angle) * amplitude, middle + math.sin(angle + 1.25) * amplitude
            half = max(3.0, abs(y1 - y0) / 2)
            shapes.append(cv.Oval(u * width - 4, (y0 + y1) / 2 - half, 8, 2 * half,
                                  ft.Paint(color=colours[1], stroke_width=1, style=ft.PaintingStyle.STROKE)))

    tube(1.9 + drift * 0.7, [CARRIER], 1.6, 5, 0, "harmonics_carrier")
    tube(0.0, SIGNAL, 1.5, 11, 3, "harmonics_signal")
    tube(drift + 0.35, [TRIM[1] if abs(worst) > LIMIT else TRIM[0]], 1.3, 6, 0, "harmonics_offset")
    shapes += [_box(0, top - 2, width, 3, RAIL), _box(0, bottom - 1, width, 3, RAIL)]
    canvas = cv.Canvas(shapes=shapes, width=width, height=height)
    return ft.Container(canvas, left=2, top=HARMONICS_TOP, width=width, height=height,
                        data={"role": HARMONICS_ROLE, "moving": moving, "offset": worst, "load": load,
                              "height": round(amplitude, 2)})


def build_sync_panel(theme: Theme, result: Reading, names: Dict[str, str], now: float, *, moving: bool,
                     left: float = 0.0, top: float = 0.0, load: Optional[float] = None,
                     phase: Optional[float] = None) -> ft.Container:
    """The panel, WIDTH x HEIGHT, at (left, top) in the board's drawing."""
    label, japanese, fill, ink = PLATES[result.state]
    shapes: List[cv.Shape] = [
        _box(0, 0, WIDTH, HEIGHT, BG),
        _box(1, 1, WIDTH - 2, HEIGHT - 2, FRAME, stroke=2, data={"role": "sync_frame"}),
        _line(2, 40, WIDTH - 2, 40, FRAME, 2), _line(2, 96, WIDTH - 2, 96, FRAME, 2),
        _line(2, 212, WIDTH - 2, 212, FRAME, 2),
        # The title plate: SYNCHRONIZATION 同期 in a rounded outline.
        cv.Rect(10, 9, 150, 24, border_radius=6, paint=ft.Paint(color=FRAME, stroke_width=2,
                                                                 style=ft.PaintingStyle.STROKE)),
        _text(18, 12, "SYNCHRONIZATION", FRAME, 15, data={"role": "sync_title"}),
        _text(130, 14, "同期", FRAME, 13),
        # The status plate.
        _box(196, 11, 124, 20, fill, data={"role": "sync_plate", "state": result.state}),
        _text(203, 14, label, ink, 11, data={"role": "sync_status"}),
        _text(313, 15, japanese, ink, 10, align=ft.alignment.top_right, data={"role": "sync_status_japanese"}),
        *_readouts(result, names),
        *_plot(result, names),
        _text(10, 216, "PHASE HARMONICS //", FRAME, 10),
        _text(98, 217, "同調波形", FRAME, 9),
    ]
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "magi_sync_canvas"})
    panel = ft.Stack([canvas, build_sync_pulses(result, now),
                      build_harmonics(result, now, moving=moving, load=load, phase=phase)],
                     width=WIDTH, height=HEIGHT)
    return ft.Container(panel, left=left, top=top, width=WIDTH, height=HEIGHT,
                        data={"role": ROLE, "state": result.state, "ratio": result.ratio})


def find_harmonics(control) -> Optional[ft.Container]:
    """The waves inside a built board, for the fast tick."""
    return _find_role(control, HARMONICS_ROLE)


def find_sync_pulses(control) -> Optional[ft.Container]:
    """10.37.0: the synchronization lines' pulses inside a built board, for the fast tick."""
    return _find_role(control, PULSES_ROLE)


def _find_role(control, role: str) -> Optional[ft.Container]:
    stack, seen = [control], 0
    while stack and seen < 300:
        item = stack.pop()
        seen += 1
        if isinstance(getattr(item, "data", None), dict) and item.data.get("role") == role:
            return item
        content = getattr(item, "content", None)
        if content is not None:
            stack.append(content)
        stack.extend(getattr(item, "controls", None) or [])
    return None
