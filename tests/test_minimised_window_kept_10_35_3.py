"""10.35.3: a whole-page redraw no longer brings a minimised window back (owner, 16 Dec 2026: "stop the background
jobs from bringing the minimised window back"). Setting the window mode on every redraw restored the window; a Talk
answer, a world map refresh, an online voter test or a command from the palette redraws the page in the background."""
from __future__ import annotations

import inspect
import re
from types import SimpleNamespace

import pytest

from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui


def _page(minimised: bool) -> SmokePage:
    page = SmokePage()
    page.window = SimpleNamespace(minimized=minimised, maximized=False, full_screen=False, resizable=False)
    return page


@pytest.mark.parametrize("theme", ["eva", "military", "wh40k"])
def test_a_redraw_while_minimised_leaves_the_window_alone(theme):
    page, state = _page(minimised=True), make_gui_state(theme)
    gui._render_page(page, state)
    assert page.window.minimized is True
    assert page.window.maximized is False and page.window.full_screen is False


def test_a_redraw_on_screen_still_sets_the_window_mode():
    page, state = _page(minimised=False), make_gui_state("eva")
    gui._render_page(page, state)
    assert page.window.maximized is True
    state.window_mode = "fullscreen"
    gui._render_page(page, state)
    assert page.window.full_screen is True and page.window.maximized is False


def test_after_restoring_the_next_redraw_sets_the_mode_again():
    page, state = _page(minimised=True), make_gui_state("eva")
    gui._render_page(page, state)
    page.window.minimized = False
    gui._render_page(page, state)
    assert page.window.maximized is True


def test_only_the_redraw_sets_the_window_mode():
    """Every background redraw goes through _render_page, so the one guarded call covers them all."""
    source = inspect.getsource(gui)
    calls = re.findall(r"^\s+apply_gui_window_mode\(", source, flags=re.M)
    assert len(calls) == 1
    assert "if not _window_minimised(page):\n            apply_gui_window_mode(page, state.window_mode)" in source
