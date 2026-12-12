"""The tribunal board at the top of LIVE DELIBERATION (10.10.0, owner, 2 Dec 2026: "consensus is well inspired on
this, why not make under a deliberation you can see something like the picture", about the three-computer vote
screen from Neon Genesis Evangelion).

Three voter panels around the tribunal's name, each coloured by its latest answer (approve, deny, hold) or showing
that it is still deliberating; ARBITER's verdict sits below them, the motion on the left and the round and tally on
the right. Colours come from the theme. Each panel shows the theme's name for its voter, with the voter's own name
below (10.10.3). The two MAGI themes ("eva", "nerv") put MAGI in the middle. Since 10.12.0 each panel is outlined in
its voter's colour (the same colour marks that voter's answers below), the outline of a voter still answering pulses,
and the vote words, box titles and status follow the theme (ui/components/deliberation_style.py): the MAGI themes keep
the Japanese words of the original screen, and a themed word always has the English meaning on the small line. The
board only shows what the deliberation already reports; it changes no vote.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import flet as ft
import flet.canvas as cv

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.models import Theme
from ui.components.deliberation_style import style_for, vote_word, voter_color
from ui.components.monolith_panel import feedback_color

WIDTH, HEIGHT = 760, 310
MIN_SCALE = 0.45     # smaller than this the board's words cannot be read; it is cut at the sides instead
BOARD_SHARE = 0.4    # at most this share of LIVE DELIBERATION's height goes to the board
MAGI_THEMES = frozenset({"eva", "nerv"})
PULSE_SECONDS = 1.2  # the outline of a voter still answering dims and brightens at this pace

APPROVE_STATUSES = {"APPROVE", "APPROVED", "CONDITIONAL", "CONDITIONAL_APPROVAL"}
DENY_STATUSES = {"DENY", "DENIED"}
HOLD_STATUSES = {"ABSTAIN", "NO_CONSENSUS", "CAUTION", "ESCALATE", "DEADLOCK", "HUMAN_REVIEW_REQUIRED"}
WORKING_STATUSES = {"THINKING", "ANALYZING", "VOTING", "SYNCHRONIZING", "GENERATING", "WAITING", "LOADING"}
ERROR_STATUSES = {"ERROR", "OFFLINE"}

Point = Tuple[float, float]
# The picture's arrangement: one voter on top, two below on either side, ARBITER underneath.
PANELS: Dict[str, List[Point]] = {
    AETERNUM: [(290, 10), (470, 10), (470, 96), (446, 120), (314, 120), (290, 96)],
    RATIONALIS: [(275, 100), (350, 175), (350, 215), (275, 290), (180, 195)],
    BELLATOR: [(485, 100), (410, 175), (410, 215), (485, 290), (580, 195)],
}
# name position and rotation, vote word position, small line position and its width inside the panel
PANEL_TEXT = {
    AETERNUM: ((380, 28), 0.0, (380, 84), (380, 50), 170),
    RATIONALIS: ((236, 156), -math.pi / 4, (270, 205), (274, 234), 104),
    BELLATOR: ((524, 156), math.pi / 4, (490, 205), (486, 234), 104),
}
ARBITER_BOX = [(326, 250), (434, 250), (444, 260), (444, 306), (316, 306), (316, 260)]


def panel_state(status: str) -> Tuple[str, str]:
    """(kind, word) for a voter's status: kind is approve, deny, hold, working, error or idle."""
    normalized = str(status or "").upper()
    if normalized in APPROVE_STATUSES:
        return "approve", "APPROVE"
    if normalized in DENY_STATUSES:
        return "deny", "DENY"
    if normalized in HOLD_STATUSES:
        return "hold", normalized.replace("_", " ")
    if normalized in WORKING_STATUSES:
        return "working", "DELIBERATING"
    if normalized in ERROR_STATUSES:
        return "error", "ERROR"
    if normalized == "DEGRADED":
        return "idle", "DEGRADED"
    if normalized == "NOT_ASKED":
        return "idle", "NOT ASKED"
    if normalized == "CANCELLED":
        return "idle", "CANCELLED"
    return "idle", "STANDBY"


def voter_names(theme: Theme, agent: str) -> Tuple[str, str]:
    """(big name, small name): the theme's name for the voter with the voter's own name below, in every theme
    (owner, 3 Dec 2026: the names should follow the theme in LIVE DELIBERATION too). A MAGI theme shows CASPER-3,
    since MAGI already stands in the middle; the military theme shows LOGICAL ANALYSIS MATRIX over RATIONALIS."""
    node = str(theme.monolith_labels.get(agent, {}).get("node") or agent)
    if node.upper().startswith("MAGI "):
        node = node[5:]
    return (node, agent) if node != agent else (agent, "")


# A theme name longer than this is drawn smaller, on up to two lines, inside its panel (10.10.3).
SHORT_NAME = 12
LONG_NAME_SIZE = 11
LONG_NAME_WIDTH = {AETERNUM: 170, RATIONALIS: 116, BELLATOR: 116}
# The side panels' names sit just inside their outer slanted edge; two lines need a few pixels more room.
LONG_NAME_SHIFT = {AETERNUM: (0, 0), RATIONALIS: (4, 4), BELLATOR: (-4, 4)}


def name_layout(agent: str, name: str) -> Tuple[Point, float, Optional[float], Optional[int]]:
    """(position, size, max width, max lines) of a voter's big name on the board."""
    (x, y), *_ = PANEL_TEXT[agent]
    if len(name) <= SHORT_NAME:
        return (x, y), 15, None, None
    dx, dy = LONG_NAME_SHIFT[agent]
    return (x + dx, y + dy), LONG_NAME_SIZE, LONG_NAME_WIDTH[agent], 2


def _shade(color: str, amount: float) -> str:
    """Lighter towards white (amount > 0) or darker towards black (amount < 0)."""
    try:
        red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    except (ValueError, TypeError, IndexError):
        return color
    target = 255 if amount > 0 else 0
    return "#" + "".join(f"{round(c + (target - c) * abs(amount)):02x}" for c in (red, green, blue))


def fill_color(theme: Theme, kind: str) -> Optional[str]:
    """The fill of a decided panel; None for one that has not answered."""
    if kind == "approve":
        return feedback_color(theme, "APPROVE")
    if kind == "deny":
        return feedback_color(theme, "DENY")
    if kind == "hold":
        return theme.warning_color
    return None


PLAIN_VOTES = (APPROVE_STATUSES - {"CONDITIONAL", "CONDITIONAL_APPROVAL"}) | DENY_STATUSES


def status_words(theme: Theme, status: str, *, verdict: bool = False) -> Tuple[str, str, str]:
    """(kind, word, english) for a vote or verdict: the theme's word for a plain approve or deny (and a voter's hold),
    with `english` its exact English name, shown beside a themed word (10.12.0). A conditional approval keeps its exact
    English as the word, so it never looks like a plain approval (10.12.1, from the 3 Dec review); so does a hold
    verdict (NO CONSENSUS, ESCALATE...), because which kind of hold it is matters. The MAGI themes keep the Japanese
    words of the original screen."""
    kind, label = panel_state(status)
    normalized = str(status or "").upper()
    if kind not in {"approve", "deny", "hold"}:
        return kind, vote_word(style_for(theme), kind, label), label
    exact = normalized.replace("_", " ")
    if normalized in PLAIN_VOTES or (kind == "hold" and not verdict):
        return kind, vote_word(style_for(theme), kind, exact), exact
    return kind, exact, exact


def outline(theme: Theme, agent: str, kind: str, now: Optional[float] = None,
            reduced_motion: bool = False) -> Tuple[str, float]:
    """(colour, width) of a panel's outline: the voter's colour, pulsing while it answers; red on an error."""
    if kind == "error":
        return theme.error_color, 2
    color = voter_color(theme, agent)
    if kind != "working":
        return color, 3
    if now is not None and not reduced_motion and int(now / PULSE_SECONDS) % 2 == 0:
        color = _shade(color, -0.55)
    return color, 3.5


def _path(points: List[Point], paint: ft.Paint, data=None) -> cv.Path:
    elements = [cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*point) for point in points[1:]], cv.Path.Close()]
    return cv.Path(elements, paint=paint, data=data)


def _text(x: float, y: float, value: str, color: str, size: float, theme: Theme, *, bold: bool = False,
          center: bool = True, max_width: Optional[float] = None, max_lines: Optional[int] = None,
          rotate: float = 0.0, data=None) -> cv.Text:
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=color, font_family=theme.font_family,
                                                   weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL),
                   alignment=ft.alignment.center if center else ft.alignment.top_left,
                   text_align=ft.TextAlign.CENTER if center else ft.TextAlign.LEFT,
                   max_width=max_width, max_lines=max_lines, ellipsis="…" if max_lines else None,
                   rotate=rotate or None, data=data)


def _hexagon(cx: float, cy: float, radius: float) -> List[Point]:
    return [(cx + radius * math.cos(math.radians(30 + 60 * k)), cy + radius * math.sin(math.radians(30 + 60 * k)))
            for k in range(6)]


def _decor(theme: Theme, right_hexagons: bool = True) -> List[cv.Shape]:
    """Hexagon grids and a hazard stripe, as on the original screen; outline only, behind everything. The right-hand
    grid gives way to the activity-limit clock while a voter answers (10.26.0)."""
    faint = ft.Paint(color=ft.Colors.with_opacity(0.45, theme.secondary_color), stroke_width=1,
                     style=ft.PaintingStyle.STROKE)
    shapes: List[cv.Shape] = []
    for row in range(3):
        for column in range(4):
            x = 30 + column * 34 + (17 if row % 2 else 0)
            y = 168 + row * 30
            shapes.append(_path(_hexagon(x, y, 17), faint))
            if right_hexagons:
                shapes.append(_path(_hexagon(WIDTH - x, y, 17), faint))
    stripe = ft.Paint(color=theme.warning_color, style=ft.PaintingStyle.FILL)
    for index in range(7):
        x = 600 + index * 20
        shapes.append(_path([(x, 296), (x + 10, 284), (x + 20, 284), (x + 10, 296)], stripe))
    return shapes


def _info_box(theme: Theme, left: float, title: str, lines: List[Tuple[str, str]], role: str) -> List[cv.Shape]:
    outline = ft.Paint(color=theme.primary_color, stroke_width=1.5, style=ft.PaintingStyle.STROKE)
    box = [(left, 10), (left + 240, 10), (left + 240, 104), (left + 226, 118), (left, 118)]
    shapes: List[cv.Shape] = [_path(box, outline, data={"role": "board_box", "box": role}),
                              _text(left + 8, 16, title, theme.primary_color, 11, theme, bold=True, center=False,
                                    data={"role": "board_box_title", "box": role})]
    y = 34.0
    for value, kind in lines:
        size = 10 if kind != "large" else 12
        shapes.append(_text(left + 8, y, value, theme.text_color if kind != "accent" else theme.accent_color,
                            size, theme, center=False, max_width=224, max_lines=4 if kind == "body" else 1,
                            data={"role": "board_line", "box": role}))
        y += 54 if kind == "body" else 18
    return shapes


def build_deliberation_board(theme: Theme, statuses: Dict[str, str], *, proposal: str = "", round_label: str = "",
                             lifecycle: str = "", verdict: Optional[str] = None, now: Optional[float] = None,
                             reduced_motion: bool = False, space_width: Optional[float] = None,
                             space_height: Optional[float] = None, clock: Optional[ft.Control] = None) -> ft.Container:
    """The board as a fixed-size canvas, centred above the assessments, shrunk when the space for it is smaller.
    `clock` is the activity-limit countdown (ui/components/activity_clock.py), placed over the right-hand hexagons."""
    magi = theme.key in MAGI_THEMES
    style = style_for(theme)
    shapes: List[cv.Shape] = _decor(theme, right_hexagons=clock is None)
    tally = {"approve": 0, "deny": 0, "hold": 0}
    working = False
    connector = ft.Paint(color=theme.primary_color, stroke_width=3)
    shapes += [cv.Line(380, 120, 380, 132, connector), cv.Line(350, 195, 410, 195, connector)]
    for agent, points in PANELS.items():
        kind, word, english = status_words(theme, statuses.get(agent, ""))
        working = working or kind == "working"
        if kind in tally:
            tally[kind] += 1
        fill = fill_color(theme, kind)
        name, small = voter_names(theme, agent)
        (name_x, name_y), rotation, (word_x, word_y), (small_x, small_y), small_width = PANEL_TEXT[agent]
        if fill:
            top = min(y for _, y in points)
            bottom = max(y for _, y in points)
            paint = ft.Paint(style=ft.PaintingStyle.FILL, gradient=ft.PaintLinearGradient(
                (0, top), (0, bottom), [_shade(fill, 0.2), _shade(fill, -0.15)]))
            ink = theme.background_color
        else:
            paint = ft.Paint(color=theme.surface_color, style=ft.PaintingStyle.FILL)
            ink = theme.accent_color if kind == "working" else theme.error_color if kind == "error" else theme.text_color
        border, border_width = outline(theme, agent, kind, now, reduced_motion)
        shapes.append(_path(points, paint, data={"role": "board_panel", "agent": agent, "kind": kind}))
        shapes.append(_path(points, ft.Paint(color=border, stroke_width=border_width, style=ft.PaintingStyle.STROKE),
                            data={"role": "board_outline", "agent": agent}))
        (name_x, name_y), name_size, name_width, name_lines = name_layout(agent, name)
        shapes.append(_text(name_x, name_y, name, ink, name_size, theme, bold=True, rotate=rotation,
                            max_width=name_width, max_lines=name_lines, data={"role": "board_name", "agent": agent}))
        shapes.append(_text(word_x, word_y, word, ink, 24 if fill and magi else 18 if fill else 13, theme,
                            bold=True, max_width=150, data={"role": "board_word", "agent": agent, "kind": kind}))
        if word != english:
            small = f"{small} · {english}" if small else english  # the theme's word above, its meaning here
        shapes.append(_text(small_x, small_y, small, ink, 9, theme, max_width=small_width, max_lines=1,
                            data={"role": "board_small", "agent": agent}))
    shapes.append(_text(380, 146, "MAGI" if magi else "CONSENSUS", theme.primary_color, 20 if magi else 15, theme,
                        bold=True, data={"role": "board_centre"}))

    verdict_text = str(verdict or "").upper()
    verdict_kind = panel_state(verdict_text)[0] if verdict_text else ("working" if working else "idle")
    verdict_fill = fill_color(theme, verdict_kind)
    shapes.append(_path(ARBITER_BOX, ft.Paint(color=verdict_fill or theme.surface_color, style=ft.PaintingStyle.FILL),
                        data={"role": "board_arbiter", "kind": verdict_kind}))
    shapes.append(_path(ARBITER_BOX, ft.Paint(color=verdict_fill or theme.accent_color, stroke_width=2,
                                              style=ft.PaintingStyle.STROKE)))
    arbiter_ink = theme.background_color if verdict_fill else theme.text_color
    # The theme's word for a plain approve or deny verdict, its exact English above; any other verdict in English.
    _, verdict_word, verdict_english = status_words(theme, verdict_text, verdict=True)
    arbiter_title = f"ARBITER · {verdict_english}" if verdict_text and verdict_word != verdict_english else "ARBITER"
    shapes.append(_text(380, 262, arbiter_title, arbiter_ink, 9, theme, bold=True, max_width=124, max_lines=1,
                        data={"role": "board_arbiter_title"}))
    shapes.append(_text(380, 287, verdict_word if verdict_text else "AWAITING", arbiter_ink,
                        11, theme, bold=True, max_width=124, max_lines=2,
                        data={"role": "board_verdict", "kind": verdict_kind}))

    motion_title, resolution_title = style.motion, style.resolution
    status = (verdict_word if verdict_text else style.busy if working else str(lifecycle or "STANDBY").upper())
    shapes += _info_box(theme, 10, motion_title,
                        [(" ".join(str(proposal or "No proposal yet.").split()), "body")], "motion")
    shapes += _info_box(theme, WIDTH - 250, resolution_title,
                        [(round_label or "Waiting for the first round", "line"), (status, "accent"),
                         (f"APPROVE {tally['approve']} · DENY {tally['deny']} · HOLD {tally['hold']}", "line")],
                        "resolution")
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "deliberation_board_canvas"})
    if clock is not None:
        board = ft.Stack([canvas, clock], width=WIDTH, height=HEIGHT, clip_behavior=ft.ClipBehavior.HARD_EDGE)
    else:
        board = ft.Container(canvas, width=WIDTH, height=HEIGHT, clip_behavior=ft.ClipBehavior.HARD_EDGE)
    scale = board_scale(space_width, space_height)
    if scale < 1:
        # Drawn at full size, then shrunk from its top-left corner. In a Stack, a control placed by its left and top
        # keeps its own size, so the board is not squeezed before it is shrunk.
        board.left, board.top = 0, 0
        board.scale = ft.Scale(scale, alignment=ft.alignment.top_left)
        board = ft.Stack([board], width=WIDTH * scale, height=HEIGHT * scale, clip_behavior=ft.ClipBehavior.HARD_EDGE,
                         data={"role": "deliberation_board_scaled", "scale": scale})
    return ft.Container(board, alignment=ft.alignment.center, clip_behavior=ft.ClipBehavior.HARD_EDGE,
                        data={"role": "deliberation_board"})


def board_scale(space_width: Optional[float] = None, space_height: Optional[float] = None) -> float:
    """How much the board is shrunk to fit the space it has: 1 when it fits (it never grows), down to MIN_SCALE.

    Proposal 31 of the 2 Dec review (owner: "Yes, all of them", 4 Dec 2026): at its fixed 760 x 310 the board was
    cut off in a narrow window and left little room for the answers in a short one."""
    factors = [1.0]
    if space_width and space_width > 0:
        factors.append(space_width / WIDTH)
    if space_height and space_height > 0:
        factors.append(space_height / HEIGHT)
    return max(MIN_SCALE, min(factors))
