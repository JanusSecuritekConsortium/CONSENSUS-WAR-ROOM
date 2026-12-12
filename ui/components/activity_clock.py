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
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import flet as ft
import flet.canvas as cv

from core.models import Theme

# Where the clock sits on the 760 x 310 board: over the right-hand hexagon grid, under the RESOLUTION box.
LEFT, TOP, WIDTH, HEIGHT = 588, 124, 164, 158
TICK_SECONDS = 0.066     # about 15 redraws a second: the hundredths run, as on the original screen
LAST_MINUTE = 60.0       # the digits turn red when less than this is left
ROLE = "activity_clock"


@dataclass(frozen=True)
class Clock:
    started: float                  # time.monotonic() when the request started
    limit: float                    # seconds the request may take
    stopped: Optional[float] = None  # when the answer began to arrive; the clock stands still from then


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


# Seven segments: a top, b upper right, c lower right, d bottom, e lower left, f upper left, g middle.
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
            "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def _segment(name: str, x: float, y: float, w: float, h: float, t: float) -> List[Tuple[float, float]]:
    """One bevelled segment of a digit whose box is (x, y, w, h), stroke thickness t."""
    half, mid, gap = t / 2, y + h / 2, 1.3
    if name in "adg":
        cy = {"a": y + half, "d": y + h - half, "g": mid}[name]
        x0, x1 = x + half + gap, x + w - half - gap
        return [(x0, cy), (x0 + half, cy - half), (x1 - half, cy - half), (x1, cy), (x1 - half, cy + half),
                (x0 + half, cy + half)]
    cx = x + half if name in "ef" else x + w - half
    y0, y1 = (y + half + gap, mid - gap) if name in "bf" else (mid + gap, y + h - half - gap)
    return [(cx, y0), (cx + half, y0 + half), (cx + half, y1 - half), (cx, y1), (cx - half, y1 - half),
            (cx - half, y0 + half)]


def _path(points, color: str, data=None) -> cv.Path:
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL), data=data)


def _digit_shapes(value: str, x: float, y: float, w: float, h: float, t: float, on: str, off: str) -> List[cv.Shape]:
    lit = SEGMENTS.get(value, "")
    return [_path(_segment(name, x, y, w, h, t), on if name in lit else off) for name in "abcdefg"]


def _text(x, y, value, color, size, theme, *, bold=False, data=None, max_width=None) -> cv.Text:
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=color, font_family=theme.font_family,
                                                   weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL),
                   max_width=max_width, max_lines=1 if max_width else None, ellipsis="…" if max_width else None,
                   data=data)


def build_activity_clock(theme: Theme, clock: Clock, who: str, now: float) -> ft.Container:
    """The clock as a small canvas in board coordinates (placed at LEFT, TOP by the board)."""
    words = words_for(theme)
    left = remaining(clock, now)
    state = phase(clock, now)
    word, english = getattr(words, state)
    red = state == "reached" or (state == "counting" and left < LAST_MINUTE)
    ink = theme.error_color if red else theme.accent_color if state == "stopped" else theme.warning_color
    off = ft.Colors.with_opacity(0.06, ink)
    shapes: List[cv.Shape] = [
        _path([(0, 0), (WIDTH, 0), (WIDTH, HEIGHT - 12), (WIDTH - 12, HEIGHT), (0, HEIGHT)], theme.background_color),
        cv.Path([cv.Path.MoveTo(0, 0), cv.Path.LineTo(WIDTH, 0), cv.Path.LineTo(WIDTH, HEIGHT - 12),
                 cv.Path.LineTo(WIDTH - 12, HEIGHT), cv.Path.LineTo(0, HEIGHT), cv.Path.Close()],
                paint=ft.Paint(color=ink if red else theme.primary_color, stroke_width=1.5,
                               style=ft.PaintingStyle.STROKE)),
        _text(8, 5, words.title, theme.primary_color, 12, theme, bold=True, data={"role": "clock_title"}),
    ]
    if words.title_english:
        shapes.append(_text(8, 22, words.title_english, theme.primary_color, 8, theme, bold=True,
                            data={"role": "clock_title_english"}))
    shapes.append(_text(8, 35 if words.title_english else 27, who, theme.text_color, 9, theme, max_width=WIDTH - 16,
                        data={"role": "clock_who"}))
    # MM:SS large, hundredths smaller and bottom-aligned, as on the original display.
    text = digits(left)
    x, y = 8.0, 54.0
    for index, character in enumerate(text):
        small = index >= 6
        w, h, t = (13.0, 23.0, 2.8) if small else (19.0, 33.0, 3.4)
        top = y + (33.0 - h)
        if character == ":":
            for dot in (top + h * 0.3, top + h * 0.72):
                shapes.append(_path([(x + 1, dot - 2), (x + 5, dot - 2), (x + 5, dot + 2), (x + 1, dot + 2)], ink))
            x += 8
            continue
        shapes += _digit_shapes(character, x, top, w, h, t, ink, off)
        x += w + 4
    shapes.append(_text(8, 96, word, ink, 11, theme, bold=True, data={"role": "clock_state"}))
    shapes.append(_text(8, 112, english, theme.text_color, 8, theme, max_width=WIDTH - 16,
                        data={"role": "clock_state_english"}))
    # What is left of the limit, as a row of 16 cells.
    share = left / clock.limit if clock.limit else 0.0
    for cell in range(16):
        cx = 8 + cell * 9.2
        shapes.append(_path([(cx, 132), (cx + 6.5, 132), (cx + 6.5, 142), (cx, 142)],
                            ink if cell < round(16 * share) else off))
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "activity_clock_canvas"})
    return ft.Container(canvas, left=LEFT, top=TOP, width=WIDTH, height=HEIGHT,
                        data={"role": ROLE, "digits": text, "state": state})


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
