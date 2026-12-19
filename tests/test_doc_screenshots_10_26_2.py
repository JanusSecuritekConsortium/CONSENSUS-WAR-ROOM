"""10.26.2: the War Room pictures in docs/screenshots and the tool that takes them (no window opens here)."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from tools import capture_doc_screenshots as shots

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "screenshots" / "README.md"


def test_every_scene_has_a_picture_and_a_place_on_the_page():
    linked = re.findall(r"\]\(([\w.-]+\.png)\)", PAGE.read_text(encoding="utf-8"))
    names = [scene.name for scene in shots.SCENES]
    assert [Path(link).stem for link in linked] == names  # the page shows them in the tool's order
    for name in names:
        assert (PAGE.parent / f"{name}.png").is_file(), name


def test_the_readme_links_the_page():
    assert "](docs/screenshots/README.md)" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_guard_finds_private_words_and_emails():
    word = shots.private_words()[0]
    assert shots.find_private_text([f"saved under {word} today"])
    assert shots.find_private_text(["write to someone@example.org"])
    assert not shots.find_private_text(["Run a 90-day pilot", "example-0003 APPROVE"])


def test_overlay_screens_are_cut_out_on_their_own():
    overlays = {"vote-2-deliberating", "vote-3-deliberating-magi", "vote-4-board-verdict", "screen-decision-explorer", "screen-decision-rule-flow", "screen-directorate",
                "screen-system-checks", "screen-world-map", "screen-talk", "screen-online-voters",
                "screen-diagnostics", "screen-command-palette"}
    for scene in shots.SCENES:
        assert (scene.crop is not None) == (scene.name in overlays), scene.name
        if scene.crop is not None:
            left, top, right, bottom = scene.crop(1884, 991)
            assert 0 <= left < right <= 1884 and 0 <= top < bottom <= 991, scene.name


def test_scenes_draw_from_example_data_without_a_window():
    # In a separate process: the tool swaps in example online-voter settings, which must not leak into other tests.
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "capture_doc_screenshots.py"), "--check",
         "theme-military", "vote-2-deliberating", "screen-online-voters", "screen-talk"],
        cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.count("OK ") == 4, result.stdout


def test_the_magi_board_is_taken_while_its_core_is_lit():
    # 10.27.2: the picture window has no fast tick, so the tool sets the moving parts as they are at a lit moment.
    from ui.components.deliberation_board import flicker_lit
    scene = shots.SCENE_BY_NAME["vote-3-deliberating-magi"]
    assert scene.moment is not None
    for start in (0.0, 1234.5, 98765.4):
        t = shots.next_moment(scene.moment, start, within=10.0)
        assert t is not None and t - start < 10.0
        assert all(flicker_lit("AETERNUM", t + step / 100) for step in range(21))
    script = (
        "import sys; sys.path.insert(0, '.')\n"
        "from tools import capture_doc_screenshots as s\n"
        "from ui.flet_app import _render_page\n"
        "from ui.components.deliberation_board import motion_parts\n"
        "s.use_example_settings(); scene = s.SCENE_BY_NAME['vote-3-deliberating-magi']\n"
        "state = scene.build(); s.start_clocks(state); _render_page(s.CheckPage(*s.WINDOW_SIZE), state)\n"
        "assert s.show_moment(state, scene.moment)\n"
        "parts = motion_parts(state.live_panels['deliberation_board'][0])\n"
        "print(sorted((p.data['kind'], bool(p.visible)) for p in parts))\n")
    result = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "('flicker', True)" in result.stdout and "('flicker', False)" not in result.stdout, result.stdout


def test_the_readme_shows_every_picture():
    # 10.27.3, the owner: "post them to the readme". Every scene's picture, each once (laid out in pairs).
    shown = re.findall(r"docs/screenshots/([\w-]+)\.png", (ROOT / "README.md").read_text(encoding="utf-8"))
    assert sorted(shown) == sorted(scene.name for scene in shots.SCENES)
