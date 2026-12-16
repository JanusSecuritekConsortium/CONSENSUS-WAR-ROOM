"""EVA-UI's ALERT FLASH card on the MAGI themes (10.31.0).

Owner, 14 Dec 2026, sending https://www.ff.bio/ui/evangelion/components/alert-flash among others: "you actually have a
bunch of things to implement one way or the other, use it literally or if it can't be used literally as inspiration".

On the original page it is a full-screen alarm card. Here it is contained: for FLASH_SECONDS after a vote that needs
the owner, it stands in the column of the ACTIVE TIME REMAINING countdown (never over the board, 10.28.6), then the
countdown comes back. Three looks, as in EVA-UI:

  emergency  the vote failed (SUBMISSION FAILED), or a voter failed and the vote could not finish (VOTER FAILED,
             10.33.0): black field, red chevron tapes that blink, 非常事態 plates, an
             orange word band scrolling left.
  danger     a voter flagged a critical risk: red field, a black band with the word in red, 危険 plates above and
             below, outlined corner tags; word and tags blink.
  alert      the verdict is ESCALATE or HUMAN REVIEW: orange-red field, black arrow tapes running inward, a black word
             that fades out while a caution bar takes its place.

Proposal 76 of the 15 Dec review (owner 16 Dec 2026: "proceed with proposals 74 to 77"): the card's seconds start
when the board is first on screen after the vote, not when the vote ends. A long vote often ends with the window
minimised, and since 10.33.0 nothing is drawn then, so the card used to run out unseen.

Every Japanese plate carries its English word under it. On the EMERGENCY plates (10.34.3, owner 16 Dec 2026: "make
the EMERGENCY English word readable") the English has its own line under the kanji, larger and clear of it; before,
it was 7.5 px and ran into the bottom of 非常事態. Blinking is at most 3 a second (EVA-UI's photosensitivity
cap); with reduced motion the card does not show at all and the countdown simply stays.

Credit: EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT License: alert-flash.tsx and
evangelion-alert-flash.css (looks, colours, proportions, timings); full text in THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import List, Optional, Tuple

import flet as ft
import flet.canvas as cv

from ui.components import magi_look

WIDTH, HEIGHT = 330, 310
FLASH_SECONDS = 4.0
MAX_RATE = 3.0
ROLE = "activity_clock"   # it stands where the countdown stands; the board's tick finds it the same way

GROUND, RED, RED_DEEP, WORD = "#000000", "#e3241b", "#6f0d08", "#ff7a22"
FIELD, FIELD_ALERT, INK = "#d9261c", "#ea451f", "#0d0302"


@dataclass(frozen=True)
class Flash:
    variant: str          # "emergency", "danger" or "alert"
    word: str
    jp: str
    english: str          # the English under the Japanese plates
    tag: str
    started: float        # time.monotonic(); moved to the moment the board is first on screen (proposal 76)
    seen: bool = False    # the board has been on screen since the card was raised


DEFAULTS = {
    "emergency": {"jp": "非常事態", "english": "EMERGENCY", "speed": 0.55, "rate": 2.0},
    "danger": {"jp": "危険", "english": "DANGER", "speed": 0.18, "rate": 2.0},
    "alert": {"jp": "警報", "english": "ALERT", "speed": 0.3, "rate": 1.0},
}


def flash_for(verdict: str, critical: bool, failed: bool, now: float, *, incomplete: bool = False) -> Optional[Flash]:
    """The card a finished vote raises, or None when it needs nobody.

    `incomplete` (proposal 72 of the 14 Dec 2026 review, owner 15 Dec: "proceed"): a voter's model failed, so the vote
    ended NO CONSENSUS without a normal verdict. It raises the same EMERGENCY card as a failed submission, tagged
    VOTER FAILED."""
    if failed:
        return Flash("emergency", "VOTE FAILED", "非常事態", "EMERGENCY", "SUBMISSION FAILED", now)
    if incomplete:
        return Flash("emergency", "VOTE FAILED", "非常事態", "EMERGENCY", "VOTER FAILED", now)
    if critical:
        return Flash("danger", "DANGER", "危険", "DANGER", "CRITICAL RISK", now)
    if verdict == "ESCALATE":
        return Flash("alert", "ESCALATE", "警報", "ALERT", "HUMAN DECISION", now)
    if verdict == "HUMAN_REVIEW_REQUIRED":
        return Flash("alert", "REVIEW", "警報", "ALERT", "HUMAN REVIEW", now)
    return None


def first_seen(flash: Optional[Flash], now: float) -> Optional[Flash]:
    """The card as the board first shows it: its FLASH_SECONDS start now (proposal 76). Seen cards stay as they are."""
    if flash is None or flash.seen:
        return flash
    return replace(flash, started=now, seen=True)


def showing(flash: Optional[Flash], now: float) -> bool:
    return flash is not None and 0 <= now - flash.started < FLASH_SECONDS


def blink_on(t: float, rate: float) -> bool:
    """EVA-UI's blink: full for the first half of each beat, nearly gone for the second (at most 3 a second)."""
    period = 1 / min(MAX_RATE, max(0.2, rate))
    return (t % period) < period / 2


def fade(t: float, rate: float) -> float:
    """EVA-UI's eu-af-fade over two beats: shown to 42 %, gone from 55 % to 88 %, back at 100 %."""
    period = 2 / min(MAX_RATE, max(0.2, rate))
    u = (t % period) / period
    if u <= 0.42:
        return 1.0
    if u < 0.55:
        return 1 - (u - 0.42) / 0.13
    if u <= 0.88:
        return 0.0
    return (u - 0.88) / 0.12


def _paint(color: str, opacity: float = 1.0, stroke: float = 0) -> ft.Paint:
    colour = color if opacity >= 1 else ft.Colors.with_opacity(max(0.0, opacity), color)
    if stroke:
        return ft.Paint(color=colour, stroke_width=stroke, style=ft.PaintingStyle.STROKE)
    return ft.Paint(color=colour, style=ft.PaintingStyle.FILL)


def _poly(points, color, opacity=1.0, data=None) -> cv.Path:
    return cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                   paint=_paint(color, opacity), data=data)


def _text(x, y, value, color, size, opacity=1.0, align=None, family=None, data=None, spacing=None) -> cv.Text:
    colour = color if opacity >= 1 else ft.Colors.with_opacity(max(0.0, opacity), color)
    return cv.Text(x, y, value, style=ft.TextStyle(size=size, color=colour, weight=ft.FontWeight.W_800,
                                                  font_family=family or magi_look.family_for(value, bold=True),
                                                  letter_spacing=spacing),
                   alignment=align or ft.alignment.top_left, data=data)


def _clip_x(points, left, right) -> List[Tuple[float, float]]:
    """Cut a polygon at two upright lines (the canvas has no clipping of its own)."""
    def cut(pts, inside, cross):
        out = []
        for i, p in enumerate(pts):
            q = pts[i - 1]
            if inside(p):
                if not inside(q):
                    out.append(cross(q, p))
                out.append(p)
            elif inside(q):
                out.append(cross(q, p))
        return out

    def at(x):
        return lambda a, b: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / ((b[0] - a[0]) or 1e-9))

    pts = cut(list(points), lambda p: p[0] >= left, at(left))
    return cut(pts, lambda p: p[0] <= right, at(right)) if pts else []


def _word_track(flash: Flash, t: float, top: float, height: float, size: float, color: str, opacity: float,
                still: bool) -> List[cv.Shape]:
    """The big word: centred and still, or repeated and scrolling left, one word length per 1/speed seconds."""
    family = magi_look.CONDENSED_BOLD
    advance = len(flash.word) * size * 0.47 + size * 0.28
    middle = top + height / 2
    if still:
        return [_text(WIDTH / 2, middle, flash.word, color, size, opacity, ft.alignment.center, family,
                      data={"role": "alert_flash_word"})]
    shift = (t * DEFAULTS[flash.variant]["speed"]) % 1 * advance
    count = int(WIDTH / advance) + 2
    return [_text(k * advance - shift, middle, flash.word, color, size, opacity, ft.alignment.center_left, family,
                  data={"role": "alert_flash_word"}) for k in range(count)]


# Where the ink sits inside a line of text, as shares of the size below the text's top (measured from the fonts):
# the squeezed Mincho's kanji run from 0.30 to 1.25, Barlow Condensed Bold's capitals from 0.29 to 1.01.
MINCHO_INK = (0.30, 1.25)
CAPS_INK = (0.29, 1.01)
PLATE_PAD, PLATE_GAP = 2.5, 2.4
EMERGENCY_ENGLISH = 10.0
ENGLISH_SPACING = 0.6


def stacked_plate_height(size: float, english_size: float) -> float:
    """A plate whose English has its own line: padding, the kanji's ink, a gap, the capitals' ink, padding."""
    kanji = (MINCHO_INK[1] - MINCHO_INK[0]) * size
    caps = (CAPS_INK[1] - CAPS_INK[0]) * english_size
    return PLATE_PAD + kanji + PLATE_GAP + caps + PLATE_PAD


def _plate(x, y, jp, english, fg, border, bg=None, size=18.6, opacity=1.0,
           english_size: Optional[float] = None) -> List[cv.Shape]:
    """A kanji plate with its English under the kanji (never Japanese alone).

    With `english_size` (the EMERGENCY plates, 10.34.3) the English gets a line of its own under the kanji's ink,
    instead of a small word laid over the kanji's lower edge."""
    if english_size:
        w = max(len(jp) * size * 1.08, len(english) * english_size * 0.62) + 2 * size * 0.25
        h = stacked_plate_height(size, english_size)
        jp_top = y + PLATE_PAD - MINCHO_INK[0] * size
        english_top = y + PLATE_PAD + (MINCHO_INK[1] - MINCHO_INK[0]) * size + PLATE_GAP - CAPS_INK[0] * english_size
        english_style = (english_size, ENGLISH_SPACING)
    else:
        w = max(len(jp) * size * 1.08, len(english) * 5.2) + 2 * size * 0.25
        h = size * 1.62
        jp_top, english_top, english_style = y + 2, y + h - 9.5, (7.5, None)
    shapes: List[cv.Shape] = []
    if bg:
        shapes.append(cv.Rect(x - w / 2, y, w, h, paint=_paint(bg, opacity)))
    shapes += [cv.Rect(x - w / 2, y, w, h, paint=_paint(border, opacity, stroke=1.6)),
               _text(x, jp_top, jp, fg, size, opacity, align=ft.alignment.top_center, family=magi_look.MINCHO,
                     data={"role": "alert_flash_plate"}),
               _text(x, english_top, english, fg, english_style[0], opacity, align=ft.alignment.top_center,
                     data={"role": "alert_flash_plate_english"}, spacing=english_style[1])]
    return shapes


def _emergency(flash: Flash, t: float, still: bool) -> List[cv.Shape]:
    row, band = HEIGHT / 3.1, HEIGHT * 1.1 / 3.1
    rate = DEFAULTS["emergency"]["rate"]
    tape = 1.0 if still or blink_on(t, rate) else 0.06
    shapes: List[cv.Shape] = [cv.Rect(0, 0, WIDTH, HEIGHT, paint=_paint(GROUND))]
    for top, down in ((0, False), (row + band, True)):
        # the chevron tape: EVA-UI's 160 x 80 tile, 62 % of the row tall, repeated across
        tall = row * 0.62
        k = tall / 80
        y0 = top + (row - tall) / 2
        tile = [(0, 80), (80, 8), (160, 80), (128, 80), (80, 36), (32, 80)]
        for n in range(int(WIDTH / (160 * k)) + 2):
            pts = [(n * 160 * k + x * k, y0 + ((80 - y) if down else y) * k) for x, y in tile]
            pts = _clip_x(pts, 0, WIDTH)
            if len(pts) >= 3:
                shapes.append(_poly(pts, RED, tape, data={"role": "alert_flash_tape"}))
        drift = 0 if still else (t * DEFAULTS["emergency"]["speed"] / 4) % 1 * 100
        for n in range(-1, 4):
            x = 65 + n * 100 + drift
            # the plates drift right and fade in and out at the edges (the canvas cannot clip them)
            fade_in = min(1.0, (x - 38) / 20, (WIDTH - 38 - x) / 20)
            if fade_in > 0:
                plate = stacked_plate_height(15, EMERGENCY_ENGLISH)
                shapes += _plate(x, top + (row - plate) / 2, flash.jp, flash.english, RED, RED_DEEP, INK, 15, fade_in,
                                 english_size=EMERGENCY_ENGLISH)
    shapes += [cv.Line(0, row, WIDTH, row, _paint(WORD, stroke=2.2)),
               cv.Line(0, row + band, WIDTH, row + band, _paint(WORD, stroke=2.2))]
    shapes += _word_track(flash, t, row, band, HEIGHT * 0.3 * 0.62, WORD, 1.0, still)
    return shapes


def _danger(flash: Flash, t: float, still: bool) -> List[cv.Shape]:
    rate = DEFAULTS["danger"]["rate"]
    on = 1.0 if still or blink_on(t, rate) else 0.06
    band = HEIGHT * 0.3
    top = (HEIGHT - band) / 2
    shapes: List[cv.Shape] = [cv.Rect(0, 0, WIDTH, HEIGHT, paint=_paint(FIELD)),
                              cv.Rect(0, top, WIDTH, band, paint=_paint(INK))]
    shapes += _plate(WIDTH / 2, top - 12 - 40, flash.jp, flash.english, INK, INK, size=24.8)
    shapes += _plate(WIDTH / 2, top + band + 12, flash.jp, flash.english, INK, INK, size=24.8)
    shapes += _word_track(flash, t, top, band, HEIGHT * 0.27 * 0.62, FIELD, on, still)
    for corner in ("tl", "br"):
        w = len(flash.tag) * 7.2 + 14
        x, y = (WIDTH * 0.03, HEIGHT * 0.04) if corner == "tl" else (WIDTH * 0.97 - w, HEIGHT * 0.96 - 20)
        shapes += [cv.Rect(x, y, w, 20, paint=_paint(INK, on, stroke=1.6)),
                   _text(x + w / 2, y + 10, flash.tag, INK, 13.6, on, ft.alignment.center,
                         data={"role": "alert_flash_tag"})]
    return shapes


def _alert(flash: Flash, t: float, still: bool) -> List[cv.Shape]:
    rate = DEFAULTS["alert"]["rate"]
    rows = [HEIGHT * f for f in (0.05, 0.19, 0.52, 0.19, 0.05)]
    tape_tops = (rows[0], rows[0] + rows[1] + rows[2])
    shapes: List[cv.Shape] = [cv.Rect(0, 0, WIDTH, HEIGHT, paint=_paint(FIELD_ALERT))]
    run = 0 if still else (t * DEFAULTS["alert"]["speed"]) % 1
    for top in tape_tops:
        tall = rows[1]
        shapes += [cv.Line(0, top, WIDTH, top, _paint(INK, stroke=1.9)),
                   cv.Line(0, top + tall, WIDTH, top + tall, _paint(INK, stroke=1.9))]
        h = tall * 0.84
        k = h / 60
        y0 = top + tall * 0.08
        arrow = [(4, 2), (24, 2), (52, 30), (24, 58), (4, 58), (32, 30)]
        half = WIDTH * 0.45
        for side in (1, -1):  # left half points right, right half points left: both run inward
            for n in range(-1, int(half / (60 * k)) + 2):
                pts = [((n + run) * 60 * k + x * k, y0 + y * k) for x, y in arrow]
                if side < 0:
                    pts = [(WIDTH - x, y) for x, y in pts]
                pts = _clip_x(pts, 0 if side > 0 else WIDTH - half, half if side > 0 else WIDTH)
                if len(pts) >= 3:
                    shapes.append(_poly(pts, INK, data={"role": "alert_flash_tape"}))
        # the diamond in the middle, with a ring of field and a ring of ink round it
        cx, cy, r = WIDTH / 2, top + tall / 2, HEIGHT * 0.09 / 2 * math.sqrt(2)
        for radius, colour in ((r + HEIGHT * 0.022 * 1.414, INK), (r + HEIGHT * 0.014 * 1.414, FIELD_ALERT), (r, INK)):
            shapes.append(_poly([(cx, cy - radius), (cx + radius, cy), (cx, cy + radius), (cx - radius, cy)], colour))
    band_top = rows[0] + rows[1] + HEIGHT * 0.03
    band = rows[2] - HEIGHT * 0.06
    word = 1.0 if still else fade(t, rate)
    shapes += _word_track(flash, t, band_top, band, HEIGHT * 0.28 * 0.62, INK, word, still)
    caution = 0.0 if still else 1 - word
    if caution > 0:
        w, h = WIDTH * 0.92, HEIGHT * 0.05
        x, y = (WIDTH - w) / 2, band_top + band / 2 - h
        shapes += [_poly([(x + w * 0.02, y), (x + w * 0.98, y), (x + w, y + h), (x, y + h)], INK, caution),
                   _text(WIDTH / 2, y + h + 5, flash.tag, INK, 9.9, caution, ft.alignment.top_center, spacing=3,
                         data={"role": "alert_flash_caution"})]
    return shapes


def build_flash(flash: Flash, now: float, *, still: bool = False, left: float = 0, top: float = 0) -> ft.Container:
    t = max(0.0, now - flash.started)
    shapes = {"emergency": _emergency, "danger": _danger, "alert": _alert}[flash.variant](flash, t, still)
    canvas = cv.Canvas(shapes=shapes, width=WIDTH, height=HEIGHT, data={"role": "alert_flash_canvas"})
    return ft.Container(canvas, width=WIDTH, height=HEIGHT, left=left, top=top,
                        clip_behavior=ft.ClipBehavior.HARD_EDGE,
                        data={"role": ROLE, "flash": flash.variant, "word": flash.word, "state": "flash"})
