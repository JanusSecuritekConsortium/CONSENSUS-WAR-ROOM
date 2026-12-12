"""10.28.1: "CONSENSUS LINK ACTIVE" and "No tribunal vote vector." are readable on Arasaka too.

Like the voter names in TRIBUNAL VECTOR (10.27.1), both were drawn in the theme's secondary colour, Arasaka's #1a1a1a
on the panel's #151515. The owner: make them readable "with the smallest colour change that follows the Arasaka
theme's own colours". They now use the same rule: Arasaka's secondary text colour, the other themes unchanged.
"""
from __future__ import annotations

from ui.components.verdict_panel import VERDICT_MIN_CONTRAST, _readable_secondary, build_verdict_panel
from ui.directorate import contrast_ratio
from ui.themes.catalog import THEMES

WORDS = ("CONSENSUS LINK ACTIVE", "No tribunal vote vector.")


def _colours(control) -> dict:
    found, stack = {}, [control]
    while stack:
        item = stack.pop()
        value = getattr(item, "value", None)
        if isinstance(value, str) and value in WORDS:
            found[value] = item.color
        content = getattr(item, "content", None)
        if content is not None:
            stack.append(content)
        stack.extend(getattr(item, "controls", None) or [])
    return found


def test_both_texts_are_readable_in_every_theme():
    for key, theme in THEMES.items():
        colours = _colours(build_verdict_panel(theme, None))
        assert set(colours) == set(WORDS), key
        for word, colour in colours.items():
            assert colour == _readable_secondary(theme), (key, word)
            assert contrast_ratio(colour, theme.surface_color) >= VERDICT_MIN_CONTRAST, (key, word)


def test_arasaka_uses_its_secondary_text_and_the_others_keep_their_colour():
    for key, theme in THEMES.items():
        expected = theme.secondary_text if key == "arasaka" else theme.secondary_color
        assert set(_colours(build_verdict_panel(theme, None)).values()) == {expected}, key
