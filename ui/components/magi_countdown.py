"""EVA-UI's ACTIVE TIME REMAINING countdown, as it is on the original page, beside the MAGI board (10.31.0).

Owner, 14 Dec 2026, about https://www.ff.bio/ui/evangelion: "We're already using the countdown backwards, so the
activity of remaining, but I want to be exactly like that, exactly like the one I'm referring to." The 10.26.0 clock was
a small box over the board's hexagons; on the MAGI themes ("eva", "nerv") it is now EVA-UI's whole countdown chassis in
its own column to the right of the board: the gradient beam on top, 活動限界まで with ACTIVE TIME REMAINING, the bevelled
seven-segment digits (M:SS:cc), the row of tempo lamps (STOP, SLOW, NORMAL, RACING, DANGER) and the power column
(内部 INTERNAL with its warning stripes, the 主電源供給システム MAIN ENERGY SUPPLY SYSTEM plate, 外部 EXTERNAL). The other
themes keep their own clock (ui/components/activity_clock.py).

What it shows is real, as before: the time left of the answering voter's model request. INTERNAL power is a local
model and EXTERNAL power an online route: then the chassis turns acid yellow and green, as EVA-UI's data-power
"external". The lamps: STOP while nobody answers or the answer is already arriving, SLOW while the request waits for
the model server or its model loads, NORMAL while it counts, RACING in the last quarter of the limit, DANGER in the last
minute or when the limit is reached. Two minute digits only when the limit is ten minutes or more (a local model has
25), since one digit cannot show it. The voter answering is named under the title, the one line EVA-UI does not have.

Credit: EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT License: seven-seg.tsx (digit
shapes and spacing) and the eu-countdown-chassis styles (colours, sizes, lamps and power boxes); full text in
THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import flet as ft
import flet.canvas as cv

from core.models import Theme
from ui.components import magi_look

WIDTH, HEIGHT = 330, 310
DIM_DIGITS = 0.28               # the last minute's dim half (activity_clock.ALARM_DIM)
ROLE = "activity_clock"          # the same role as the other themes' clock, so the board's tick finds it
# The MAGI board's drawing: SYNCHRONIZATION (ui/components/magi_sync.py, also 330 wide), the 760-wide board, this.
GAP = 12
BOARD_LEFT = WIDTH + GAP
LEFT = BOARD_LEFT + 760 + GAP
TOTAL_WIDTH = LEFT + WIDTH

# eu-countdown-chassis, Original theme: internal (crimson) and external (acid yellow and green) power.
POWER = {
    "internal": {"col": "#ff2218", "dim": "#4c1412", "beam": ["#ff281e", "#e81912"]},
    "external": {"col": "#f8ee18", "dim": "#4c420c", "beam": ["#ff7a14", "#f8ee18", "#38f078"]},
}
CHASSIS_BG = "#030203"           # rgb(3, 2, 3)
SEG_OFF = "#150909"              # rgb(21, 9, 9)
LAMP_INK = "#7c1c18"             # rgb(124, 28, 24)
LAMP_BG = "#060203"              # rgb(6, 2, 3)
LAMP_BAR = "#1a0808"             # rgb(26, 8, 8)
LAMP_ON = "#ff2218"              # a selected lamp, in both powers
POWER_BG = "#050203"             # rgb(5, 2, 3)
STRIPE = "#ff2218"               # the lit power box's stripes, in both powers
INK = "#f4e8dc"
TEMPOS = ("STOP", "SLOW", "NORMAL", "RACING", "DANGER")
RACING_SHARE = 0.25              # the last quarter of the limit
DANGER_SECONDS = 60.0

# seven-seg.tsx: a 56 x 100 cell; bit i of a digit's mask lights segment i (a top, b, c, d, e, f, g middle).
SEG_POLYS = (
    ((8, 2), (48, 2), (40, 14), (16, 14)),
    ((51, 5), (54, 10), (54, 46), (47, 49), (41, 42), (42, 16)),
    ((47, 51), (54, 54), (54, 90), (51, 95), (42, 84), (41, 58)),
    ((16, 86), (40, 86), (48, 98), (8, 98)),
    ((9, 51), (15, 58), (14, 84), (5, 95), (2, 90), (2, 54)),
    ((5, 5), (14, 16), (15, 42), (9, 49), (2, 46), (2, 10)),
    ((11, 50), (18, 43), (38, 43), (45, 50), (38, 57), (18, 57)),
)
DIGIT_MASKS = {"0": 0b0111111, "1": 0b0000110, "2": 0b1011011, "3": 0b1001111, "4": 0b1100110, "5": 0b1101101,
               "6": 0b1111101, "7": 0b0000111, "8": 0b1111111, "9": 0b1101111, "-": 0b1000000, " ": 0}
SKEW = math.tan(math.radians(-5))   # the digit group's skewX(-5)
DIGITS_TOP, DIGITS_HEIGHT = 58, 88  # where the digits sit in the chassis, and how tall they may be


def digits(seconds: float, long_minutes: bool) -> str:
    """M:SS:cc as on EVA-UI's countdown (MM:SS:cc when the limit needs two minute digits)."""
    hundredths = min(int(max(0.0, seconds) * 100), (99 if long_minutes else 9) * 6000 + 5999)
    minutes, rest = divmod(hundredths, 6000)
    return f"{minutes:0{2 if long_minutes else 1}d}:{rest // 100:02d}:{rest % 100:02d}"


def items(text: str) -> Tuple[List[Tuple[str, float, float, float]], float]:
    """(character, x, scale, y offset) in seven-seg.tsx's units, and the drawing's width: big minutes and seconds,
    the hundredths and their colon at 0.78 lowered by 22, as EvaCountdownDigits lays them out."""
    # EvaCountdownDigits: M at 6, colon 66, S at 86 and 150, small colon 212, cc at 230 and 280, 338 wide; a second
    # minute digit moves everything after it 64 to the right.
    out, x = [], 6.0
    minutes, _, rest = text.partition(":")
    seconds, _, hundredths = rest.partition(":")
    for character in minutes:
        out.append((character, x, 1.0, 0.0))
        x += 64
    x -= 4
    out.append((":", x, 1.0, 0.0))
    x += 20
    for index, character in enumerate(seconds):
        out.append((character, x, 1.0, 0.0))
        x += 64 if index == 0 else 62
    out.append((":", x, 0.78, 22.0))
    x += 18
    for index, character in enumerate(hundredths):
        out.append((character, x, 0.78, 22.0))
        x += 50 if index == 0 else 58
    return out, x


def _fill(points, color: str, data=None) -> cv.Path:
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL), data=data)


def _rect(left: float, top: float, width: float, height: float, color: str, *, stroke: float = 0.0,
          data=None) -> cv.Path:
    points = [(left, top), (left + width, top), (left + width, top + height), (left, top + height)]
    if not stroke:
        return _fill(points, color, data)
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=ft.Paint(color=color, stroke_width=stroke, style=ft.PaintingStyle.STROKE), data=data)


def _text(x: float, y: float, value: str, color: str, size: float, *, data=None, align=None,
          max_width: Optional[float] = None) -> cv.Text:
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=color,
                                                  font_family=magi_look.family_for(value, bold=True)),
                   alignment=align or ft.alignment.top_left, max_width=max_width,
                   max_lines=1 if max_width else None, ellipsis="…" if max_width else None, data=data)


def digit_shapes(text: str, left: float, top: float, width: float, height: float, on: str, *,
                 glow: bool) -> List[cv.Shape]:
    """The digits of `text` fitted into the box (left, top, width, height), lit segments in `on`."""
    layout, view_width = items(text)
    k = min(width / view_width, height / 104)

    def point(item_x: float, item_scale: float, y_off: float, px: float, py: float) -> Tuple[float, float]:
        gx, gy = item_x + px * item_scale, y_off + py * item_scale
        return left + (8 + gx + SKEW * gy) * k, top + (2 + gy) * k

    shapes: List[cv.Shape] = []
    lit_outline = []
    for character, x, scale, y_off in layout:
        if character == ":":
            for cy in (31, 69):
                cx, cyy = point(x, scale, y_off, 9, cy)
                shapes.append(cv.Circle(cx, cyy, 5.2 * scale * k, ft.Paint(color=on, style=ft.PaintingStyle.FILL)))
            continue
        mask = DIGIT_MASKS.get(character, 0)
        for index, polygon in enumerate(SEG_POLYS):
            points = [point(x, scale, y_off, *p) for p in polygon]
            lit = bool(mask & (1 << index))
            shapes.append(_fill(points, on if lit else SEG_OFF, data={"role": "countdown_segment", "lit": lit}))
            if lit:
                lit_outline += [cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()]
    if glow and lit_outline:  # EVA-UI's bloom on the lit segments: faint wider outlines under them, no blur
        shapes = [cv.Path(lit_outline, paint=paint, data={"role": "clock_glow"})
                  for paint in magi_look.glow_paints(on, 0, alarm=on == POWER["internal"]["col"])] + shapes
    return shapes


def _clip(polygon: List[Tuple[float, float]], normal: Tuple[float, float], limit: float,
          keep_above: bool) -> List[Tuple[float, float]]:
    """Sutherland-Hodgman against one half-plane: keep points p with normal . p >= limit (or <= when not above)."""
    def inside(p):
        value = normal[0] * p[0] + normal[1] * p[1]
        return value >= limit if keep_above else value <= limit

    def cross(p, q):
        a = normal[0] * p[0] + normal[1] * p[1]
        b = normal[0] * q[0] + normal[1] * q[1]
        t = (limit - a) / (b - a)
        return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

    out = []
    for index, current in enumerate(polygon):
        previous = polygon[index - 1]
        if inside(current):
            if not inside(previous):
                out.append(cross(previous, current))
            out.append(current)
        elif inside(previous):
            out.append(cross(previous, current))
    return out


def stripes(left: float, top: float, width: float, height: float, color: str) -> List[cv.Path]:
    """repeating-linear-gradient(-48deg, red 0 10px, dark 10px 20px) inside a box: its red bands as polygons."""
    angle = math.radians(-48)
    normal = (math.sin(angle), -math.cos(angle))  # the CSS gradient's direction (0deg points up)
    box = [(left, top), (left + width, top), (left + width, top + height), (left, top + height)]
    values = [normal[0] * x + normal[1] * y for x, y in box]
    start = math.floor(min(values) / 20) * 20
    bands = []
    offset = start
    while offset < max(values):
        band = _clip(_clip(box, normal, offset, True), normal, offset + 10, False)
        if len(band) >= 3:
            bands.append(_fill(band, color, data={"role": "countdown_stripes"}))
        offset += 20
    return bands


def gradient(begin: Tuple[float, float], end: Tuple[float, float], colors: List[str]) -> ft.PaintLinearGradient:
    """A left-to-right gradient with its colour stops always given (10.32.1). Flutter draws a gradient of more than two
    colours only with stops; without them it stops the whole canvas, which left the external-power chassis black."""
    count = len(colors)
    return ft.PaintLinearGradient(begin, end, list(colors), color_stops=[i / (count - 1) for i in range(count)])


def tempo(state: str, left: float, limit: float, status: str = "") -> str:
    """Which lamp is lit: STOP, SLOW, NORMAL, RACING or DANGER (see the module's note)."""
    if state == "reached" or (state == "counting" and left < DANGER_SECONDS):
        return "DANGER"
    if state != "counting":
        return "STOP"
    if str(status).upper() in {"WAITING", "LOADING"}:
        return "SLOW"
    if limit and left < limit * RACING_SHARE:
        return "RACING"
    return "NORMAL"


def build_chassis(theme: Theme, text: str, *, who: str, lamp: str, external: bool, state: str,
                  left: float, top: float = 0.0, dimmed: bool = False) -> ft.Container:
    """The whole chassis, WIDTH x HEIGHT, placed at (left, top) in the board's drawing. `dimmed` is the dim half of
    the last minute's blink (10.27.0): the digits fade and lose their glow."""
    power = POWER["external" if external else "internal"]
    col, dim = power["col"], power["dim"]
    beam = gradient((2, 0), (WIDTH - 2, 0), power["beam"])
    shapes: List[cv.Shape] = [
        _rect(0, 0, WIDTH, HEIGHT, CHASSIS_BG),
        _rect(2, 2, WIDTH - 4, 12, col, data={"role": "countdown_beam"}),
    ]
    shapes[-1].paint = ft.Paint(style=ft.PaintingStyle.FILL, gradient=beam)
    shapes += [
        _rect(1, 1, WIDTH - 2, HEIGHT - 2, col, stroke=2, data={"role": "countdown_frame"}),
        _text(12, 19, "活動限界まで", col, 18, data={"role": "clock_title"}),
        _text(110, 23, "ACTIVE TIME REMAINING", col, 13, data={"role": "clock_title_english"}),
        _text(12, 43, who, col, 10, max_width=WIDTH - 24, data={"role": "clock_who"}),
    ]
    shapes += digit_shapes(text, 12, DIGITS_TOP, WIDTH - 24, DIGITS_HEIGHT,
                           ft.Colors.with_opacity(DIM_DIGITS, col) if dimmed else col,
                           glow=state != "idle" and not dimmed)
    # The tempo lamps on the beam's gradient.
    lamps_top = DIGITS_TOP + DIGITS_HEIGHT + 6
    shapes.append(_rect(7, lamps_top, WIDTH - 14, 30, col))
    shapes[-1].paint = ft.Paint(style=ft.PaintingStyle.FILL, gradient=gradient((7, 0), (WIDTH - 7, 0), power["beam"]))
    cell = (WIDTH - 14 - 10 - 16) / 5
    for index, name in enumerate(TEMPOS):
        x = 12 + index * (cell + 4)
        on = name == lamp
        shapes += [
            _rect(x, lamps_top + 5, cell, 20, LAMP_BG),
            _text(x + cell / 2, lamps_top + 7, name, LAMP_ON if on else LAMP_INK, 10, align=ft.alignment.top_center,
                  data={"role": "countdown_lamp", "lamp": name, "on": on}),
            _rect(x, lamps_top + 19, cell, 5, LAMP_ON if on else LAMP_BAR),
        ]
    # The power column: INTERNAL, the plate, EXTERNAL.
    y = lamps_top + 36
    for name, japanese, lit in (("INTERNAL", "内部", not external), ("EXTERNAL", "外部", external)):
        ink = col if lit else dim
        box_top = y if name == "INTERNAL" else y + 74
        shapes += [_rect(12, box_top, WIDTH - 24, 38, POWER_BG),
                   _text(22, box_top + 1, japanese, ink, 18, data={"role": "countdown_power", "power": name,
                                                                    "lit": lit}),
                   _text(22, box_top + 26, name, ink, 9)]
        if lit:
            shapes += stripes(12 + (WIDTH - 24) * 0.66, box_top + 1.5, (WIDTH - 24) * 0.34 - 1.5, 35, STRIPE)
        shapes.append(_rect(12, box_top, WIDTH - 24, 38, ink, stroke=1.5))
    plate = y + 43
    shapes += [_rect(12, plate, WIDTH - 24, 26, col, stroke=1),
               _text(20, plate + 2, "主電源供給システム", col, 11),
               _text(20, plate + 16.5, "MAIN ENERGY SUPPLY SYSTEM", col, 7.5)]
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "activity_clock_canvas"})
    return ft.Container(canvas, left=left, top=top, width=WIDTH, height=HEIGHT,
                        data={"role": ROLE, "digits": text, "state": state, "lamp": lamp,
                              "power": "external" if external else "internal"})
