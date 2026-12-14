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

10.27.0 (owner, 12 Dec 2026: "add the new animations and colours crediting the original author"): on the MAGI themes
the board takes its colours from EVA-UI's Original theme, and the cores move as on the original screen. A core still
computing flickers amber at random, a vote locks on with two hard blinks, and 審議中 blinks on the one-second beat.
Credits (both MIT License, full texts in THIRD_PARTY_NOTICES.md):
- EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion: the palette (amber #f08724, mint
  #5ee39b, alert #e31c18, blue #4c96ff), the 500 ms beat and the blink shapes (eu-bc-alarm, eu-sync-blink).
- magi by gonzalo, https://github.com/gonzalo-/magi, Copyright (c) 2026 gonzalo@x61.sh: the core flicker timing
  (lit 70 to 260 ms, dark 50 to 230 ms, measured from the video).
No flash runs faster than three a second (EVA-UI's own limit), and with reduced motion nothing moves.

10.28.0 (owner, 12 Dec 2026: "Download then the fonts necessary and implement the possible changes"): on the MAGI
themes the board's edges and lit words glow (nothing is laid over the board: 10.28.4, 10.28.6), Japanese
words are set in the squeezed Mincho, English ones in Barlow Condensed and MAGI in League Gothic (all in
ui/components/magi_look.py, with the credits).

10.30.0 (owner, 13 Dec 2026: "now do the repair state"): while a voter's refused answer is asked again, or its backup
model takes over, red blocks cover its panel and a plate says so: 修復作業中 with REPAIR under it on the MAGI themes (the
"virus" and 修復作業中 of magi by gonzalo), each other theme in its own words. It clears when the voter's answer lands.
On the MAGI themes the blocks spread over the panel in three steps and the headline blinks on the beat.

10.31.0 (owner, 14 Dec 2026, about EVA-UI's page: the countdown "exactly like the one I'm referring to", and "think
a bit and proceed" on synchronization and phase harmonics): on the MAGI themes the board is flanked by EVA-UI's
SYNCHRONIZATION panel with PHASE HARMONICS on the left (how in tune the voters are, ui/components/magi_sync.py) and
its whole ACTIVE TIME REMAINING countdown on the right (ui/components/magi_countdown.py); the right-hand hexagons
stay. The other themes are unchanged.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

import flet as ft
import flet.canvas as cv

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.models import Theme
from ui.components import magi_countdown, magi_look
from ui.components.deliberation_style import style_for, vote_word, voter_color
from ui.components.monolith_panel import feedback_color

WIDTH, HEIGHT = 760, 310
MIN_SCALE = 0.45     # smaller than this the board's words cannot be read; it is cut at the sides instead
BOARD_SHARE = 0.4    # at most this share of LIVE DELIBERATION's height goes to the board
MAGI_THEMES = frozenset({"eva", "nerv"})
PULSE_SECONDS = 1.2  # the outline of a voter still answering dims and brightens at this pace

# 10.27.0: EVA-UI's Original palette on the MAGI themes' board (EVA-UI by Soham Waychal, MIT; see the module notes).
MAGI_AMBER = "#f08724"   # a core lit while it computes
MAGI_MINT = "#5ee39b"    # approve
MAGI_ALERT = "#e31c18"   # deny
MAGI_BLUE = "#4c96ff"    # the board's accent: a dark core's words, ARBITER waiting, the status line
MAGI_INK = "#f4e8dc"
MAGI_BG = "#060405"      # words on a lit or decided core
BEAT = 0.5               # EVA-UI's beat: every blink runs on 500 ms or on two beats
LOCK_SECONDS = 1.0       # a vote that lands blinks hard twice in this time (2 flashes a second)
SYNC_ON = 0.62           # 審議中 is fully lit for this share of each second, then dim (EVA-UI eu-sync-blink)
SYNC_DIM = 0.22
MIN_FLASH = 1 / 3        # one lit-and-dark cycle never takes less: at most 3 flashes a second
MOTION = "board_motion"
# 10.30.0: the repair state's blocks (cell size, block size) and the reason on its plate's small line.
REPAIR_CELL, REPAIR_BLOCK = 12, 9
REPAIR_WAVES = 3          # the blocks spread over a MAGI panel in this many steps, one beat apart
REPAIR_SHARE = 0.6        # share of the panel's cells that get a block
REPAIR_REASONS = {"correction": "ANSWER RE-ASKED", "backup": "BACKUP MODEL"}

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
    """The fill of a decided panel; None for one that has not answered. The MAGI themes use EVA-UI's mint and alert
    red (10.27.0)."""
    if theme.key in MAGI_THEMES and kind in {"approve", "deny"}:
        return MAGI_MINT if kind == "approve" else MAGI_ALERT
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
          rotate: float = 0.0, data=None, glow: bool = False, family: Optional[str] = None,
          alarm: bool = False) -> cv.Text:
    magi = theme.key in MAGI_THEMES
    return cv.Text(x, y, value, style=ft.TextStyle(
                       size=size, color=color,
                       font_family=family if family and magi else magi_look.magi_family(theme, value,
                                                                                         theme.font_family, bold=bold),
                       weight=ft.FontWeight.BOLD if bold and not magi else ft.FontWeight.NORMAL,
                       shadow=magi_look.glow(alarm) if glow and magi else None),
                   alignment=ft.alignment.center if center else ft.alignment.top_left,
                   text_align=ft.TextAlign.CENTER if center else ft.TextAlign.LEFT,
                   max_width=max_width, max_lines=max_lines, ellipsis="…" if max_lines else None,
                   rotate=rotate or None, data=data)


def accent(theme: Theme) -> str:
    return MAGI_BLUE if theme.key in MAGI_THEMES else theme.accent_color


_FLICKER: Dict[str, Tuple[float, List[float]]] = {}


def _flicker_plan(agent: str) -> Tuple[float, List[float]]:
    """A fixed random run of lit and dark spells for one core (magi's measured timing), repeated: lit 70 to 260 ms,
    dark 50 to 230 ms, a dark spell lengthened where needed so no lit-and-dark cycle is shorter than a third of a
    second. Fixed per voter, so the same moment always looks the same (and tests can check it)."""
    if agent not in _FLICKER:
        rng = random.Random(f"magi-flicker-{agent}")
        spells: List[float] = []
        for _ in range(24):
            lit = (70 + rng.randrange(191)) / 1000
            dark = max((50 + rng.randrange(181)) / 1000, MIN_FLASH - lit)
            spells += [lit, dark]
        _FLICKER[agent] = (sum(spells), spells)
    return _FLICKER[agent]


def flicker_lit(agent: str, now: float) -> bool:
    """Whether a computing core is lit at this moment."""
    period, spells = _flicker_plan(agent)
    position = now % period
    for index, spell in enumerate(spells):
        if position < spell:
            return index % 2 == 0
        position -= spell
    return True


def motion_state(data: dict, now: float) -> Tuple[bool, float]:
    """(visible, opacity) of one moving part of the board at this moment."""
    kind = data.get("kind")
    if kind == "flicker":
        return flicker_lit(str(data.get("agent")), now), 1.0
    if kind == "lock":
        since = now - float(data.get("since", 0.0))
        return 0 <= since < LOCK_SECONDS and since % BEAT >= BEAT / 2, 1.0
    if kind == "sync":
        return True, 1.0 if now % (2 * BEAT) < SYNC_ON * 2 * BEAT else SYNC_DIM
    if kind == "repair":
        return now - float(data.get("since", 0.0)) >= int(data.get("wave", 0)) * BEAT, 1.0
    return True, 1.0


def motion_parts(control) -> List[ft.Control]:
    """The moving parts inside a built board, for the fast tick in ui/flet_app.py."""
    found, stack, seen = [], [control], 0
    while stack and seen < 300:
        item = stack.pop()
        seen += 1
        if isinstance(getattr(item, "data", None), dict) and item.data.get("role") == MOTION:
            found.append(item)
            continue
        content = getattr(item, "content", None)
        if content is not None:
            stack.append(content)
        stack.extend(getattr(item, "controls", None) or [])
    return found


def _layer(shapes: List[cv.Shape], data: dict, now: float) -> ft.Container:
    visible, opacity = motion_state(data, now)
    return ft.Container(cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT), left=0, top=0, width=WIDTH,
                        height=HEIGHT, visible=visible, opacity=opacity, data={"role": MOTION, **data})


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


def _info_box(theme: Theme, left: float, title: str, lines: List[Tuple[str, str]], role: str,
              moving: Optional[List[cv.Shape]] = None) -> List[cv.Shape]:
    """A box of lines; an "accent" line goes to `moving` instead when it is given (it blinks on its own layer)."""
    outline = ft.Paint(color=theme.primary_color, stroke_width=1.5, style=ft.PaintingStyle.STROKE)
    box = [(left, 10), (left + 240, 10), (left + 240, 104), (left + 226, 118), (left, 118)]
    shapes: List[cv.Shape] = [_path(box, outline, data={"role": "board_box", "box": role}),
                              _text(left + 8, 16, title, theme.primary_color, 11, theme, bold=True, center=False,
                                    glow=True, data={"role": "board_box_title", "box": role})]
    y = 34.0
    for value, kind in lines:
        size = 10 if kind != "large" else 12
        target = moving if kind == "accent" and moving is not None else shapes
        target.append(_text(left + 8, y, value, theme.text_color if kind != "accent" else accent(theme),
                            size, theme, center=False, max_width=224, max_lines=4 if kind == "body" else 1,
                            glow=kind == "accent", data={"role": "board_line", "box": role}))
        y += 54 if kind == "body" else 18
    return shapes


def build_deliberation_board(theme: Theme, statuses: Dict[str, str], *, proposal: str = "", round_label: str = "",
                             lifecycle: str = "", verdict: Optional[str] = None, now: Optional[float] = None,
                             reduced_motion: bool = False, space_width: Optional[float] = None,
                             space_height: Optional[float] = None, clock: Optional[ft.Control] = None,
                             landed: Optional[Dict[str, float]] = None,
                             repairs: Optional[Dict[str, Tuple[str, float]]] = None,
                             sync: Optional[ft.Control] = None) -> ft.Container:
    """The board as a fixed-size canvas, centred above the assessments, shrunk when the space for it is smaller.
    `clock` is the activity-limit countdown (ui/components/activity_clock.py), placed over the right-hand hexagons.
    `landed` holds when each voter's latest vote arrived (time.monotonic()), for the MAGI lock-on blink.
    `repairs` holds, for a voter being repaired, why ("correction" or "backup") and since when (10.30.0).
    10.31.0: on the MAGI themes the drawing is wider: `sync` (ui/components/magi_sync.py) stands to the left of the
    board and `clock`, EVA-UI's whole countdown (ui/components/magi_countdown.py), to its right."""
    magi = theme.key in MAGI_THEMES
    moves = magi and now is not None and not reduced_motion  # 10.27.0: the MAGI cores flicker, lock on and blink
    layers: List[ft.Control] = []
    style = style_for(theme)
    shapes: List[cv.Shape] = _decor(theme, right_hexagons=clock is None or magi)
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
        dark_ink = MAGI_BG if magi else theme.background_color
        ink = dark_ink if fill else (accent(theme) if kind == "working" else theme.error_color if kind == "error"
                                     else theme.text_color)
        border, border_width = outline(theme, agent, kind, now, reduced_motion)
        if word != english:
            small = f"{small} · {english}" if small else english  # the theme's word above, its meaning here
        texts = (name, word, small)
        shapes += _panel(theme, agent, kind, points, fill, ink, border, border_width, texts, big=bool(fill))
        if moves and kind == "working":
            # A computing core: lit amber with dark words while the flicker says so, dark otherwise.
            layers.append(_layer(_panel(theme, agent, kind, points, MAGI_AMBER, dark_ink, border, border_width,
                                        texts, big=False, tagged=False), {"kind": "flicker", "agent": agent}, now))
        repair = (repairs or {}).get(agent)
        if repair and kind == "working":  # only while the voter is still answering: a landed vote clears it
            reason, since = repair
            waves, plate, headline = _repair(theme, agent, reason)
            if moves:
                layers += [_layer(blocks, {"kind": "repair", "agent": agent, "since": since, "wave": wave}, now)
                           for wave, blocks in enumerate(waves)]
                layers += [_layer(plate, {"kind": "still", "agent": agent}, now),
                           _layer(headline, {"kind": "sync", "agent": agent}, now)]
            else:
                shapes += [block for blocks in waves for block in blocks] + plate + headline
        since = (landed or {}).get(agent)
        if moves and fill and since is not None and 0 <= now - since < LOCK_SECONDS:
            # Lock-on: the decided core goes dark twice in its first second.
            veil = ft.Paint(color=theme.surface_color, style=ft.PaintingStyle.FILL)
            layers.append(_layer([_path(points, veil), _path(points, ft.Paint(
                color=border, stroke_width=border_width, style=ft.PaintingStyle.STROKE))],
                {"kind": "lock", "agent": agent, "since": since}, now))
    shapes.append(_text(380, 146, "MAGI" if magi else "CONSENSUS", theme.primary_color, 34 if magi else 15, theme,
                        bold=True, glow=True, family=magi_look.GOTHIC, data={"role": "board_centre"}))

    verdict_text = str(verdict or "").upper()
    verdict_kind = panel_state(verdict_text)[0] if verdict_text else ("working" if working else "idle")
    verdict_fill = fill_color(theme, verdict_kind)
    shapes.append(_path(ARBITER_BOX, ft.Paint(color=verdict_fill or theme.surface_color, style=ft.PaintingStyle.FILL),
                        data={"role": "board_arbiter", "kind": verdict_kind}))
    if magi:
        shapes += [_path(ARBITER_BOX, paint) for paint in magi_look.glow_paints(
            verdict_fill or accent(theme), 2, alarm=verdict_kind in {"deny", "error"})]
    shapes.append(_path(ARBITER_BOX, ft.Paint(color=verdict_fill or accent(theme), stroke_width=2,
                                              style=ft.PaintingStyle.STROKE)))
    arbiter_ink = (MAGI_BG if magi else theme.background_color) if verdict_fill else theme.text_color
    # The theme's word for a plain approve or deny verdict, its exact English above; any other verdict in English.
    _, verdict_word, verdict_english = status_words(theme, verdict_text, verdict=True)
    arbiter_title = f"ARBITER · {verdict_english}" if verdict_text and verdict_word != verdict_english else "ARBITER"
    shapes.append(_text(380, 262, arbiter_title, arbiter_ink, 9, theme, bold=True, max_width=124, max_lines=1,
                        data={"role": "board_arbiter_title"}))
    shapes.append(_text(380, 287, verdict_word if verdict_text else "AWAITING", arbiter_ink,
                        11, theme, bold=True, max_width=124, max_lines=2,
                        data={"role": "board_verdict", "kind": verdict_kind}))

    motion_title, resolution_title = style.motion, style.resolution
    # A themed verdict word keeps its English beside it (owner's rule: never Japanese alone; 10.28.0).
    verdict_line = (f"{verdict_word}  {verdict_english}" if verdict_word != verdict_english else verdict_word)
    status = (verdict_line if verdict_text else style.busy if working else str(lifecycle or "STANDBY").upper())
    shapes += _info_box(theme, 10, motion_title,
                        [(" ".join(str(proposal or "No proposal yet.").split()), "body")], "motion")
    blinking: Optional[List[cv.Shape]] = [] if moves and working and not verdict_text else None
    shapes += _info_box(theme, WIDTH - 250, resolution_title,
                        [(round_label or "Waiting for the first round", "line"), (status, "accent"),
                         (f"APPROVE {tally['approve']} · DENY {tally['deny']} · HOLD {tally['hold']}", "line")],
                        "resolution", moving=blinking)
    if blinking:
        layers.append(_layer(blinking, {"kind": "sync"}, now))  # 審議中 on the one-second beat
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "deliberation_board_canvas"})
    width = WIDTH
    if magi:
        # 10.31.0: SYNCHRONIZATION | board | ACTIVE TIME REMAINING, one drawing shrunk as a whole.
        width = magi_countdown.TOTAL_WIDTH
        # The board's own canvas stays first (what the tick and the checks look for), moved to the middle column.
        canvas.left, canvas.top = magi_countdown.BOARD_LEFT, 0
        for layer in layers:
            layer.left = (layer.left or 0) + magi_countdown.BOARD_LEFT
        board = ft.Stack([canvas, *layers, *([sync] if sync is not None else []),
                          *([clock] if clock is not None else [])],
                         width=width, height=HEIGHT, clip_behavior=ft.ClipBehavior.HARD_EDGE)
    elif clock is not None or layers:
        board = ft.Stack([canvas, *layers, *([clock] if clock is not None else [])], width=WIDTH, height=HEIGHT,
                         clip_behavior=ft.ClipBehavior.HARD_EDGE)
    else:
        board = ft.Container(canvas, width=WIDTH, height=HEIGHT, clip_behavior=ft.ClipBehavior.HARD_EDGE)
    scale = board_scale(space_width, space_height, width)
    if scale < 1:
        # Drawn at full size, then shrunk from its top-left corner. In a Stack, a control placed by its left and top
        # keeps its own size, so the board is not squeezed before it is shrunk.
        board.left, board.top = 0, 0
        board.scale = ft.Scale(scale, alignment=ft.alignment.top_left)
        board = ft.Stack([board], width=width * scale, height=HEIGHT * scale, clip_behavior=ft.ClipBehavior.HARD_EDGE,
                         data={"role": "deliberation_board_scaled", "scale": scale})
    return ft.Container(board, alignment=ft.alignment.center, clip_behavior=ft.ClipBehavior.HARD_EDGE,
                        data={"role": "deliberation_board"})


def _panel(theme: Theme, agent: str, kind: str, points: List[Point], fill: Optional[str], ink: str, border: str,
           border_width: float, texts: Tuple[str, str, str], *, big: bool, tagged: bool = True) -> List[cv.Shape]:
    """One voter's core: its fill, outline, theme name, vote word and small line."""
    name, word, small = texts
    (_, _), rotation, (word_x, word_y), (small_x, small_y), small_width = PANEL_TEXT[agent]
    tag = (lambda **data: data) if tagged else (lambda **data: None)
    if fill:
        top = min(y for _, y in points)
        bottom = max(y for _, y in points)
        paint = ft.Paint(style=ft.PaintingStyle.FILL, gradient=ft.PaintLinearGradient(
            (0, top), (0, bottom), [_shade(fill, 0.2), _shade(fill, -0.15)]))
    else:
        paint = ft.Paint(color=theme.surface_color, style=ft.PaintingStyle.FILL)
    (name_x, name_y), name_size, name_width, name_lines = name_layout(agent, name)
    halo = ([_path(points, paint) for paint in magi_look.glow_paints(border, border_width,
                                                                       alarm=kind in {"deny", "error"})]
            if tagged and theme.key in MAGI_THEMES else [])  # 10.28.0: the edge glows, a soft copy under it
    return [
        *halo,
        _path(points, paint, data=tag(role="board_panel", agent=agent, kind=kind)),
        _path(points, ft.Paint(color=border, stroke_width=border_width, style=ft.PaintingStyle.STROKE),
              data=tag(role="board_outline", agent=agent)),
        _text(name_x, name_y, name, ink, name_size, theme, bold=True, rotate=rotation, max_width=name_width,
              max_lines=name_lines, data=tag(role="board_name", agent=agent)),
        _text(word_x, word_y, word, ink, 24 if big and theme.key in MAGI_THEMES else 18 if big else 13, theme,
              bold=True, max_width=150, data=tag(role="board_word", agent=agent, kind=kind)),
        _text(small_x, small_y, small, ink, 9, theme, max_width=small_width, max_lines=1,
              data=tag(role="board_small", agent=agent)),
    ]


def _inside(point: Point, polygon: List[Point]) -> bool:
    """Whether a point lies inside a polygon (ray casting)."""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def repair_plate(agent: str) -> Tuple[float, float, float, float]:
    """(left, top, right, bottom) of the repair plate, over the voter's vote word."""
    (_, _), _, (x, y), _, _ = PANEL_TEXT[agent]
    half = 58 if agent == AETERNUM else 54
    return x - half, y - 18, x + half, y + 18


def repair_text_zones(agent: str, long_name: bool) -> List[Tuple[Point, float, float, float]]:
    """(centre, angle, half length, half height) of the panel's name and small line, which the blocks leave clear so
    the voter stays named. A long name is set smaller on up to two lines across the panel (name_layout)."""
    (x, y), rotation, _, (small_x, small_y), small_width = PANEL_TEXT[agent]
    if long_name:
        dx, dy = LONG_NAME_SHIFT[agent]
        name = ((x + dx, y + dy), rotation, LONG_NAME_WIDTH[agent] / 2 + 4, 15)
    else:
        name = ((x, y), rotation, 52, 10)
    return [name, ((small_x, small_y), 0.0, small_width / 2 + 2, 8)]


def _in_zone(point: Point, zone: Tuple[Point, float, float, float], margin: float) -> bool:
    (cx, cy), angle, half_length, half_height = zone
    x, y = point[0] - cx, point[1] - cy
    along = x * math.cos(angle) + y * math.sin(angle)
    across = -x * math.sin(angle) + y * math.cos(angle)
    return abs(along) <= half_length + margin and abs(across) <= half_height + margin


_REPAIR_CELLS: Dict[Tuple[str, bool], List[List[Point]]] = {}


def repair_cells(agent: str, long_name: bool = False) -> List[List[Point]]:
    """The top-left corners of a panel's blocks, in REPAIR_WAVES groups: a fixed random share of the cells wholly
    inside the panel and clear of the plate and the panel's words, so the same moment always looks the same."""
    if (agent, long_name) not in _REPAIR_CELLS:
        points = PANELS[agent]
        left, top, right, bottom = repair_plate(agent)
        rng = random.Random(f"magi-repair-{agent}")
        waves: List[List[Point]] = [[] for _ in range(REPAIR_WAVES)]
        xs, ys = [x for x, _ in points], [y for _, y in points]
        for row in range(int(min(ys)) + 4, int(max(ys)) - REPAIR_BLOCK, REPAIR_CELL):
            for column in range(int(min(xs)) + 4, int(max(xs)) - REPAIR_BLOCK, REPAIR_CELL):
                corners = [(column + dx, row + dy) for dx in (0, REPAIR_BLOCK) for dy in (0, REPAIR_BLOCK)]
                if not all(_inside(corner, points) for corner in corners):
                    continue
                if left - 2 < column + REPAIR_BLOCK and column < right + 2 and top - 2 < row + REPAIR_BLOCK \
                        and row < bottom + 2:
                    continue
                middle = (column + REPAIR_BLOCK / 2, row + REPAIR_BLOCK / 2)
                if any(_in_zone(middle, zone, REPAIR_BLOCK / 2) for zone in repair_text_zones(agent, long_name)):
                    continue
                if rng.random() < REPAIR_SHARE:
                    waves[rng.randrange(REPAIR_WAVES)].append((float(column), float(row)))
        _REPAIR_CELLS[(agent, long_name)] = waves
    return _REPAIR_CELLS[(agent, long_name)]


def _repair(theme: Theme, agent: str, reason: str) -> Tuple[List[List[cv.Shape]], List[cv.Shape], List[cv.Shape]]:
    """(block groups, plate, headline) of a voter's repair state: plain fills and strokes, nothing blurred (10.28.2).
    The headline is the theme's word (修復作業中 on the MAGI themes); the small line under it is always English."""
    magi = theme.key in MAGI_THEMES
    red = MAGI_ALERT if magi else theme.error_color
    block = ft.Paint(color=ft.Colors.with_opacity(0.85, red), style=ft.PaintingStyle.FILL)
    waves = [[cv.Rect(x, y, REPAIR_BLOCK, REPAIR_BLOCK, paint=block,
                      data={"role": "board_repair_block", "agent": agent}) for x, y in cells]
             for cells in repair_cells(agent, len(voter_names(theme, agent)[0]) > SHORT_NAME)]
    left, top, right, bottom = repair_plate(agent)
    box = [(left, top), (right, top), (right, bottom), (left, bottom)]
    words = style_for(theme).repair
    english = REPAIR_REASONS.get(reason, "REPAIR")
    if magi_look.has_japanese(words):
        english = f"REPAIR · {english}"  # the owner's rule: never Japanese alone
    centre = (left + right) / 2
    plate = [
        *([_path(box, paint) for paint in magi_look.glow_paints(red, 1.5, alarm=True)] if magi else []),
        _path(box, ft.Paint(color=MAGI_BG if magi else theme.background_color, style=ft.PaintingStyle.FILL),
              data={"role": "board_repair", "agent": agent, "reason": reason}),
        _path(box, ft.Paint(color=red, stroke_width=1.5, style=ft.PaintingStyle.STROKE)),
        _text(centre, bottom - 8, english, red, 8, theme, max_width=right - left - 6, max_lines=1,
              data={"role": "board_repair_reason", "agent": agent}),
    ]
    headline = [_text(centre, top + 12, words, red, 15 if magi else 11, theme, bold=True,
                      max_width=right - left - 6, max_lines=1, glow=magi, alarm=True,
                      data={"role": "board_repair_word", "agent": agent})]
    return waves, plate, headline


def board_scale(space_width: Optional[float] = None, space_height: Optional[float] = None,
                width: float = WIDTH) -> float:
    """How much the board is shrunk to fit the space it has: 1 when it fits (it never grows), down to MIN_SCALE.

    Proposal 31 of the 2 Dec review (owner: "Yes, all of them", 4 Dec 2026): at its fixed 760 x 310 the board was
    cut off in a narrow window and left little room for the answers in a short one. `width` is the whole drawing's
    (wider on the MAGI themes since 10.31.0)."""
    factors = [1.0]
    if space_width and space_width > 0:
        factors.append(space_width / width)
    if space_height and space_height > 0:
        factors.append(space_height / HEIGHT)
    return max(MIN_SCALE, min(factors))
