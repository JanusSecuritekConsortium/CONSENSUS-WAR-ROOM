"""10.10.3, owner (3 Dec 2026): the voters' names in LIVE DELIBERATION follow the theme, as on the main screen.
Example data only; no window opens."""
from __future__ import annotations

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS, TRIBUNAL_AGENT_IDS
from core.models import Vote, VoteValue
from tests.helpers.gui_harness import make_gui_state
from tests.test_deliberation_board_10_10_0 import SPLIT, find, text
from ui.components.deliberation_board import SHORT_NAME, build_deliberation_board, name_layout, voter_names
from ui.deliberation import assessment_record, build_assessments, build_speaking_line, node_title
from ui.themes.catalog import THEMES


def flatten(control):
    found = [control.value] if isinstance(getattr(control, "value", None), str) else []
    for child in getattr(control, "controls", None) or []:
        found += flatten(child)
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        found += flatten(content)
    return found


@pytest.mark.parametrize("key", sorted(THEMES))
def test_every_theme_names_its_voters_on_the_board(key):
    theme = THEMES[key]
    board = build_deliberation_board(theme, SPLIT)
    for agent in TRIBUNAL_AGENT_IDS:
        node = theme.monolith_labels[agent]["node"]
        expected = node[5:] if node.startswith("MAGI ") else node
        assert text(board, "board_name", agent=agent) == [expected]
        small = text(board, "board_small", agent=agent)[0]
        assert small.startswith(agent)  # the voter's own name stays below (MAGI adds the meaning of the word)


def test_a_long_theme_name_is_drawn_smaller_on_two_lines_inside_its_panel():
    board = build_deliberation_board(THEMES["military"], SPLIT)
    name = find(board, "board_name", agent=AETERNUM)[0]
    assert name.text == "ECONOMIC INTELLIGENCE DIVISION"
    assert name.style.size == 11 and name.max_lines == 2 and name.max_width == 170
    side = find(board, "board_name", agent=BELLATOR)[0]
    assert side.max_width == 116 and side.rotate
    assert name_layout(RATIONALIS, "x" * (SHORT_NAME + 1))[0] != name_layout(RATIONALIS, "x")[0]


def test_a_short_name_keeps_the_original_look():
    board = build_deliberation_board(THEMES["nerv"], SPLIT)
    name = find(board, "board_name", agent=BELLATOR)[0]
    assert name.text == "MELCHIOR-1" and name.style.size == 15 and name.max_lines is None


def test_a_voter_without_a_theme_name_keeps_its_own():
    class Plain:
        monolith_labels = {}
    assert voter_names(Plain, BELLATOR) == (BELLATOR, "")
    assert node_title(Plain, BELLATOR) == BELLATOR


def test_the_assessments_use_the_theme_names():
    state = make_gui_state("military")
    state.deliberation_pending = {AETERNUM: 2}
    state.deliberation_records = [assessment_record(Vote(BELLATOR, "security", VoteValue.APPROVE, .9, "Fine."), 1, "assessment")]
    lines = flatten(build_assessments(state))
    # 10.12.0: the card shows the theme's name in the voter's colour, its own name and a vote badge.
    assert lines[lines.index("TACTICAL OPERATIONS CENTER"):][:3] == ["TACTICAL OPERATIONS CENTER", "(BELLATOR)", "APPROVE"]
    # The voter writing now is named under the board since 10.12.0.
    assert flatten(build_speaking_line(state.theme, state.deliberation_pending)) == [
        "TRANSMITTING: ECONOMIC INTELLIGENCE DIVISION (AETERNUM) · 2…"]


def test_the_magi_themes_keep_the_magi_prefix_in_the_assessments():
    assert node_title(THEMES["eva"], RATIONALIS) == "MAGI CASPER-3 (RATIONALIS)"
