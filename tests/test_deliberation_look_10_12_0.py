"""10.12.0, owner (3 Dec 2026): LIVE DELIBERATION made visually distinctive, "also thematically", as in the approved
mock-up: voter colours on the board and the answers, vote badges, labelled parts, round dividers, changed votes,
a verdict banner, the theme's own words and card marks, and a hazard-stripe frame in every theme.
Example data only; no window opens."""
from __future__ import annotations

from types import SimpleNamespace

import flet as ft
import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS, TRIBUNAL_AGENT_IDS
from core.models import FinalVerdict, Vote, VoteValue
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components.deliberation_board import build_deliberation_board, fill_color, outline
from ui.components.deliberation_style import (STYLES, clock_text, round_label, stripe_gradient, style_for,
                                              vote_word, voter_color)
from ui.deliberation import (assessment_record, build_assessments, build_deliberation_header, build_speaking_line,
                             verdict_banner)
from ui.directorate import contrast_ratio
from ui.themes.catalog import GUI_THEME_KEYS, THEMES

assert set(GUI_THEME_KEYS) <= set(STYLES)  # every theme in the menu has its own style

SPLIT = {AETERNUM: "APPROVE", RATIONALIS: "ESCALATE", BELLATOR: "DENY", ARBITER: "ONLINE"}


def walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        yield from walk(content)
    for child in getattr(control, "controls", None) or []:
        yield from walk(child)


def texts(control):
    return [c.value for c in walk(control) if isinstance(getattr(c, "value", None), str)]


def roles(control, role):
    return [c for c in walk(control) if isinstance(getattr(c, "data", None), dict) and c.data.get("role") == role]


def canvas_shapes(board, role, **match):
    inner = board.content  # since 10.28.0 a MAGI board is a stack: canvas first
    canvas = inner.controls[0] if hasattr(inner, "controls") else inner.content
    return [s for s in canvas.shapes if isinstance(s.data, dict) and s.data.get("role") == role
            and all(s.data.get(k) == v for k, v in match.items())]


def distance(a: str, b: str) -> float:
    return sum((int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) ** 2 for i in (1, 3, 5)) ** 0.5


@pytest.mark.parametrize("key", sorted(STYLES))
def test_every_theme_has_readable_voter_colours_unlike_the_vote_colours(key):
    theme = THEMES[key]
    style = STYLES[key]
    colours = [style.voter_colors[agent] for agent in TRIBUNAL_AGENT_IDS]
    votes = [fill_color(theme, kind) for kind in ("approve", "deny", "hold")]
    for colour in colours:
        assert contrast_ratio(colour, theme.background_color) >= 4.5   # the voter's name on its card
        assert min(distance(colour, vote) for vote in votes) >= 60      # a voter never looks like a vote
    assert min(distance(a, b) for i, a in enumerate(colours) for b in colours[i + 1:]) >= 60
    assert style.stripe.startswith("#") and style.tag


def test_a_theme_without_a_style_gets_plain_english():
    plain = SimpleNamespace(key="unknown", primary_color="#00ff00", accent_color="#ffffff", text_color="#eeeeee",
                            warning_color="#ffaa00")
    style = style_for(plain)
    assert vote_word(style, "approve", "APPROVE") == "APPROVE"
    assert round_label(style, 2, "critique") == "ROUND 2 · CRITIQUE"
    assert voter_color(plain, BELLATOR) == "#eeeeee"


def test_round_labels_follow_the_theme():
    assert round_label(STYLES["military"], 2, "critique") == "PHASE 2 · CROSS-EXAMINATION"
    assert round_label(STYLES["eva"], 2, "critique") == "第二審 · CRITIQUE"
    assert round_label(STYLES["nerv"], 3, "revision") == "SEQUENCE 03 · REVISION"
    assert round_label(STYLES["wh40k"], 4, "revision") == "FOURTH LITANY · REVISION"
    assert round_label(STYLES["helldivers"], 4, "revision") == "REVISED ORDERS · ROUND 4"
    assert round_label(STYLES["arasaka"], 1, "assessment") == "AGENDA ITEM 1 · POSITION PAPERS"
    assert round_label(STYLES["wh40k"], 12, "something new") == "#12 LITANY · SOMETHING NEW"


def test_clocks_follow_the_theme():
    moment = "2026-12-03T14:02:11"
    assert clock_text(STYLES["military"], moment) == "DTG 031402J DEC 26"
    assert clock_text(STYLES["wh40k"], moment).endswith(" 026.M3")
    assert clock_text(STYLES["helldivers"], moment) == "14:02 SET"
    assert clock_text(STYLES["arasaka"], moment) == "MEMO 261203-1402"
    assert clock_text(STYLES["eva"], moment) == "14:02:11"
    assert clock_text(STYLES["military"], "t1") == "t1"  # a time that cannot be read is shown as it is


def test_the_board_outlines_each_voter_in_its_colour_and_pulses_while_it_answers():
    theme = THEMES["helldivers"]
    board = build_deliberation_board(theme, SPLIT)
    for agent in TRIBUNAL_AGENT_IDS:
        assert canvas_shapes(board, "board_outline", agent=agent)[0].paint.color == voter_color(theme, agent)
    working = {AETERNUM: "THINKING"}
    dim = canvas_shapes(build_deliberation_board(theme, working, now=0.1), "board_outline", agent=AETERNUM)[0]
    bright = canvas_shapes(build_deliberation_board(theme, working, now=1.3), "board_outline", agent=AETERNUM)[0]
    assert dim.paint.color != bright.paint.color and bright.paint.color == voter_color(theme, AETERNUM)
    calm = [canvas_shapes(build_deliberation_board(theme, working, now=t, reduced_motion=True), "board_outline",
                          agent=AETERNUM)[0].paint.color for t in (0.1, 1.3)]
    assert calm[0] == calm[1]
    assert outline(theme, BELLATOR, "error") == (theme.error_color, 2)


def test_the_board_uses_the_themes_words_with_the_english_meaning():
    board = build_deliberation_board(THEMES["wh40k"], SPLIT, verdict="APPROVE")
    words = {s.data["agent"]: s.text for s in canvas_shapes(board, "board_word")}
    assert words == {AETERNUM: "SANCTIONED", RATIONALIS: "DEFERRED", BELLATOR: "CONDEMNED"}
    assert canvas_shapes(board, "board_small", agent=RATIONALIS)[0].text == "RATIONALIS · ESCALATE"
    assert [s.text for s in canvas_shapes(board, "board_box_title")] == ["PETITION", "JUDGEMENT"]
    assert canvas_shapes(board, "board_verdict")[0].text == "SANCTIONED"
    assert canvas_shapes(board, "board_arbiter_title")[0].text == "ARBITER · APPROVE"
    hold = build_deliberation_board(THEMES["wh40k"], SPLIT, verdict="NO_CONSENSUS")
    assert canvas_shapes(hold, "board_verdict")[0].text == "NO CONSENSUS"  # which kind of hold stays in English
    busy = build_deliberation_board(THEMES["helldivers"], {AETERNUM: "THINKING"})
    assert "IN SESSION" in [s.text for s in canvas_shapes(busy, "board_line", box="resolution")]
    military = build_deliberation_board(THEMES["military"], SPLIT)
    assert canvas_shapes(military, "board_word", agent=RATIONALIS)[0].text == "ESCALATE"  # English theme: unchanged


def vote(agent, value, reasoning="Reasoning.", **extra):
    return Vote(agent, "security", value, .8, reasoning, model="fixture-model", timestamp="2026-12-03T14:02:11",
                **extra)


def test_cards_have_dividers_badges_labelled_parts_and_changed_votes():
    state = make_gui_state("wh40k")
    first = vote(RATIONALIS, VoteValue.CAUTION, "The night gap is open.",
                 argument={"claim": "Helps, but not at night.",
                           "evidence": [{"source": "Archive note", "detail": "Second signature rule",
                                         "quote": "every release needs a second signature"}],
                           "strongest_objection": "Slower urgent releases."},
                 risks=["Nobody signs at night."], conditions=["A stand-in reviewer."])
    second = vote(RATIONALIS, VoteValue.APPROVE, "Closed.", vote_change_reason="The stand-in closes the gap.",
                  peer_responses=[{"stance": "challenge", "peer": "BELLATOR", "reason": "Speed is not the issue."}])
    same = vote(AETERNUM, VoteValue.APPROVE)
    state.deliberation_records = [assessment_record(first, 1, "assessment"), assessment_record(same, 1, "assessment"),
                                  assessment_record(second, 2, "critique")]
    panel = build_assessments(state)
    assert [d.data["round"] for d in roles(panel, "round_divider")] == [1, 2]
    lines = texts(panel)
    assert "— FIRST LITANY · ASSESSMENT —" in lines and "— SECOND LITANY · DISPUTATION —" in lines
    for label in ("THESIS", "COUNTER-DOCTRINE", "PERIL", "STRICTURE", "DATA-RELIC · Archive note"):
        assert label in lines
    assert "“every release needs a second signature”" in lines
    cards = roles(panel, "public_assessment")
    assert cards[0].border.left.color == voter_color(state.theme, RATIONALIS) and cards[0].border.left.width == 6
    assert [c.content.value for c in roles(cards[0], "vote_badge")] == ["DEFERRED"]
    assert "CAUTION" in texts(cards[0])  # the English vote beside the theme's word
    change = roles(panel, "vote_change")
    assert len(change) == 1 and texts(change[0])[0] == "POSITION RECANTED"
    assert [c.content.value for c in roles(change[0], "vote_badge")] == ["DEFERRED", "SANCTIONED"]
    assert "The stand-in closes the gap." in texts(change[0])
    assert "DECISION REVISION" not in lines  # the reason is shown in the change line, not twice
    chip = roles(panel, "peer_chip")[0]
    assert chip.content.value == "CHALLENGES BELLATOR" and chip.border.top.color == voter_color(state.theme, BELLATOR)
    assert "Speed is not the issue." in lines


def test_a_failed_answer_and_an_old_record_still_show():
    state = make_gui_state("military")
    broken = vote(BELLATOR, VoteValue.DENY, "PRIVATE")
    broken.validation_errors = ["bad"]
    old = assessment_record(vote(AETERNUM, VoteValue.APPROVE, "Old body"), 1, "assessment")
    del old["parts"]  # a record made before 10.12.0
    state.deliberation_records = [old, assessment_record(broken, 1, "assessment")]
    lines = texts(build_assessments(state))
    assert "Old body" in lines and "PRIVATE" not in lines
    assert any(line.startswith("Assessment unavailable") for line in lines)


@pytest.mark.parametrize("key,mark", [("helldivers", "card_stripe"), ("wh40k", "card_seal"), ("wh40k", "card_rule"),
                                      ("military", "card_corner"), ("eva", "card_corner")])
def test_each_theme_marks_its_cards(key, mark):
    state = make_gui_state(key)
    state.deliberation_records = [assessment_record(vote(AETERNUM, VoteValue.APPROVE), 1, "assessment")]
    assert roles(build_assessments(state), mark)
    if key == "eva":
        assert len(roles(build_assessments(state), "card_corner")) == 2


def test_arasaka_and_janus_cards():
    for key in ("arasaka", "janus"):
        state = make_gui_state(key)
        state.deliberation_records = [assessment_record(vote(AETERNUM, VoteValue.APPROVE), 1, "assessment")]
        card = roles(build_assessments(state), "public_assessment")[0]
        if key == "arasaka":
            assert "CONFIDENTIAL · INTERNAL USE ONLY" in texts(card)
        else:
            assert card.border.right is not None and card.border.right.width == 2


def test_the_verdict_banner():
    theme = THEMES["arasaka"]
    result = SimpleNamespace(verdict=FinalVerdict.APPROVE, confidence=0.923, reason="All three accept.")
    banner = verdict_banner(theme, STYLES["arasaka"], result)
    lines = texts(banner)
    assert lines[:3] == ["ARBITER · BOARD RESOLUTION", "RATIFIED", "APPROVE"]
    assert "CONFIDENCE 92%" in lines and "All three accept." in lines
    assert banner.bgcolor == fill_color(theme, "approve")
    assert next(c for c in walk(banner) if isinstance(c, ft.ProgressBar)).value == pytest.approx(0.923)
    hold = verdict_banner(theme, STYLES["arasaka"], SimpleNamespace(verdict=FinalVerdict.ESCALATE, reason=""))
    assert texts(hold)[1] == "ESCALATE"


def test_the_speaking_line_names_the_voter_in_its_colour_and_pulses():
    theme = THEMES["janus"]
    line = build_speaking_line(theme, {BELLATOR: "round 2 / critique | Receiving model response"}, now=0.1)
    assert texts(line) == ["SIGNAL FROM JANUS VANGUARD (BELLATOR) · round 2 / critique · Receiving model response…"]
    assert roles(line, "speaking_pulse")[0].opacity == 0.45
    assert roles(build_speaking_line(theme, {BELLATOR: "x"}, now=1.3), "speaking_pulse")[0].opacity == 1.0
    assert roles(build_speaking_line(theme, {BELLATOR: "x"}, now=0.1, reduced_motion=True),
                 "speaking_pulse")[0].opacity == 1.0
    assert build_speaking_line(theme, {}).content is None


def test_the_header_follows_the_theme():
    header = build_deliberation_header(THEMES["nerv"], lambda _=None: None, lambda _=None: None)
    lines = texts(header)
    assert lines[:3] == ["LIVE DELIBERATION", "NERV Tribunal Interlock", "INTERLOCK ENGAGED"]
    assert header.bgcolor == "#b11226"
    assert [c.text for c in walk(header) if isinstance(c, ft.TextButton)] == ["LATEST", "CLOSE"]
    bar = build_deliberation_header(THEMES["arasaka"], lambda _=None: None)
    assert bar.border.left.width == 6 and [c.text for c in walk(bar) if isinstance(c, ft.TextButton)] == ["CLOSE"]


def test_the_window_has_a_striped_frame_and_the_pulse_redraws_only_while_someone_answers():
    updated = []

    class Page(SmokePage):
        def update(self, *controls):
            updated.extend(controls)

    state = make_gui_state("military")
    state.deliberation_viewer_open = True
    page = Page()
    gui._render_page(page, state)
    frame = next(c for c in page.overlay if getattr(c, "data", None) == "live_deliberation")
    assert frame.gradient.tile_mode == ft.GradientTileMode.REPEATED
    assert frame.gradient.colors == [STYLES["military"].stripe] * 2 + [state.theme.background_color] * 2
    assert frame.content.bgcolor == state.theme.surface_color and frame.padding == 9
    gui._pulse_deliberation(page, state)
    assert not updated  # nobody answering: nothing redrawn
    state.deliberation_pending = {AETERNUM: "round 1 / assessment"}
    state.monolith_statuses = {**state.monolith_statuses, AETERNUM: "THINKING"}
    gui._pulse_deliberation(page, state)
    assert {c for c in updated} == {state.live_panels["deliberation_board"][0],
                                    state.live_panels["deliberation_speaking"][0]}
    assert "TRANSMITTING:" in texts(state.live_panels["deliberation_speaking"][0])[0]
    updated.clear()
    state.deliberation_viewer_open = False
    gui._pulse_deliberation(page, state)
    assert not updated


def test_stripes_keep_a_steady_angle_for_any_window_size():
    theme = THEMES["helldivers"]
    small, large = stripe_gradient(theme, 800, 400), stripe_gradient(theme, 2000, 1000)
    for gradient, (width, height) in ((small, (800, 400)), (large, (2000, 1000))):
        dx = (gradient.end.x - gradient.begin.x) * width / 2
        dy = (gradient.end.y - gradient.begin.y) * height / 2
        assert dx == pytest.approx(dy) and dx == pytest.approx(24 / 2 ** 0.5)
    assert stripe_gradient(theme, None, None).end.x > -1
