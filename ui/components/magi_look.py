"""The MAGI themes' lettering and glow (10.28.0; the vignette was taken out in 10.28.4, the grain in 10.28.6).

Owner, 12 Dec 2026: "Download then the fonts necessary and implement the possible changes". Only the two MAGI themes
("eva", "nerv") use any of this; every other theme looks as before.

- Lettering: Japanese words in a heavy Mincho squeezed to 76% of its width (the original screen's title lettering),
  English words in Barlow Condensed, the big MAGI word in League Gothic. All three are under the SIL Open Font
  License 1.1 (texts in THIRD_PARTY_NOTICES.md); the Mincho is cut down to the characters CONSENSUS uses by
  tools/build_magi_fonts.py.
- The glow follows EVA-UI (Evangelion UI) by Soham Waychal, https://www.ff.bio/ui/evangelion, MIT License: an amber
  halation around lit words and edges (0 0 12px at about 42%) and a red one on alarms (0 0 14px at about 55%). It does
  not move, so it stays with reduced motion. EVA-UI's colour fringe is left out.
- Nothing is laid over the board, so it keeps the window's own colour right to its edges. 10.28.0 laid EVA-UI's
  vignette and a 4% film grain over the board's rectangle only: the vignette made the board a darker box (owner, 12 Dec
  2026: "why the color is different between magi and the background?" ... "Remove the darkening", gone in 10.28.4),
  and the grain, a mid-grey noise, still left it 4 to 5 points lighter than the window (found when the pictures were
  retaken on 13 Dec; owner: "Remove the grain", gone in 10.28.6).
"""
from __future__ import annotations

import re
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


def magi_family(theme, text: str, fallback: Optional[str], *, bold: bool = False) -> Optional[str]:
    """The font family for text on a board: the MAGI fonts on the MAGI themes, the theme's own otherwise."""
    return family_for(text, bold=bold) if is_magi(theme) else fallback
