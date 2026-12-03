"""10.12.2, from the on-screen check of 3 Dec 2026: in the WH40K theme every answer card in LIVE DELIBERATION was a
grey box (a stretching spacer inside a row that wraps, which the window cannot draw), and the Helldivers card's
hazard band had no width, so its stripes never showed. Example data only; no window opens."""
from __future__ import annotations

import flet as ft
import flet.canvas as cv
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.components.deliberation_style import STYLES, stripe_strip
from ui.deliberation import assessment_record, build_assessments
from ui.themes.catalog import THEMES


def walk(control, parent=None):
    yield control, parent
    content = getattr(control, "content", None)
    if content is not None and not isinstance(content, str):
        yield from walk(content, control)
    for child in getattr(control, "controls", None) or []:
        yield from walk(child, control)


def roles(control, role):
    return [c for c, _ in walk(control) if isinstance(getattr(c, "data", None), dict) and c.data.get("role") == role]


def vote(agent, value, reasoning="Reasoning.", **extra):
    return Vote(agent, "security", value, .8, reasoning, model="fixture-model", timestamp="2026-12-03T14:02:11",
                **extra)


def full_deliberation(key):
    """A deliberation with every kind of part: changed votes, peers, evidence, a verdict and a voter still writing."""
    state = make_gui_state(key)
    first = vote(RATIONALIS, VoteValue.CAUTION, "The gap is open.",
                 argument={"claim": "Helps, but not at night.",
                           "evidence": [{"source": "Example note", "detail": "Rule", "quote": "a second signature"}],
                           "strongest_objection": "Slower releases."},
                 risks=["Nobody signs at night."], conditions=["A stand-in reviewer."])
    second = vote(RATIONALIS, VoteValue.APPROVE, "Closed.", vote_change_reason="The stand-in closes the gap.",
                  peer_responses=[{"stance": "challenge", "peer": "BELLATOR", "reason": "Speed is not the issue."}])
    state.deliberation_records = [assessment_record(first, 1, "assessment"),
                                  assessment_record(vote(AETERNUM, VoteValue.APPROVE), 1, "assessment"),
                                  assessment_record(second, 2, "critique")]
    state.deliberation_pending = {BELLATOR: "round 2 / critique"}
    state.current_result = TribunalResult("Example proposal", FinalVerdict.CONDITIONAL_APPROVAL, .7, "Example reason.",
                                          {RATIONALIS: second}, {"APPROVE": 1}, True, [], "example", key)
    return state


@pytest.mark.parametrize("key", sorted(STYLES))
def test_no_wrapping_row_in_live_deliberation_holds_a_stretching_child(key):
    state = full_deliberation(key)
    state.deliberation_viewer_open = True
    page = SmokePage()
    gui._render_page(page, state)
    overlay = [c for root in page.controls + page.overlay for c, _ in walk(root)
               if isinstance(getattr(c, "data", None), str) and c.data == "live_deliberation"]
    assert overlay, "LIVE DELIBERATION did not open"
    wrong = [type(child).__name__ for row, _ in walk(overlay[0]) if isinstance(row, ft.Row) and row.wrap
             for child in row.controls if getattr(child, "expand", None)]
    assert not wrong


def test_the_purity_seal_still_shows_beside_the_title():
    card = roles(build_assessments(full_deliberation("wh40k")), "public_assessment")[0]
    seal = roles(card, "card_seal")
    assert len(seal) == 1 and seal[0].content.value == "+ PURITY SEAL +"
    holder = next(parent for control, parent in walk(card) if control is seal[0])
    assert isinstance(holder, ft.Row) and not holder.wrap
    assert holder.controls[0].expand and holder.controls[0].content.wrap  # the title still wraps on a narrow window


@pytest.mark.parametrize("key", sorted(STYLES))
def test_every_drawing_in_the_cards_has_a_size(key):
    panel = build_assessments(full_deliberation(key))
    for control, parent in walk(panel):
        if isinstance(control, cv.Canvas):
            assert control.width or getattr(parent, "width", None), f"{key}: a drawing with no width"


def test_the_helldivers_band_spans_the_card():
    band = stripe_strip(THEMES["helldivers"])
    assert band.width and band.width >= 2000 and band.clip_behavior == ft.ClipBehavior.HARD_EDGE
    assert roles(build_assessments(full_deliberation("helldivers")), "card_stripe")
