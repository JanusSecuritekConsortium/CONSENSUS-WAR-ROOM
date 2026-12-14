"""EVA-UI's SWITCH, PROGRESS and LINE CHART on the MAGI themes (10.31.0).

Owner, 14 Dec 2026, sending https://www.ff.bio/ui/evangelion/components/switch, .../progress and .../line-chart:
"use it literally or if it can't be used literally as inspiration".

- switch_row: the system checks screen's three settings (animate, reduced motion, MAGI tones) as EVA-UI switch rows:
  a 44 x 22 box whose square thumb moves right and turns mint when on.
- progress: EVA-UI's progress bar: an amber label and a value over a framed 12-pixel track with a mint fill. The system
  checks screen shows how many checks have reported; while none has, the bar sweeps (indeterminate).
- line_chart: EVA-UI's line chart in its Original look, the monitor display: an amber ruler of ticks down the left,
  mint column rules with a field of + marks, an amber floor, glowing traces, a dashed red limit and red outlined
  alarm boxes (NEAR LIMIT, DANGER) once a value reaches the limit. The telemetry snapshot draws CPU and GPU load with it.

Credit: EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT License: evangelion.css
(switch, progress), progress.tsx, evangelion-meter.css, line-chart.tsx and the chart styles; full text in
THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Callable, List, Optional, Sequence, Tuple

import flet as ft
import flet.canvas as cv

from ui.components import magi_look

# EVA-UI's Original theme (evangelion.css)
BG, SURFACE, ACCENT, INK, MINT = "#060405", "#0b0607", "#f08724", "#f4e8dc", "#5ee39b"
BORDER = ft.Colors.with_opacity(0.5, ACCENT)
BORDER_SOFT = ft.Colors.with_opacity(0.24, ACCENT)
# the chart styles
AMBER, RED, CHART_MINT = "#ffa31a", "#ff3b28", "#5cf2b4"
TONES = {"amber": AMBER, "mint": CHART_MINT, "red": RED, "blue": "#5f7cff"}


# ---- switch -------------------------------------------------------------------------------------------------------

def switch(value: bool) -> ft.Container:
    """The 44 x 22 switch: amber frame and thumb when off; mint frame, mint thumb on the right when on."""
    colour = MINT if value else ACCENT
    thumb = ft.Container(width=16, height=16, bgcolor=colour)
    return ft.Container(thumb, width=44, height=22, padding=2,
                        alignment=ft.alignment.center_right if value else ft.alignment.center_left,
                        border=ft.border.all(1.5, colour),
                        bgcolor=ft.Colors.with_opacity(0.22, MINT) if value else BG,
                        data={"role": "magi_switch", "value": value})


def switch_row(label: str, value: bool, on_change: Optional[Callable] = None, *, data=None) -> ft.Container:
    """A whole row that switches when clicked; `on_change` gets an event whose control.value is the new value,
    like a checkbox's."""
    def toggle(_=None):
        if on_change is not None:
            on_change(SimpleNamespace(control=SimpleNamespace(value=not value)))

    return ft.Container(
        ft.Row([ft.Text(label, size=13, color=INK, font_family=magi_look.family_for(label, bold=True),
                        weight=ft.FontWeight.W_600, expand=True),
                switch(value)], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        padding=ft.padding.symmetric(10, 12), border=ft.border.all(1.5, BORDER_SOFT), bgcolor=SURFACE,
        on_click=toggle, ink=False, data=data if data is not None else {"role": "magi_switch_row", "value": value})


# ---- progress -----------------------------------------------------------------------------------------------------

def progress(label: str, value: Optional[float], *, total: float = 100, readout: Optional[str] = None,
             tone: str = "mint", data=None) -> ft.Container:
    """The progress bar: label and readout over the framed track. `value` None sweeps (indeterminate)."""
    colour = {"mint": MINT, "amber": ACCENT, "red": "#e31c18"}.get(tone, MINT)
    head = ft.Row([ft.Text(label.upper(), size=12, color=ACCENT, weight=ft.FontWeight.BOLD,
                           font_family=magi_look.family_for(label, bold=True), style=ft.TextStyle(letter_spacing=1)),
                   ft.Text(readout or ("" if value is None else f"{round(100 * value / (total or 1))}%"), size=12,
                           color=INK, font_family=magi_look.CONDENSED)],
                  alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
    share = None if value is None else max(0.0, min(1.0, value / (total or 1)))
    if share is None:
        fill: ft.Control = ft.ProgressBar(value=None, color=colour, bgcolor=BG, bar_height=9)
    else:
        fill = ft.Row([ft.Container(bgcolor=colour, expand=max(0, round(share * 1000))),
                       ft.Container(expand=max(0, 1000 - round(share * 1000)))], spacing=0, expand=True)
    track = ft.Container(fill, height=12, border=ft.border.all(1.5, BORDER), bgcolor=BG,
                         clip_behavior=ft.ClipBehavior.HARD_EDGE)
    return ft.Container(ft.Column([head, track], spacing=6), padding=ft.padding.only(14, 12, 14, 14),
                        border=ft.border.all(1.5, BORDER), bgcolor=SURFACE,
                        data={**(data if data is not None else {"role": "magi_progress"}), "share": share})


# ---- line chart ---------------------------------------------------------------------------------------------------

PAD_L, PAD_R, PAD_T, PAD_B = 46, 10, 10, 26


def _glow_line(points: Sequence[Tuple[float, float]], colour: str, width: float) -> List[cv.Shape]:
    path = [cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]]]
    core = ft.Paint(color=colour, stroke_width=width, style=ft.PaintingStyle.STROKE, stroke_join=ft.StrokeJoin.ROUND,
                    stroke_cap=ft.StrokeCap.ROUND)
    return [cv.Path(path, paint=paint) for paint in [*magi_look.glow_paints(colour, width), core]]


def _label(x, y, value, colour, size, align=None, data=None) -> cv.Text:
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=colour, weight=ft.FontWeight.BOLD,
                                                  font_family=magi_look.family_for(value, bold=True)),
                   alignment=align or ft.alignment.top_left, data=data)


def tripped(series: Sequence[Tuple[str, Sequence[float], str]], limit: Optional[float]) -> bool:
    return limit is not None and any(v >= limit for _, values, _ in series for v in values)


def line_chart(series: Sequence[Tuple[str, Sequence[float], str]], *, width: float = 496, height: float = 200,
               top: float = 100, limit: Optional[float] = None, ticks: int = 5, title: str = "", title_jp: str = "",
               title_english: str = "", unit: str = "%",
               alarm: Tuple[str, ...] = ("NEAR LIMIT", "DANGER")) -> ft.Container:
    """`series` holds (label, values, tone) with tone amber, mint, red or blue. The plot is `height` tall; the title
    and the series' current values stand above it."""
    head = 34 if title else 0
    iw, ih = width - PAD_L - PAD_R, height - PAD_T - PAD_B
    base = head + PAD_T + ih

    def y(v: float) -> float:
        return base - max(0.0, min(v, top)) / top * ih

    shapes: List[cv.Shape] = []
    if title:
        # the title in a thick rounded amber outline, its Japanese beside it, its English under that
        shapes += [cv.Rect(0, 2, 12 + len(title) * 9.6, 26, border_radius=8,
                           paint=ft.Paint(color=AMBER, stroke_width=3, style=ft.PaintingStyle.STROKE)),
                   _label(9, 6, title, AMBER, 17, data={"role": "line_chart_title"})]
        if title_jp:
            jx = 22 + len(title) * 9.6
            shapes += [_label(jx, 3, title_jp, ft.Colors.with_opacity(0.8, AMBER), 14),
                       _label(jx, 19, title_english, ft.Colors.with_opacity(0.8, AMBER), 8)]
        # the status boxes: each series' latest value
        x = width
        for label, values, tone in reversed(series):
            text = f"{label}: {values[-1]:.0f}{unit}" if values else f"{label}: --"
            w = len(text) * 7.4 + 14
            x -= w + 6
            colour = TONES.get(tone, AMBER)
            shapes += [cv.Rect(x, 4, w, 22, border_radius=7,
                               paint=ft.Paint(color=colour, stroke_width=2.5, style=ft.PaintingStyle.STROKE)),
                       _label(x + w / 2, 15, text, colour, 13, ft.alignment.center,
                              data={"role": "line_chart_status", "series": label})]
    mint_rule = ft.Paint(color=ft.Colors.with_opacity(0.85, CHART_MINT), stroke_width=1.6)
    cross = ft.Paint(color=ft.Colors.with_opacity(0.85, CHART_MINT), stroke_width=1.4)
    for i in range(5):  # column rules every quarter
        cx = PAD_L + i * iw / 4
        shapes.append(cv.Line(cx, head + PAD_T - 6, cx, base, mint_rule))
    marks = [top * i / ticks for i in range(ticks + 1)]
    for i in range(8):  # + marks on the eighths, at every labelled height
        cx = PAD_L + (i + 0.5) * iw / 8
        for t in marks[1:]:
            cy = y(t)
            shapes += [cv.Line(cx - 4, cy, cx + 4, cy, cross), cv.Line(cx, cy - 4, cx, cy + 4, cross)]
    amber = ft.Paint(color=AMBER, stroke_width=1.5)
    shapes.append(cv.Line(PAD_L - 8, head + PAD_T - 6, PAD_L - 8, base, ft.Paint(color=AMBER, stroke_width=2)))
    for i in range(ticks * 4 + 1):  # the ruler's small ticks
        my = base - i * ih / (ticks * 4)
        shapes.append(cv.Line(PAD_L - 12, my, PAD_L - 8, my, amber))
    for t in marks:
        shapes.append(_label(PAD_L - 14, y(t), f"{t:.0f}", AMBER, 12, ft.alignment.center_right))
    shapes += _glow_line([(PAD_L - 8, base), (width - PAD_R, base)], AMBER, 3)
    if limit is not None:  # dashed red limit
        ly, x = y(limit), PAD_L
        dash = ft.Paint(color=ft.Colors.with_opacity(0.75, RED), stroke_width=1.5)
        while x < width - PAD_R:
            shapes.append(cv.Line(x, ly, min(x + 6, width - PAD_R), ly, dash))
            x += 12
    for label, values, tone in series:
        values = list(values)
        if not values:
            continue
        n = len(values)
        points = [(PAD_L + (i * iw / (n - 1) if n > 1 else iw / 2), y(v)) for i, v in enumerate(values)]
        if n == 1:
            points.append((points[0][0] + 1, points[0][1]))
        shapes += _glow_line(points, TONES.get(tone, AMBER), 2.2)
    if tripped(series, limit):
        ay = head + PAD_T + ih * 0.46
        for word, size in zip(alarm, (19, 23)):
            w = len(word) * size * 0.46 + 18
            shapes += [cv.Rect(width - 18 - w, ay, w, size + 6, border_radius=8,
                               paint=ft.Paint(color=ft.Colors.with_opacity(0.7, "#000000"))),
                       cv.Rect(width - 18 - w, ay, w, size + 6, border_radius=8,
                               paint=ft.Paint(color=RED, stroke_width=3, style=ft.PaintingStyle.STROKE)),
                       _label(width - 18 - w / 2, ay + (size + 6) / 2, word, RED, size, ft.alignment.center,
                              data={"role": "line_chart_alarm"})]
            ay += size + 12
    total = head + height
    return ft.Container(cv.Canvas(shapes=shapes, width=width, height=total), width=width, height=total,
                        clip_behavior=ft.ClipBehavior.HARD_EDGE,
                        data={"role": "magi_line_chart", "tripped": tripped(series, limit)})
