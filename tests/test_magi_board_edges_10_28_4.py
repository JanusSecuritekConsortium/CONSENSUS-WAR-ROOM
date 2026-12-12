"""10.28.4: the MAGI board keeps the window's own colour right to its edges (owner, 12 Dec 2026: "why the color is
different between magi and the background?" ... "Remove the darkening"). 10.28.0 laid a darkening gradient over the
board's rectangle only, so the board showed as a darker box. Example data only; no window opens."""
from __future__ import annotations

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from ui.components import deliberation_board as db
from ui.components import magi_look
from ui.themes.catalog import THEMES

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


@pytest.mark.parametrize("key", sorted(magi_look.MAGI_THEMES))
def test_magi_board_has_no_darkening_layer(key):
    board = db.build_deliberation_board(THEMES[key], VOTES, now=5.0)
    controls = list(walk(board))
    assert not [c for c in controls if getattr(c, "gradient", None) is not None]
    assert {"role": "magi_vignette"} not in [getattr(c, "data", None) for c in controls]
    assert not [c for c in controls if getattr(c, "bgcolor", None)]  # nothing paints a backdrop over the window
    assert not hasattr(magi_look, "vignette")


def test_only_the_grain_lies_over_a_magi_board():
    layers = magi_look.screen_layers(THEMES["eva"], 760, 310)
    assert [layer.data for layer in layers] == [{"role": "magi_grain"}]
    assert magi_look.screen_layers(THEMES["wh40k"], 760, 310) == []
