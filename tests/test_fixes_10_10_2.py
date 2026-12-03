"""10.10.2, from the daytime test vote of 2026-12-03: a reference collection's label needs a quote like its passages,
an exact quote written inside detail counts, and the correction names the "quote" field."""
from __future__ import annotations

import json

from core.voting.evidence import audit_evidence, collection_members, passage_start, quote_in_detail, supplied_passages
from core.models import VoteValue
from tests.test_traceable_arguments_and_review import parsed, raw_vote

LABEL = "Example Reference Library"
URL = "https://example.org/library/field-manual.pdf"
EXCERPT = "A larger picture may be seen on a wall chart than on a small screen, and it is easy to redraw together."
QUERY = "Should the team hang a wall chart in the hallway?"


def context(**extra):
    memory = {"external_reference_context": {"source": LABEL, "status": "available", "usage": "Cite source_url.",
                                             "matches": [{"title": "Field manual", "excerpt": EXCERPT, "source_url": URL}]}}
    ctx = {"memory_context": memory, **extra}
    ctx["evidence_passages"] = supplied_passages(QUERY, ctx)
    return ctx


def anchors(*evidence):
    return [audit["anchor"] for audit in audit_evidence({"claim": "c", "evidence": list(evidence)}, context())]


def raw_with(source, detail, quote=None):
    entry = f'"source": {json.dumps(source)}, "detail": {json.dumps(detail)}'
    if quote is not None:
        entry += f', "quote": {json.dumps(quote)}'
    return raw_vote().replace('"source": "proposal", "detail": "Supplied proposal assertions require verification."', entry)


# ---- the label stands for its passages -------------------------------------------------------------------

def test_the_label_lists_the_passages_under_it():
    assert collection_members(LABEL, context()) == {URL}
    assert collection_members(URL, context()) == set()
    assert collection_members("", context()) == set()


def test_citing_the_label_without_a_quote_is_sent_back_like_citing_the_address():
    assert anchors({"source": LABEL, "detail": "wall charts help"}, {"source": URL, "detail": "wall charts help"}) == [
        "missing_quote", "missing_quote"]


def test_citing_the_label_with_a_quote_from_one_of_its_passages_is_matched():
    assert anchors({"source": LABEL, "detail": "d", "quote": "easy to redraw together"}) == ["matched"]
    assert anchors({"source": LABEL, "detail": "d", "quote": "not in the passage"}) == ["mismatch"]


def test_a_source_with_its_own_text_is_not_a_collection():
    brief = {"source": "brief.md", "text": "The owner prefers short notes.", "items": [{"source": URL, "text": EXCERPT}]}
    assert collection_members("brief.md", {"second_brain": brief}) == set()


# ---- a quote written inside detail -----------------------------------------------------------------------

def test_an_exact_quote_inside_detail_counts():
    assert anchors({"source": URL, "detail": 'Charts help: "A larger picture may be seen on a wall chart" says the manual.'}) == ["matched"]
    assert anchors({"source": URL, "detail": "Quote: 'easy to redraw together.'"}) == ["matched"]
    assert anchors({"source": LABEL, "detail": "It says “seen on a wall chart than on a small screen”."}) == ["matched"]


def test_a_wrong_or_too_short_quote_inside_detail_still_needs_the_quote_field():
    assert anchors({"source": URL, "detail": 'It says "charts are always better than screens".'}) == ["missing_quote"]
    assert anchors({"source": URL, "detail": 'It says "wall chart" twice.'}) == ["missing_quote"]
    assert quote_in_detail("the team's chart isn't 'big' at all", [{"kind": "reference", "text": "the team's chart isn't big"}]) == ""


def test_the_proposal_is_unchanged_by_quotes_in_detail():
    assert anchors({"source": "proposal", "detail": 'It asks "hang a wall chart in the hallway".'}) == ["not_quoted"]


def test_a_voter_answer_with_the_quote_inside_detail_keeps_its_vote():
    vote = parsed(raw_with(URL, 'The manual: "A larger picture may be seen on a wall chart than on a small screen"'), context())
    assert vote.vote == VoteValue.APPROVE
    assert vote.validation_errors == []


def test_a_voter_answer_citing_the_label_without_a_quote_is_sent_back():
    vote = parsed(raw_with(LABEL, "Wall charts help teams."), context())
    assert vote.vote == VoteValue.ABSTAIN
    assert any(LABEL in error and "needs a short exact quote" in error for error in vote.validation_errors)


# ---- the correction says what to do ----------------------------------------------------------------------

def test_the_correction_names_the_quote_field_and_where_the_passage_starts():
    vote = parsed(raw_with(URL, "Wall charts help teams."), context())
    error = next(error for error in vote.validation_errors if "needs a short exact quote" in error)
    assert 'separate "quote" field' in error
    assert 'begins "A larger picture may be seen on a wall chart than on a small' in error


def test_the_passage_start_is_cut_at_a_word_and_found_through_the_label():
    assert passage_start(URL, context()) == "A larger picture may be seen on a wall chart than on a small"
    assert passage_start(LABEL, context()) == passage_start(URL, context())
    assert passage_start("proposal", context()) == ""
    assert passage_start(URL, {"evidence_passages": [{"source": URL, "text": "Short.", "kind": "reference"}]}) == "Short."
