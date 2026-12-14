"""EVA-UI's SYNAPSE CONNECTORS 神経接続 wall on the MAGI themes' system checks screen (10.31.0).

Owner, 14 Dec 2026, about https://www.ff.bio/ui/evangelion: "I don't know in which case we could use Synapse connector
... but think a bit and proceed." On the original page it is a wall of chevron connectors, each seated (mint) or
severed (red). Here the wall stands for CONSENSUS's own connections: the checks of DIAGNOSTICS / SYSTEM CHECKS
(configuration, interface, model server, memory, AURELIUS, scheduled jobs...). The wall's columns are shared out among
the checks in order, left to right, and each check's name stands under its columns. A check that passed seats its
connectors, a failed one severs them, a degraded one severs every other one, and one still running stays severed until
it reports (faint mint, waiting, not red). The count at the top says how many are seated. It only shows what the checks found.

The drawing is EVA-UI's: the same columns, slopes, bar size (78 x 26, climbing 25), the small amber tab on each bar,
the amber wiring and the connector codes (E13, F21, KS-02351...), on the MAGI themes ("eva", "nerv") only.

Credit: EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT License: connectors.tsx
(geometry, columns and codes) and evangelion-connectors.css (colours); full text in THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import flet as ft
import flet.canvas as cv

from ui.components import magi_look

VIEW_W, WALL_H, HEAD = 1060, 520, 44   # the wall's units; the caption line sits above it
L, T, R, P = 78, 26, 25, 44            # bar length, thickness, climb over its length, row pitch
ON, OFF = "#55f0b1", "#c8150c"
PENDING = ft.Colors.with_opacity(0.22, ON)   # CONSENSUS's own: a check still running
TAB, TRACE, TEXT = "#e8902f", "#c96f22", "#fb8d4a"
BG = "#000000"
SCALE = 0.7                            # how big the wall stands on the screen
ROLE = "magi_connectors"


def _pad(n: int, width: int) -> str:
    return str(n).zfill(width)


@dataclass(frozen=True)
class Column:
    id: str
    x: float
    y0: float
    n: int
    slope: str
    step: int
    code: Callable[[int], str]
    pitch: float = P


# connectors.tsx's COLUMNS (the BORDER-LINE plate's two slots in column c are left as bars here).
COLUMNS: Tuple[Column, ...] = (
    Column("a", -6, -34, 13, "\\", 0, lambda i: f"R-{_pad(301 + i, 4)}"),
    Column("b", 124, 4, 10, "/", 1, lambda i: f"E{13 + i}"),
    Column("c", 240, -18, 12, "/", 2, lambda i: f"F{21 + i}"),
    Column("d", 356, -4, 8, "\\", 3, lambda i: f"C{40 + i}"),
    Column("e", 446, -4, 8, "/", 4, lambda i: f"C{48 + i}"),
    Column("f", 362, 394, 2, "-", 5, lambda i: f"MTA-{_pad(31 + i, 3)}", 36),
    Column("g", 452, 394, 2, "-", 5, lambda i: f"MTA-{_pad(41 + i, 3)}", 36),
    Column("h", 640, 6, 10, "/", 6, lambda i: f"KS-{_pad(2351 + i, 5)}"),
    Column("i", 782, 6, 8, "\\", 7, lambda i: f"KS-{_pad(2451 + i, 5)}"),
    Column("j", 892, -26, 12, "\\", 8, lambda i: f"G{22 + i}"),
    Column("k", 980, -26, 12, "/", 9, lambda i: f"G{40 + i}"),
)


def bar_points(column: Column, index: int) -> List[Tuple[float, float]]:
    """A bar's four corners: a slab with vertical ends whose long edges climb (/) or fall (\\) by R."""
    band = column.y0 + index * column.pitch
    climb = -R if column.slope == "/" else R if column.slope == "\\" else 0
    y = band + R if column.slope == "/" else band
    x = column.x
    return [(x, y), (x + L, y + climb), (x + L, y + climb + T), (x, y + T)]


def _tab(column: Column, index: int) -> List[Tuple[float, float]]:
    (x, y), *_ = bar_points(column, index)
    slope = (-R if column.slope == "/" else R if column.slope == "\\" else 0) / L
    return [(x + u, y + v + slope * u) for u, v in ((-1, -7.2), (13.5, -7.2), (13.5, 5.3), (-1, 5.3))]


def visible(points: Sequence[Tuple[float, float]]) -> bool:
    return min(y for _, y in points) >= -8 and max(y for _, y in points) <= WALL_H


# The columns as they stand side by side (the two short MTA rows sit under C40 and C48).
CLUSTERS: Tuple[Tuple[str, ...], ...] = (("a", "b"), ("c",), ("d", "f"), ("e", "g"), ("h",), ("i",), ("j", "k"))
WORST = {"FAILED": 0, "RUNNING": 1, "": 1, "DEGRADED": 2, "AVAILABLE": 3}


def shares(checks: Sequence[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """Each cluster's (name, status): the checks shared out in order, left to right. With more checks than clusters,
    a cluster carries several and shows the worst of them."""
    count = len(checks)
    if not count:
        return [("", "")] * len(CLUSTERS)
    out = []
    for index in range(len(CLUSTERS)):
        mine = ([checks[index * count // len(CLUSTERS)]] if count <= len(CLUSTERS) else
                [c for k, c in enumerate(checks) if k * len(CLUSTERS) // count == index])
        worst = min((str(s or "").upper() for _, s in mine), key=lambda s: WORST.get(s, 1))
        out.append((mine[0][0] + (f" +{len(mine) - 1}" if len(mine) > 1 else ""), worst))
    return out


def seated(status: str, index: int) -> bool:
    status = str(status or "").upper()
    if status == "AVAILABLE":
        return True
    if status == "DEGRADED":
        return index % 2 == 0
    return False

def _text(x, y, value, color, size, align=None, data=None) -> cv.Text:
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=color,
                                                  font_family=magi_look.family_for(value, bold=True)),
                   alignment=align or ft.alignment.top_left, data=data)


def _poly(points, color, data=None) -> cv.Path:
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL), data=data)


def build_wall(checks: Sequence[Tuple[str, str]], scale: float = SCALE) -> ft.Container:
    """The wall for (check name, status) pairs, in the order the checks ran."""
    by_id = {column.id: column for column in COLUMNS}
    cluster_of = {cid: index for index, ids in enumerate(CLUSTERS) for cid in ids}
    shared = shares(checks)
    height = WALL_H + HEAD + 58
    shapes: List[cv.Shape] = [cv.Rect(0, 0, VIEW_W, height, paint=ft.Paint(color=BG))]
    trace = ft.Paint(color=TRACE, stroke_width=1.4)
    total = on_count = 0
    bars: List[cv.Shape] = []
    lefts = sorted(column.x for column in COLUMNS)
    for column in COLUMNS:
        name, status = shared[cluster_of[column.id]]
        rows = [index for index in range(column.n) if visible(bar_points(column, index))]
        if not rows:
            continue
        # The amber wiring: a bus left of the column, a stub to each bar, a node where they meet.
        bus = column.x - 10
        ys = [HEAD + bar_points(column, index)[0][1] + T / 2 for index in rows]
        shapes.append(cv.Line(bus, min(ys), bus, max(ys), trace))
        for y in ys:
            shapes += [cv.Line(bus, y, column.x, y, trace), cv.Circle(bus, y, 2.2, ft.Paint(color=TRACE))]
        room = min([x for x in lefts if x > column.x] or [VIEW_W]) - (column.x + L + 5)
        for index in rows:
            points = [(x, y + HEAD) for x, y in bar_points(column, index)]
            lit = seated(status, index)
            total += 1
            on_count += lit
            # a check still running is not severed yet: its connectors wait, faint, until it reports
            waiting = str(status or "").upper() in ("RUNNING", "PENDING", "")
            colour = ON if lit else PENDING if waiting else OFF
            bars += [cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                             paint=paint)
                     for paint in (magi_look.glow_paints(colour, 0)[:2] if lit or not waiting else [])]
            bars += [_poly(points, colour, data={"role": "connector", "id": f"{column.id}{index}", "seated": lit,
                                                 "check": name}),
                     _poly([(x, y + HEAD) for x, y in _tab(column, index)], TAB)]
            code = column.code(index)
            if column.slope != "-" and room >= len(code) * 7 + 2:
                middle = sum(y for _, y in points) / 4
                bars.append(_text(column.x + L + 5, middle - 7, code, TEXT, 12))
    shapes += bars
    # Each check's name under its columns, on a bracket; a name too close to the one before drops a line.
    last_right, row = -1e9, 0
    spans: List[Tuple[str, str, List[str]]] = []
    for index, ids in enumerate(CLUSTERS):  # a check on neighbouring clusters gets one name over all of them
        name, status = shared[index]
        if spans and index and shared[index - 1] == (name, status):
            spans[-1][2].extend(ids)
        else:
            spans.append((name, status, list(ids)))
    for name, status, ids in spans:
        if not name:
            continue
        xs = [by_id[cid].x for cid in ids]
        left, right = min(xs), max(xs) + L
        middle = (left + right) / 2
        width = len(name) * 7.5
        row = 1 - row if middle - width / 2 < last_right + 6 else 0
        last_right = middle + width / 2
        colour = OFF if status in ("FAILED",) else TEXT
        y = HEAD + WALL_H + 6
        shapes += [cv.Line(max(2, left), y, right, y, ft.Paint(color=colour, stroke_width=1.4)),
                   _text(max(4 + width / 2, min(VIEW_W - 4 - width / 2, middle)), y + 4 + row * 20, name, colour, 13,
                         ft.alignment.top_center, data={"role": "connector_check", "check": name,
                                                        "status": status})]
    shapes += [
        cv.Rect(0, 0, VIEW_W, HEAD - 6, paint=ft.Paint(color=BG)),
        _text(8, 10, "SYNAPSE CONNECTORS //", TEXT, 18),
        _text(196, 11, "神経接続", TEXT, 16),
        _text(VIEW_W - 8, 10, f"SEATED {on_count}/{total}", ON if on_count == total and total else OFF, 18,
              ft.alignment.top_right, data={"role": "connector_count", "seated": on_count, "total": total}),
    ]
    canvas = cv.Canvas(shapes=shapes, width=VIEW_W, height=height, data={"role": "magi_connectors_canvas"})
    inner = ft.Container(canvas, width=VIEW_W, height=height, left=0, top=0,
                         scale=ft.Scale(scale, alignment=ft.alignment.top_left))
    return ft.Container(ft.Stack([inner], width=VIEW_W * scale, height=height * scale,
                                 clip_behavior=ft.ClipBehavior.HARD_EDGE),
                        width=VIEW_W * scale, height=height * scale,
                        data={"role": ROLE, "seated": on_count, "total": total})