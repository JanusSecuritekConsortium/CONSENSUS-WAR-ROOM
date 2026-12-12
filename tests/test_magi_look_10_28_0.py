"""10.28.0: the MAGI themes' fonts, glow, vignette, still grain and short tones (owner, 12 Dec 2026: "Download then
the fonts necessary and implement the possible changes ... The short tones are acceptable."). Example data only; no
window opens and no sound plays."""
from __future__ import annotations

import base64
import io
import struct
import wave
from pathlib import Path

import flet as ft
import flet.canvas as cv
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.directorate import Directorate, read_preferences, write_preferences
from tests.helpers.gui_harness import make_gui_state
from ui import flet_app as gui
from ui.components import activity_clock as ac
from ui.components import deliberation_board as db
from ui.components import magi_look, magi_tones
from ui.directorate import build_boot
from ui.themes.catalog import THEMES

ROOT = Path(__file__).resolve().parents[1]
VOTES = {AETERNUM: "APPROVE", RATIONALIS: "DENY", BELLATOR: "THINKING"}


def walk(control):
    stack = [control]
    while stack:
        item = stack.pop()
        yield item
        content = getattr(item, "content", None)
        if content is not None:
            stack.append(content)
        stack.extend(getattr(item, "controls", None) or [])


def canvas_of(board):
    inner = board.content
    return inner.controls[0] if isinstance(inner, ft.Stack) else inner.content


def texts(board, role):
    return [s for s in canvas_of(board).shapes if isinstance(s, cv.Text) and isinstance(s.data, dict)
            and s.data.get("role") == role]


def test_the_fonts_are_kept_with_their_licences_and_registered_for_the_window():
    for path in magi_look.FONTS.values():
        assert (magi_look.ASSETS_DIR / path.lstrip("/")).is_file(), path
    for name in ("ShipporiMinchoB1", "BarlowCondensed", "LeagueGothic"):
        assert "SIL OPEN FONT LICENSE" in (ROOT / "static" / "fonts" / f"OFL-{name}.txt").read_text(encoding="utf-8")
    page = type("Page", (), {"fonts": None})()
    magi_look.register_fonts(page)
    assert page.fonts == magi_look.FONTS
    # The cut-down Mincho stays small (the full font is 14 MB).
    assert (ROOT / "static" / "fonts" / "ConsensusMagiMincho.ttf").stat().st_size < 200_000


def test_the_cut_down_mincho_has_every_japanese_character_of_the_interface():
    ttlib = pytest.importorskip("fontTools.ttLib")
    from tools.build_magi_fonts import FAMILY, interface_characters
    font = ttlib.TTFont(str(ROOT / "static" / "fonts" / "ConsensusMagiMincho.ttf"))
    cmap = font.getBestCmap()
    missing = [c for c in interface_characters() if ord(c) not in cmap and not c.isspace()]
    assert missing == [], "run tools/build_magi_fonts.py again: " + "".join(missing)
    assert font["name"].getDebugName(1) == FAMILY  # renamed, as the Open Font License asks of a changed font


def test_magi_lettering_japanese_in_mincho_english_in_barlow_magi_in_league_gothic():
    assert magi_look.family_for("決議  RESOLUTION") == magi_look.MINCHO
    assert magi_look.family_for("ARBITER", bold=True) == magi_look.CONDENSED_BOLD
    eva = db.build_deliberation_board(THEMES["eva"], VOTES)
    assert texts(eva, "board_centre")[0].style.font_family == magi_look.GOTHIC
    word = [t for t in texts(eva, "board_word") if t.data.get("agent") == AETERNUM][0]
    assert word.text == "承認" and word.style.font_family == magi_look.MINCHO
    small = [t for t in texts(eva, "board_small") if t.data.get("agent") == AETERNUM][0]
    assert small.style.font_family == magi_look.CONDENSED  # the English meaning under the Japanese word stays
    clock = ac.build_activity_clock(THEMES["eva"], ac.Clock(0.0, 1500.0), "who", 10.0)
    title = [s for s in clock.content.shapes if isinstance(s.data, dict) and s.data.get("role") == "clock_title"][0]
    english = [s for s in clock.content.shapes if isinstance(s.data, dict)
               and s.data.get("role") == "clock_title_english"][0]
    assert title.style.font_family == magi_look.MINCHO and english.style.font_family == magi_look.CONDENSED_BOLD
    # Every other theme keeps its own font.
    plain = db.build_deliberation_board(THEMES["wh40k"], VOTES)
    assert {t.style.font_family for t in canvas_of(plain).shapes if isinstance(t, cv.Text)} == {
        THEMES["wh40k"].font_family}


def test_magi_board_glows_and_has_a_still_vignette_and_grain_and_other_themes_do_not():
    eva = db.build_deliberation_board(THEMES["eva"], VOTES, now=5.0, reduced_motion=True)
    roles = [getattr(c, "data", None) for c in walk(eva)]
    assert {"role": "magi_vignette"} in roles and {"role": "magi_grain"} in roles  # still: stay with reduced motion
    assert texts(eva, "board_box_title")[0].style.shadow is not None
    halos = [s for s in canvas_of(eva).shapes if isinstance(s, cv.Path) and s.paint.stroke_join == ft.StrokeJoin.ROUND]
    assert len(halos) == 4 * len(magi_look.HALO)  # three cores and ARBITER, each with its widened faint outlines
    plain = db.build_deliberation_board(THEMES["military"], VOTES)
    assert not [c for c in walk(plain) if getattr(c, "data", None) in ({"role": "magi_vignette"},
                                                                       {"role": "magi_grain"})]
    assert all(t.style.shadow is None for t in canvas_of(plain).shapes if isinstance(t, cv.Text))
    assert not [s for s in canvas_of(plain).shapes if isinstance(s, cv.Path) and s.paint.stroke_join == ft.StrokeJoin.ROUND]


def test_vignette_follows_eva_ui_steps_and_grain_is_a_fixed_256_pixel_picture():
    vignette = magi_look.vignette(760, 310)
    circle = vignette.content.controls[0]
    assert circle.gradient.stops == [0.35, 0.50, 0.65, 0.80, 0.92, 1.0]
    assert circle.gradient.colors[0] == "#000000,0.0" and circle.gradient.colors[-1] == "#000000,0.24"
    assert circle.scale.scale_x == pytest.approx(760 / 310)
    png = base64.b64decode(magi_look.grain_png())
    assert png.startswith(b"\x89PNG") and struct.unpack(">II", png[16:24]) == (256, 256)
    assert magi_look.grain_png() == magi_look.grain_png()
    assert magi_look.grain(760, 310).image.opacity == magi_look.GRAIN_OPACITY == 0.04


def test_clock_digits_glow_when_lit_and_not_while_dimmed_or_on_other_themes():
    def glows(clock):
        return [s for s in clock.content.shapes if isinstance(s.data, dict) and s.data.get("role") == "clock_glow"]
    late = ac.Clock(0.0, 100.0)
    assert len(glows(ac.build_activity_clock(THEMES["eva"], late, "x", 50.2))) == len(magi_look.HALO)  # lit half
    assert glows(ac.build_activity_clock(THEMES["eva"], late, "x", 50.7)) == []         # dim half
    assert glows(ac.build_activity_clock(THEMES["wh40k"], late, "x", 50.2)) == []
    red = glows(ac.build_activity_clock(THEMES["nerv"], late, "x", 50.2))[0]
    assert red.paint.color.endswith(f",{round(0.55 * magi_look.HALO[0][1], 3)}")   # alarm strength


def test_tones_are_short_quiet_and_valid_sound():
    for cue in magi_tones.CUES:
        assert magi_tones.duration(cue) < magi_tones.LONGEST
        assert max(abs(s) for s in magi_tones.samples(cue)) <= magi_tones.VOLUME + 1e-9
        with wave.open(io.BytesIO(magi_tones.wav_bytes(cue))) as handle:
            assert handle.getframerate() == magi_tones.RATE and handle.getnchannels() == 1
    assert magi_tones.CUES["lock"][0][0] == 1706.35  # magi's selector pitch


def test_tones_play_only_on_magi_themes_when_on_and_never_over_a_voice(monkeypatch):
    played = []
    play = lambda cue, **kw: magi_tones.play(cue, player=played.append, wait=True, **kw)  # noqa: E731
    monkeypatch.setattr(magi_tones, "_quiet_until", 0.0)
    assert play("lock", theme_key="eva", enabled=True) and len(played) == 1
    assert not play("lock", theme_key="wh40k", enabled=True)
    assert not play("lock", theme_key="nerv", enabled=False)
    assert not play("lock", theme_key="nerv", enabled=True, voice_busy=True)
    magi_tones.hold_for_voice(30)
    assert not play("confirm", theme_key="nerv", enabled=True)
    assert len(played) == 1
    # Never during the tests: without a test player nothing is sent to the sound card.
    monkeypatch.setattr(magi_tones, "_quiet_until", 0.0)
    assert not magi_tones.play("lock", theme_key="eva", enabled=True)


def test_app_checks_monolith_voices_and_keeps_the_tones_setting(monkeypatch, tmp_path):
    state = make_gui_state(theme_key="eva")
    calls = []
    monkeypatch.setattr(gui.magi_tones, "play", lambda cue, **kw: calls.append((cue, kw)) or True)
    gui._magi_tone(state, "lock")
    state.monolith_voice_status = {"x": ("playing", "")}
    gui._magi_tone(state, "lock")
    assert [kw["voice_busy"] for _, kw in calls] == [False, True] and calls[0][1]["theme_key"] == "eva"
    path = tmp_path / "prefs.json"
    write_preferences({"magi_tones": False}, path)
    assert read_preferences(path) == {"magi_tones": False}
    boot = build_boot(THEMES["eva"], Directorate(), False, tones=False)
    switch = [c for c in walk(boot) if getattr(c, "data", None) == {"role": "magi_tones_switch"}][0]
    assert switch.value is False


def test_the_app_window_reads_fonts_from_static_and_credits_name_the_fonts():
    source = (ROOT / "ui" / "flet_app.py").read_text(encoding="utf-8")
    assert "assets_dir=str(magi_look.ASSETS_DIR)" in source and "magi_look.register_fonts(page)" in source
    assert magi_look.ASSETS_DIR == ROOT / "static"
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for needed in ("Shippori Mincho", "Barlow Condensed", "League Gothic", "SIL OPEN FONT LICENSE",
                   "CONSENSUS MAGI Mincho", "1706.35 Hz", "Soham Waychal"):
        assert needed in notices


def all_paints(control):
    for item in walk(control):
        for shape in getattr(item, "shapes", None) or []:
            if getattr(shape, "paint", None) is not None:
                yield shape.paint


def test_10_28_2_no_board_or_clock_shape_is_blurred_in_any_theme():
    """A real Flet window stops drawing a canvas at its first blurred shape (Paint.blur_image): in 10.28.0 the MAGI
    board lost its cores, boxes and MAGI word, and the clock its digits. No theme may use a blurred paint there."""
    for key, theme in THEMES.items():
        name, small = db.voter_names(theme, BELLATOR)
        clock = ac.build_activity_clock(theme, ac.Clock(0.0, 100.0), f"{name} · {small}", 50.2)
        for verdict in (None, "APPROVE", "DENY", "ESCALATE"):
            board = db.build_deliberation_board(theme, VOTES, verdict=verdict, now=5.0, clock=clock,
                                                landed={RATIONALIS: 4.5})
            assert all(paint.blur_image is None for paint in all_paints(board)), key
