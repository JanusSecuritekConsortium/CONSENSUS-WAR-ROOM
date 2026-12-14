"""The activity-limit countdown on the LIVE DELIBERATION board (10.26.0).

Owner, 12 Dec 2026, after the preview of the MAGI screen ideas (proposal 63): "Could you do the timer? That's exactly
how in Evangelion. Same ticking with milliseconds and everything else." It counts down the time a voter's model request
may take before it is given up: minutes, seconds and hundredths on segment digits, like the internal-power countdown on
the original screen. It starts when a voter's request starts, starts again for a correction or a backup model (each
request has its own limit), stops when the answer begins to arrive and turns red in the last minute.

The limit is the real one: `generation_timeout_seconds` (25 minutes) for a local model, and for an online voter the
time `core.llm.online.complete` allows (3 minutes over an API, 15 through a command-line tool). The clock only shows
what the deliberation reports; it changes nothing. On the MAGI themes a Japanese headline always has its English
underneath (owner, same day: "Capitals in Japanese, but always subtitles in English").

10.27.0 (owner: "add the new animations and colours crediting the original author"): the digits are EVA-UI's
bevelled seven segments (slanted 5 degrees, round colon dots, hundredths at 0.78 size on the same baseline), red on the
MAGI themes as on its Active Time Remaining countdown, and in the last minute they blink on EVA-UI's alarm beat (full
for half a second, then at 0.28). Credit: EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion,
MIT License (seven-seg.tsx, the countdown colours and eu-bc-alarm); full text in THIRD_PARTY_NOTICES.md.

10.28.0 (owner: "Download then the fonts necessary and implement the possible changes"): on the MAGI themes the lit
digits glow (EVA-UI's halation, red at alarm strength), the Japanese headline is in the squeezed Mincho and the English
lines in Barlow Condensed (ui/components/magi_look.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import math

import flet as ft
import flet.canvas as cv

from core.models import Theme
from ui.components import magi_look

# Where the clock sits on the 760 x 310 board: over the right-hand hexagon grid, under the RESOLUTION box.
LEFT, TOP, WIDTH, HEIGHT = 588, 124, 164, 158
TICK_SECONDS = 0.066     # about 15 redraws a second: the hundredths run, as on the original screen
LAST_MINUTE = 60.0       # the digits turn red (and blink) when less than this is left
ALARM_PERIOD = 1.0       # EVA-UI eu-bc-alarm: two beats of 500 ms, lit then dim
ALARM_DIM = 0.28
MAGI_THEMES = frozenset({"eva", "nerv"})
# EVA-UI's countdown red and its unlit segments; mint once the answer arrives (EVA-UI Original palette).
MAGI_DIGITS = {"counting": ("#ff2218", "#4c1412"), "reached": ("#ff2218", "#4c1412"),
               "stopped": ("#5ee39b", "#163b27")}
MAGI_BG = "#060405"
ROLE = "activity_clock"


@dataclass(frozen=True)
class Clock:
    started: float                  # time.monotonic() when the request started
    limit: float                    # seconds the request may take
    stopped: Optional[float] = None  # when the answer began to arrive; the clock stands still from then
    external: bool = False          # 10.31.0: an online route (EXTERNAL power on the MAGI countdown), not a local model


@dataclass(frozen=True)
class ClockWords:
    title: str
    title_english: str  # empty when the title is already English
    counting: Tuple[str, str]
    stopped: Tuple[str, str]
    reached: Tuple[str, str]


_MAGI = ClockWords("活動限界まで", "UNTIL ACTIVITY LIMIT", ("内部電源", "INTERNAL POWER · COUNTING"),
                   ("受信中", "ANSWER ARRIVING · CLOCK STOPPED"), ("活動限界", "LIMIT REACHED · BACKUP NEXT"))
_PLAIN_STATES = {"counting": ("COUNTING", "time left for this request"),
                 "stopped": ("ANSWER ARRIVING", "clock stopped"),
                 "reached": ("LIMIT REACHED", "the backup model is next")}
WORDS: Dict[str, ClockWords] = {
    "eva": _MAGI,
    "nerv": _MAGI,
    "military": ClockWords("REPLY WINDOW", "", ("COUNTING", "time left for this request"),
                           ("TRAFFIC INBOUND", "clock stopped"), ("WINDOW CLOSED", "the backup model is next")),
    "wh40k": ClockWords("COGITATION LIMIT", "", ("+++ COGITATING +++", "time left for this request"),
                        ("+++ REVELATION +++", "answer arriving, clock stopped"),
                        ("+++ LIMIT REACHED +++", "the backup model is next")),
    "helldivers": ClockWords("MISSION TIMER", "", ("IN PROGRESS", "time left for this request"),
                             ("TRANSMISSION", "answer arriving, clock stopped"), ("TIME UP", "the backup model is next")),
    "arasaka": ClockWords("ICE TIMEOUT", "", ("RUNNING", "time left for this request"),
                          ("DATA INBOUND", "clock stopped"), ("FLATLINED", "the backup model is next")),
}


def words_for(theme: Theme) -> ClockWords:
    return WORDS.get(theme.key) or ClockWords("TIME LIMIT", "", *(tuple(v) for v in _PLAIN_STATES.values()))


def answer_limit(agent_id: str, local_limit: float) -> float:
    """Seconds one request of this voter may take: its online route's limit, or the local model's."""
    try:
        from core.llm import online
        routes = online.routes_for(agent_id)
    except Exception:
        routes = []
    if not routes:
        return float(local_limit)
    if routes[0].provider.subscription:
        return max(online.DEFAULT_TIMEOUT_SECONDS, online.CLI_TIMEOUT_SECONDS)
    return float(online.DEFAULT_TIMEOUT_SECONDS)


def answer_external(agent_id: str) -> bool:
    """Whether the voter's first request goes to an online route (EXTERNAL power) rather than a local model."""
    try:
        from core.llm import online
        return bool(online.routes_for(agent_id))
    except Exception:
        return False


def remaining(clock: Clock, now: float) -> float:
    end = clock.stopped if clock.stopped is not None else now
    return max(0.0, clock.limit - max(0.0, end - clock.started))


def digits(seconds: float) -> str:
    """MM:SS:hh, hundredths last, as on the original screen; never more than 99 minutes."""
    hundredths = min(int(max(0.0, seconds) * 100), 99 * 6000 + 5999)
    minutes, rest = divmod(hundredths, 6000)
    return f"{minutes:02d}:{rest // 100:02d}:{rest % 100:02d}"


def phase(clock: Clock, now: float) -> str:
    if remaining(clock, now) <= 0:
        return "reached"
    return "stopped" if clock.stopped is not None else "counting"


def current(clocks: Dict[str, Clock], pending) -> Optional[Tuple[str, Clock]]:
    """The clock of the voter answering now (the latest started among those still pending)."""
    live = [(agent, clock) for agent, clock in clocks.items() if agent in pending]
    return max(live, key=lambda item: item[1].started) if live else None


# EVA-UI's seven segments (seven-seg.tsx, MIT, by Soham Waychal) in a 56 x 100 box: a top, b upper right, c lower
# right, d bottom, e lower left, f upper left, g middle. Bit i of a digit's mask lights segment i.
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
               "6": 0b1111101, "7": 0b0000111, "8": 0b1111111, "9": 0b1101111}
SKEW = math.tan(math.radians(-5))  # skewX(-5): the digits lean forward
DIGIT_SCALE = 0.355                # big digits are 100 units tall in the box: about 35 px
SMALL = 0.78                       # hundredths, sharing the big digits' baseline


def _path(points, color: str, data=None) -> cv.Path:
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL), data=data)


def _place(x0: float, y0: float, scale: float, top: float):
    """Box units to board pixels: scaled, moved, then slanted around the digits' top line."""
    def point(px: float, py: float) -> Tuple[float, float]:
        x, y = x0 + px * scale, y0 + py * scale
        return x + (y - top) * SKEW, y
    return point


def _digit_shapes(value: str, x: float, y: float, scale: float, top: float, on: str, off: str) -> List[cv.Shape]:
    place = _place(x, y, scale, top)
    if value == ":":
        return [cv.Circle(*place(9, cy), 5.2 * scale, ft.Paint(color=on, style=ft.PaintingStyle.FILL))
                for cy in (31, 69)]
    mask = DIGIT_MASKS.get(value, 0)
    return [_path([place(*point) for point in polygon], on if mask & (1 << index) else off)
            for index, polygon in enumerate(SEG_POLYS)]


def digit_layout(text: str, x: float, y: float) -> List[Tuple[str, float, float, float]]:
    """(character, left, top, scale) for MM:SS:hh, spaced as EVA-UI's countdown (64 units a digit, 20 a colon)."""
    out, cursor = [], x
    for index, character in enumerate(text):
        scale = DIGIT_SCALE * (SMALL if index >= 5 else 1)
        top = y + 100 * DIGIT_SCALE * (1 - SMALL) if index >= 5 else y
        out.append((character, cursor, top, scale))
        cursor += (20 if character == ":" else 64) * scale
    return out


def _text(x, y, value, color, size, theme, *, bold=False, data=None, max_width=None, glow=False) -> cv.Text:
    magi = magi_look.is_magi(theme)
    return cv.Text(x, y, value, style=ft.TextStyle(
                       size=size, color=color, font_family=magi_look.magi_family(theme, value, theme.font_family,
                                                                                bold=bold),
                       weight=ft.FontWeight.BOLD if bold and not magi else ft.FontWeight.NORMAL,
                       shadow=magi_look.glow() if glow and magi else None),
                   max_width=max_width, max_lines=1 if max_width else None, ellipsis="…" if max_width else None,
                   data=data)


def _glow(layout, color: str, *, alarm: bool) -> List[cv.Path]:
    """All lit segments' outlines as one shape, drawn widened and faint under the digits so they glow (three strokes a
    redraw keep the 15 fps tick cheap; no blur, which a real Flet window cannot draw, 10.28.2)."""
    elements = []
    for character, x, top, scale in layout:
        mask = DIGIT_MASKS.get(character, 0)
        place = _place(x, top, scale, 52.0)
        for index, polygon in enumerate(SEG_POLYS):
            if mask & (1 << index):
                points = [place(*point) for point in polygon]
                elements += [cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()]
    return [cv.Path(elements, paint=paint, data={"role": "clock_glow"})
            for paint in magi_look.glow_paints(color, 0, alarm=alarm)]


def alarm_lit(now: float) -> bool:
    """EVA-UI's alarm: lit for the first half of each second, dim for the second."""
    return now % ALARM_PERIOD < ALARM_PERIOD / 2


def build_activity_clock(theme: Theme, clock: Clock, who: str, now: float, *,
                         reduced_motion: bool = False, status: str = "") -> ft.Container:
    """The clock as a small canvas in board coordinates (placed at LEFT, TOP by the board). On the MAGI themes it is
    EVA-UI's whole countdown in its own column beside the board (10.31.0, ui/components/magi_countdown.py); `status`
    is the voter's request status (WAITING, LOADING, GENERATING), which lights its tempo lamp."""
    left = remaining(clock, now)
    state = phase(clock, now)
    if theme.key in MAGI_THEMES:
        from ui.components import magi_countdown
        return magi_countdown.build_chassis(
            theme, magi_countdown.digits(left, clock.limit >= 600), who=who, external=clock.external, state=state,
            lamp=magi_countdown.tempo(state, left, clock.limit, status), left=magi_countdown.LEFT,
            dimmed=(state == "reached" or (state == "counting" and left < LAST_MINUTE)) and not reduced_motion
            and not alarm_lit(now))
    words = words_for(theme)
    word, english = getattr(words, state)
    red = state == "reached" or (state == "counting" and left < LAST_MINUTE)
    magi = theme.key in MAGI_THEMES
    if magi:
        ink, off = MAGI_DIGITS[state]
    else:
        ink = theme.error_color if red else theme.accent_color if state == "stopped" else theme.warning_color
        off = ft.Colors.with_opacity(0.06, ink)
    # In the last minute the digits blink on the alarm beat (not with reduced motion).
    dimmed = red and not reduced_motion and not alarm_lit(now)
    lit = ft.Colors.with_opacity(ALARM_DIM, ink) if dimmed else ink
    shapes: List[cv.Shape] = [
        _path([(0, 0), (WIDTH, 0), (WIDTH, HEIGHT - 12), (WIDTH - 12, HEIGHT), (0, HEIGHT)],
              MAGI_BG if magi else theme.background_color),
        cv.Path([cv.Path.MoveTo(0, 0), cv.Path.LineTo(WIDTH, 0), cv.Path.LineTo(WIDTH, HEIGHT - 12),
                 cv.Path.LineTo(WIDTH - 12, HEIGHT), cv.Path.LineTo(0, HEIGHT), cv.Path.Close()],
                paint=ft.Paint(color=ink if red else theme.primary_color, stroke_width=1.5,
                               style=ft.PaintingStyle.STROKE)),
        _text(8, 5, words.title, theme.primary_color, 13 if magi else 12, theme, bold=True, glow=True,
              data={"role": "clock_title"}),
    ]
    if words.title_english:
        shapes.append(_text(8, 22, words.title_english, theme.primary_color, 8, theme, bold=True,
                            data={"role": "clock_title_english"}))
    shapes.append(_text(8, 35 if words.title_english else 27, who, theme.text_color, 9, theme, max_width=WIDTH - 16,
                        data={"role": "clock_who"}))
    # MM:SS large, hundredths smaller on the same baseline, as on the original display.
    text = digits(left)
    layout = digit_layout(text, 11.0, 52.0)
    if magi and not dimmed:
        shapes += _glow(layout, ink, alarm=red)  # the lit segments glow: faint wide outlines under them
    for character, x, top, scale in layout:
        shapes += _digit_shapes(character, x, top, scale, 52.0, lit, off)
    shapes.append(_text(8, 96, word, ink, 12 if magi else 11, theme, bold=True, glow=magi and not dimmed,
                        data={"role": "clock_state"}))
    shapes.append(_text(8, 112, english, theme.text_color, 8, theme, max_width=WIDTH - 16,
                        data={"role": "clock_state_english"}))
    # What is left of the limit, as a row of 16 cells.
    share = left / clock.limit if clock.limit else 0.0
    for cell in range(16):
        cx = 8 + cell * 9.2
        shapes.append(_path([(cx, 132), (cx + 6.5, 132), (cx + 6.5, 142), (cx, 142)],
                            lit if cell < round(16 * share) else off))
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "activity_clock_canvas"})
    return ft.Container(canvas, left=LEFT, top=TOP, width=WIDTH, height=HEIGHT,
                        data={"role": ROLE, "digits": text, "state": state})


def idle_clock(theme: Theme) -> Optional[ft.Container]:
    """The MAGI countdown while no voter answers: dashes, the STOP lamp, internal power (10.31.0). None on the other
    themes, whose clock only shows while a voter answers."""
    if theme.key not in MAGI_THEMES:
        return None
    from ui.components import magi_countdown
    return magi_countdown.build_chassis(theme, "-:--:--", who="STANDBY · NO VOTER ANSWERING", lamp="STOP",
                                        external=False, state="idle", left=magi_countdown.LEFT)


def find_clock(control) -> Optional[ft.Container]:
    """The clock inside a built board (it is rebuilt with the board, so it is looked up again each tick)."""
    stack, seen = [control], 0
    while stack and seen < 200:
        item = stack.pop()
        seen += 1
        if isinstance(getattr(item, "data", None), dict) and item.data.get("role") == ROLE:
            return item
        content = getattr(item, "content", None)
        if content is not None:
            stack.append(content)
        stack.extend(getattr(item, "controls", None) or [])
    return None
