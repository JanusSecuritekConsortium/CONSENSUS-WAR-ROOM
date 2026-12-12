"""The MAGI themes' lettering, glow, vignette and film grain (10.28.0).

Owner, 12 Dec 2026: "Download then the fonts necessary and implement the possible changes". Only the two MAGI themes
("eva", "nerv") use any of this; every other theme looks as before.

- Lettering: Japanese words in a heavy Mincho squeezed to 76% of its width (the original screen's title lettering),
  English words in Barlow Condensed, the big MAGI word in League Gothic. All three are under the SIL Open Font
  License 1.1 (texts in THIRD_PARTY_NOTICES.md); the Mincho is cut down to the characters CONSENSUS uses by
  tools/build_magi_fonts.py.
- Glow, vignette and grain follow EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT
  License: an amber halation around lit words and edges (0 0 12px at about 42%), a red one on alarms (0 0 14px at
  about 55%), a darkening towards the board's edges and a faint grain at 4%. The grain is still and is made here; the
  colour fringe of EVA-UI is left out. None of these move, so they stay with reduced motion.
"""
from __future__ import annotations

import base64
import random
import re
import struct
import zlib
from functools import lru_cache
from typing import Dict, List, Optional

import flet as ft

from core.paths import RESOURCE_ROOT

MAGI_THEMES = frozenset({"eva", "nerv"})
ASSETS_DIR = RESOURCE_ROOT / "static"   # ft.app's assets folder: the fonts are read from static/fonts

MINCHO = "CONSENSUS MAGI Mincho"        # Japanese, already squeezed to 76% width
CONDENSED = "Barlow Condensed"          # English words (semibold)
CONDENSED_BOLD = "Barlow Condensed Bold"
GOTHIC = "League Gothic"                # the big MAGI word
FONTS: Dict[str, str] = {
    MINCHO: "/fonts/ConsensusMagiMincho.ttf",
    CONDENSED: "/fonts/BarlowCondensed-SemiBold.ttf",
    CONDENSED_BOLD: "/fonts/BarlowCondensed-Bold.ttf",
    GOTHIC: "/fonts/LeagueGothic.ttf",
}

GLOW_STRENGTH, ALERT_STRENGTH = 0.42, 0.55
AMBER_GLOW = ft.Colors.with_opacity(GLOW_STRENGTH, "#f08724")   # EVA-UI --glow: #f087246b
ALERT_GLOW = ft.Colors.with_opacity(ALERT_STRENGTH, "#e31c18")  # EVA-UI alarm glow: #e31c188c
VIGNETTE_STOPS = [(0.35, 0.0), (0.50, 0.027), (0.65, 0.09), (0.80, 0.173), (0.92, 0.224), (1.0, 0.24)]
GRAIN_SIZE = 256
GRAIN_OPACITY = 0.04

_JAPANESE = re.compile("[\u3000-\u9fff\uff00-\uffef]")


def is_magi(theme) -> bool:
    return getattr(theme, "key", "") in MAGI_THEMES


def register_fonts(page: ft.Page) -> None:
    """Make the MAGI fonts known to the window; harmless for the other themes, which never name them."""
    page.fonts = {**(getattr(page, "fonts", None) or {}), **FONTS}


def has_japanese(text: str) -> bool:
    return bool(_JAPANESE.search(str(text or "")))


def family_for(text: str, *, bold: bool = False) -> str:
    """The MAGI font for a piece of text: the squeezed Mincho as soon as it has a Japanese word (its own Latin letters
    then match), Barlow Condensed otherwise."""
    if has_japanese(text):
        return MINCHO
    return CONDENSED_BOLD if bold else CONDENSED


def glow(alarm: bool = False) -> ft.BoxShadow:
    """EVA-UI's halation as a text shadow: amber, or red on an alarm."""
    return ft.BoxShadow(blur_radius=14 if alarm else 12, color=ALERT_GLOW if alarm else AMBER_GLOW)


# The halo around an edge: (extra width, share of the glow's strength), widest and faintest first.
HALO = ((10, 0.22), (6, 0.4), (3, 0.6))


def glow_paints(color: str, stroke_width: float, *, alarm: bool = False) -> List[ft.Paint]:
    """Wider, fainter copies of an edge in its own colour, drawn under it, so it glows (10.28.2).

    10.28.0 drew one blurred copy (Paint.blur_image), but a real Flet window stops drawing a canvas at its first
    blurred shape, so most of the board and the clock's digits were missing (found by the screenshots session's
    real-window check, 12 Dec 2026). Plain strokes draw everywhere."""
    strength = ALERT_STRENGTH if alarm else GLOW_STRENGTH
    return [ft.Paint(color=ft.Colors.with_opacity(round(strength * share, 3), color), stroke_width=stroke_width + extra,
                     style=ft.PaintingStyle.STROKE, stroke_join=ft.StrokeJoin.ROUND)
            for extra, share in HALO]


def vignette(width: float, height: float) -> ft.Container:
    """EVA-UI's vignette, an ellipse that darkens towards the edges, drawn as a circle and stretched to the board."""
    side = min(width, height)
    stretch = ft.Scale(scale_x=width / side if width >= height else 1, scale_y=height / side if height > width else 1)
    circle = ft.Container(
        width=side, height=side, left=(width - side) / 2, top=(height - side) / 2, scale=stretch,
        gradient=ft.RadialGradient(colors=[ft.Colors.with_opacity(alpha, "#000000") for _, alpha in VIGNETTE_STOPS],
                                   stops=[stop for stop, _ in VIGNETTE_STOPS], radius=0.7071),
    )
    return ft.Container(ft.Stack([circle], width=width, height=height), left=0, top=0, width=width, height=height,
                        data={"role": "magi_vignette"})


@lru_cache(maxsize=1)
def grain_png() -> str:
    """A 256 px tileable grey noise picture as base64 PNG, the same every time (made here, nothing downloaded)."""
    rng = random.Random("magi-grain")
    rows = b"".join(b"\x00" + bytes(rng.randrange(256) for _ in range(GRAIN_SIZE)) for _ in range(GRAIN_SIZE))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", GRAIN_SIZE, GRAIN_SIZE, 8, 0, 0, 0, 0)  # 8-bit greyscale
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    return base64.b64encode(png).decode("ascii")


def grain(width: float, height: float) -> ft.Container:
    """The still film grain over the board, at 4%."""
    return ft.Container(left=0, top=0, width=width, height=height, data={"role": "magi_grain"},
                        image=ft.DecorationImage(src_base64=grain_png(), repeat=ft.ImageRepeat.REPEAT,
                                                 alignment=ft.alignment.top_left, opacity=GRAIN_OPACITY))


def screen_layers(theme, width: float, height: float) -> List[ft.Control]:
    """The vignette and grain to lay over a MAGI board; nothing for other themes."""
    return [vignette(width, height), grain(width, height)] if is_magi(theme) else []


def magi_family(theme, text: str, fallback: Optional[str], *, bold: bool = False) -> Optional[str]:
    """The font family for text on a board: the MAGI fonts on the MAGI themes, the theme's own otherwise."""
    return family_for(text, bold=bold) if is_magi(theme) else fallback
