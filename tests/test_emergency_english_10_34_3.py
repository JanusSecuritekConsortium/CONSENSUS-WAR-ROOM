"""10.34.3: the English word under 非常事態 on the EMERGENCY card is readable (owner, 16 Dec 2026: "make the
EMERGENCY English word readable"). Before, it was 7.5 px and ran into the bottom of the kanji."""
from pathlib import Path

import flet.canvas as cv
import pytest

from ui.components import magi_alert_flash as af

FONTS = Path(__file__).resolve().parents[1] / "static" / "fonts"


def _shapes(flash, still=True):
    card = af.build_flash(flash, flash.started + 0.3, still=still)
    return card.content.shapes


def _role(shapes, role):
    return [s for s in shapes if isinstance(getattr(s, "data", None), dict) and s.data.get("role") == role]


def _emergency():
    return af.flash_for("", False, True, 0.0)


def test_the_emergency_english_is_larger_and_spaced():
    english = _role(_shapes(_emergency()), "alert_flash_plate_english")
    assert english
    for text in english:
        assert text.text == "EMERGENCY"
        assert text.style.size >= 10
        assert text.style.letter_spacing


@pytest.mark.parametrize("still", [True, False])
def test_the_emergency_english_sits_under_the_kanji_and_inside_its_plate(still):
    shapes = _shapes(_emergency(), still)
    kanji = _role(shapes, "alert_flash_plate")
    english = _role(shapes, "alert_flash_plate_english")
    assert kanji and len(kanji) == len(english)
    frames = [s for s in shapes if isinstance(s, cv.Rect) and s.paint.style is not None
              and str(s.paint.style).endswith("STROKE")]
    for jp, en in zip(kanji, english):
        kanji_ink_bottom = jp.y + af.MINCHO_INK[1] * jp.style.size
        caps_top = en.y + af.CAPS_INK[0] * en.style.size
        caps_bottom = en.y + af.CAPS_INK[1] * en.style.size
        assert caps_top >= kanji_ink_bottom + 2, "the English must not touch the kanji"
        # the top and bottom rows have plates in the same columns: take the frame nearest this kanji
        frame = min((f for f in frames if abs(f.x + f.width / 2 - jp.x) < 0.01), key=lambda f: abs(f.y - jp.y))
        assert frame.y <= jp.y + af.MINCHO_INK[0] * jp.style.size
        assert caps_bottom <= frame.y + frame.height - 2
        assert frame.width >= len(en.text) * en.style.size * 0.62


def test_the_plates_stay_inside_the_chevron_tape_row():
    row = af.HEIGHT / 3.1
    height = af.stacked_plate_height(15, af.EMERGENCY_ENGLISH)
    assert height < row * 0.62, "the plate stays within the tape's height"


def test_the_ink_shares_match_the_fonts():
    PIL = pytest.importorskip("PIL.ImageFont")
    for name, text, (top, bottom) in (("ConsensusMagiMincho.ttf", "非常事態", af.MINCHO_INK),
                                      ("BarlowCondensed-Bold.ttf", "EMERGENCY", af.CAPS_INK)):
        font = PIL.truetype(str(FONTS / name), size=400)
        _, ink_top, _, ink_bottom = font.getbbox(text, anchor="la")
        assert ink_top / 400 == pytest.approx(top, abs=0.01)
        assert ink_bottom / 400 == pytest.approx(bottom, abs=0.01)


def test_the_danger_plates_are_unchanged():
    english = _role(_shapes(af.flash_for("APPROVE", True, False, 0.0)), "alert_flash_plate_english")
    assert english and all(text.style.size == 7.5 and text.style.letter_spacing is None for text in english)
