"""10.13.0: the eleven review proposals the owner approved on 4 Dec 2026 ("Yes, all of them").

What the voters read in an extra round (22, 23, 24, 28, 29, 32), when the reruns stop (26), which evidence is accepted
(34, 35), when a review request reaches the owner (36) and the board's size (31). Example data only; no window
opens and no model is called.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from config.names import AETERNUM, BELLATOR, RATIONALIS, TRIBUNAL_AGENT_IDS
from core.models import FinalVerdict, Vote, VoteValue
from core.prompting import fit
from core.tribunal import look_up_questions
from core.voting import orchestrator as orchestrator_module
from core.voting.arguments import evidence_source_ids
from core.voting.engine import ConsensusEngine
from core.voting.evidence import audit_evidence, passages_for, quote_in_detail, quoted_in, supplied_passages
from core.voting.orchestrator import MAX_LOOKUP_CHARS, VotingOrchestrator, new_passages
from core.voting.relevance import about_the_proposal, key_words
from core.voting.rules import ConsensusRules
from tests.test_traceable_arguments_and_review import DEFAULT_NODES, _ScriptedRuntime
from ui import flet_app as gui
from ui.components.deliberation_board import HEIGHT, MIN_SCALE, WIDTH, board_scale, build_deliberation_board
from ui.themes.catalog import THEMES

DOORS = "Should the team put name cards on the meeting-room doors so rooms are found faster?"
ABOUT_DOORS = "Name cards on the meeting-room doors were tried on one floor and rooms were found sooner. "
WEATHER = "The weather report mentioned rain over the hills and a cold wind from the north. "
QUESTION = [{"agent": AETERNUM, "vote": "ABSTAIN", "asks": ["How often are rooms booked by mistake?"]}]


# ---- 22 and 23: what an extra round's look-up finds in earlier votes ----------------------------------------------

def _stub_look_up(monkeypatch, items):
    seen = {}

    def retrieve(text, limit=3, exclude=()):
        seen["exclude"] = set(exclude)
        return {"items": [item for item in items if item["session_id"] not in seen["exclude"]][:limit]}
    monkeypatch.setattr("core.memory.retrieval.retrieve_relevant_context", retrieve)
    monkeypatch.setattr("core.knowledge.ghostnotes.search", lambda text, limit=2: {"matches": []})
    return seen


def test_22_an_earlier_votes_recorded_outcome_comes_first(monkeypatch):
    outcome = {"followed": True, "result": "bad", "note": "cards fell off within a week"}
    _stub_look_up(monkeypatch, [{"session_id": "a", "score": 2, "proposal": "Name cards on the doors",
                                 "verdict": "APPROVE", "summary": "Cheap and quick. " * 60, "outcome": outcome},
                                {"session_id": "b", "score": 1, "proposal": "Door signs", "verdict": "DENY",
                                 "summary": "Too costly.", "outcome": None}])
    first, second = look_up_questions(QUESTION, {"items": []})
    assert first["text"].startswith("Recorded outcome: followed, turned out bad (cards fell off within a week). "
                                    "Earlier vote: Name cards on the doors")
    assert "turned out bad" in first["text"][:MAX_LOOKUP_CHARS]  # inside what the voters read
    assert second["text"].startswith("Earlier vote: Door signs")  # no outcome recorded: as before


def test_23_known_votes_are_left_out_before_the_best_three_are_taken(monkeypatch):
    items = [{"session_id": sid, "score": 5 - number, "proposal": f"Vote {sid}", "verdict": "APPROVE", "summary": ""}
             for number, sid in enumerate(["k1", "k2", "k3", "fourth"])]
    seen = _stub_look_up(monkeypatch, items)
    earlier = [{"after_round": 3, "passages": [{"source": "decision:k3", "text": "Earlier vote: Vote k3"},
                                               {"source": "https://example.test/a", "text": "Archive"}]}]
    passages = look_up_questions(QUESTION, {"items": [{"session_id": "k1"}, {"session_id": "k2"}]}, earlier)
    assert seen["exclude"] == {"k1", "k2", "k3"}
    assert [p["source"] for p in passages] == ["decision:fourth"]


def test_23_the_memory_search_leaves_out_the_excluded_votes_before_choosing(tmp_path):
    from core.memory.retrieval import retrieve_relevant_context
    history = tmp_path / "decision_history.json"
    records = [{"session_id": f"s{number}", "proposal": f"Name cards on the meeting-room doors, plan {number}",
                "verdict": "APPROVE", "synthesis_summary": "Cards on doors.", "timestamp": f"2026-11-0{number}T00:00:00"}
               for number in range(1, 5)]
    history.write_text(json.dumps(records), encoding="utf-8")
    sessions = tmp_path / "session_memory.json"
    sessions.write_text(json.dumps({"version": 1, "sessions": []}), encoding="utf-8")
    paths = {"session_path": sessions, "history_path": history, "outcomes_path": tmp_path / "outcomes.json"}
    best = retrieve_relevant_context("name cards on doors", limit=3, **paths)["items"]
    assert len(best) == 3
    excluded = {item["session_id"] for item in best}
    rest = retrieve_relevant_context("name cards on doors", limit=3, exclude=excluded, **paths)["items"]
    assert [item["session_id"] for item in rest] == sorted({"s1", "s2", "s3", "s4"} - excluded)


def test_23_the_tribunal_passes_the_earlier_look_ups(monkeypatch):
    from core import tribunal as tribunal_module
    from core.models import TribunalResult
    calls = []
    monkeypatch.setattr(tribunal_module, "look_up_questions", lambda *args: calls.append(args) or [])
    monkeypatch.setattr(tribunal_module, "build_context_packet", lambda query: {"items": [{"session_id": "k1"}]})
    monkeypatch.setattr(tribunal_module, "log_event", lambda *a, **kw: None)
    court = tribunal_module.Tribunal(DEFAULT_NODES, runtime=object())
    earlier = [{"passages": [{"source": "decision:k3", "text": "Earlier vote"}]}]

    def cast_votes(query, session_id, theme, sequential, memory_context, *, look_up=None, **_rerun):
        court.orchestrator.lookup_answers = earlier
        look_up(QUESTION)
        return {}
    monkeypatch.setattr(court.orchestrator, "cast_votes", cast_votes)
    monkeypatch.setattr(court.orchestrator, "attach_audit", lambda result: None)
    for name in ("_save_verdict", "_announce_verdict", "_queue_verdict_note"):
        monkeypatch.setattr(court, name, lambda result: None)
    monkeypatch.setattr(court, "_record_session_memory", lambda *a: None)
    monkeypatch.setattr(court.consensus_engine, "calculate_result", lambda q, v, s: TribunalResult(
        query=q, verdict=FinalVerdict.NO_CONSENSUS, confidence=0.0, reason="", votes={}, vote_distribution={},
        quorum_met=False, review_triggers=[], session_id=s, theme="military"))
    court.deliberate("Put name cards on the doors?")
    assert len(calls) == 1 and calls[0][0] == QUESTION
    assert calls[0][1] == {"items": [{"session_id": "k1"}]} and calls[0][2] is earlier


# ---- 24, 28 and 29: which looked-up passages are new and about the proposal --------------------------------------

def test_24_an_archived_article_the_voters_have_is_not_new_again():
    article = (ABOUT_DOORS * 15)[:1_200]
    context = {"memory_context": {"external_reference_context": {"matches": [
        {"source_url": "https://example.test/archive/doors", "excerpt": article}]}}}
    found = [{"source": "https://example.test/archive/doors", "text": article, "title": "Door cards"}]
    assert new_passages(found, DOORS, context) == []  # the 700-character copy is inside the 1,200-character one
    other = [{"source": "https://example.test/archive/doors", "text": "Rooms with name cards on the doors were "
                                                                       "booked by mistake less often."}]
    assert len(new_passages(other, DOORS, context)) == 1  # the same source with new words is still new


def test_28_a_passage_is_judged_on_the_part_the_voters_read():
    hidden = {"source": "https://example.test/wire", "title": "Weather",
              "text": WEATHER * 12 + ABOUT_DOORS}  # the words about the doors start after 900 characters
    assert len(WEATHER * 12) > MAX_LOOKUP_CHARS
    unrelated = []
    assert new_passages([hidden], DOORS, {}, unrelated) == []
    assert [item["source"] for item in unrelated] == ["https://example.test/wire"]
    shown = {"source": "decision:x", "text": ABOUT_DOORS + WEATHER * 12}
    assert [item["source"] for item in new_passages([shown], DOORS, {})] == ["decision:x"]


def test_29_short_capital_acronyms_are_key_words():
    proposal = "Fit GPS to the ATV?"
    assert key_words(proposal) == {"GPS", "ATV"}
    assert about_the_proposal({"source": "decision:g", "text": "The GPS on the ATV lost its signal in the hills."},
                              proposal)
    assert not about_the_proposal({"source": "https://example.test/w", "text": WEATHER}, proposal)
    assert not about_the_proposal({"source": "decision:h", "text": "gps and atv written in small letters"}, proposal)
    assert key_words("THE NEW PLAN FOR ALL OF US") == {"plan", "US"}  # ordinary words in capitals do not count
    assert key_words("Should the team provide data on the time and cost this week?") == set()


# ---- 26: no open questions end the reruns --------------------------------------------------------------------------

def _without_questions(monkeypatch, **helpers):
    events = []
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, payload, **k: events.append((name, payload)))
    monkeypatch.setattr(orchestrator_module, "owner_questions", lambda votes: [])
    runtime = _ScriptedRuntime(agree_from=99)
    orchestrator = VotingOrchestrator(DEFAULT_NODES, runtime)
    rules = ConsensusRules(consensus_reruns=3)
    orchestrator.cast_votes("Buy a kettle", "s1", "military", include_enrichment=False,
                            consensus_check=rules.consensus_reached, extra_rounds=3, **helpers)
    return runtime, [name for name, _ in events]


def test_26_with_no_questions_nothing_is_looked_up_and_no_blind_rerun_runs(monkeypatch):
    asked = []
    runtime, events = _without_questions(monkeypatch, look_up=lambda questions: asked.append(questions) or [])
    assert max(runtime.rounds_seen) == 3 and asked == []
    assert "rerun_without_questions" in events and "consensus_rerun" not in events


def test_26_with_no_questions_the_owner_is_not_asked_and_no_blind_rerun_runs(monkeypatch):
    asked = []
    runtime, events = _without_questions(monkeypatch, ask_owner=lambda questions: asked.append(questions) or "yes")
    assert max(runtime.rounds_seen) == 3 and asked == []
    assert "rerun_without_questions" in events


def test_26_a_vote_with_neither_helper_keeps_its_plain_reruns(monkeypatch):
    runtime, events = _without_questions(monkeypatch)  # a guest vote: nobody to ask and nothing looked up
    assert max(runtime.rounds_seen) == 6 and "rerun_without_questions" not in events


# ---- 32: the brief is shortened before the looked-up evidence goes ---------------------------------------------------

def test_32_the_brief_is_shortened_to_its_floor_before_earlier_passages_go(monkeypatch):
    context = {"memory_context": {"second_brain": "b" * 3_000},
               "lookup_answers": [{"after_round": 3, "passages": [{"source": "decision:old", "text": "o" * 700}]},
                                  {"after_round": 4, "passages": [{"source": "decision:new", "text": "n" * 700}]}]}
    monkeypatch.setattr(fit, "char_budget", lambda *a: len(str(context)) - 1_500)
    _, trimmed = fit.fit_prompt(str, context, 900)
    assert trimmed and set(trimmed) == {"memory_context.second_brain"}
    assert len(context["lookup_answers"]) == 2  # the evidence the voters asked for is kept
    budget = len(str(context)) - 900
    monkeypatch.setattr(fit, "char_budget", lambda *a: budget)
    _, trimmed = fit.fit_prompt(str, context, 900)
    assert trimmed == ["memory_context.second_brain", fit.EARLIER_LOOKUP]  # only once the brief is at its floor
    assert len(context["memory_context"]["second_brain"]) <= fit.BRIEF_FLOOR + 20


# ---- 34 and 35: what a quote must be ---------------------------------------------------------------------------------

NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)
STORY = "The operator cannot restart the pump without a second check, the inspectors said on Monday."


def _news_context(published):
    context = {"bellator_context_packet": {"rss_intelligence": {"items": [
        {"title": "Pump checks", "source": "Example Wire", "url": "https://example.test/news/pump",
         "published_at": published.isoformat(), "excerpt": STORY, "max_age_days": 3}]}}}
    context["evidence_passages"] = supplied_passages("Approve the new pump procedure?", context)
    return context


def _audit(context, **evidence):
    argument = {"claim": "c", "evidence": [{"source": "Example Wire", "detail": "the wire reports it", **evidence}]}
    return audit_evidence(argument, context, now=NOW)[0]


def test_34_a_publishers_name_stands_for_its_articles():
    context = _news_context(NOW - timedelta(days=20))
    assert "Example Wire" in evidence_source_ids(context)  # a supplied source id, so a voter may cite it
    assert [item["source"] for item in passages_for("Example Wire", context)] == ["https://example.test/news/pump"]
    assert _audit(context)["anchor"] == "missing_quote"  # a quote is needed, as for the web address
    quoted = _audit(context, quote="cannot restart the pump")
    assert quoted["anchor"] == "matched" and quoted["freshness"] == "stale"  # and its age is checked
    fresh = _audit(_news_context(NOW - timedelta(days=1)), quote="cannot restart the pump")
    assert fresh["anchor"] == "matched" and fresh["freshness"] == "current"


def test_35_a_quote_must_start_and_end_on_whole_words():
    assert quoted_in("The operator cannot", STORY) and quoted_in("second check,", STORY)
    assert not quoted_in("The operator can", STORY)  # "cannot" cut to "can" reverses the meaning
    assert not quoted_in("perator cannot", STORY)
    assert not quoted_in("The pump can", "The pump can't run dry.")
    assert quoted_in("The pump can't run", "The pump can't run dry.")
    assert quoted_in("(the pump)", "Check it (the pump) daily.")
    context = _news_context(NOW - timedelta(days=1))
    assert _audit(context, quote="The operator can")["anchor"] == "mismatch"
    assert _audit(context, quote="The operator cannot")["anchor"] == "matched"
    passages = passages_for("Example Wire", context)
    assert quote_in_detail('it says "The operator can restart"', passages) == ""
    assert quote_in_detail('it says "The operator cannot restart the pump"', passages) == \
        "The operator cannot restart the pump"


# ---- 36: a confident review request reaches the owner even below the quorum ----------------------------------------

def _votes(review_confidence):
    items = {role: Vote(role, DEFAULT_NODES[role].role, VoteValue.ABSTAIN, .2, "Not sure", evidence_quality=.5)
             for role in TRIBUNAL_AGENT_IDS}
    items[RATIONALIS] = Vote(RATIONALIS, DEFAULT_NODES[RATIONALIS].role, VoteValue.DENY, review_confidence,
                             "A critical risk", evidence_quality=.8, critical_risk=True, review_required=True,
                             review_reason="The containment plan has no rollback")
    return items


def test_36_a_confident_review_request_over_a_critical_risk_escalates_before_the_quorum():
    engine = ConsensusEngine(ConsensusRules(), "military")
    result = engine.calculate_result("Security threat attack containment", _votes(.95), "test")
    assert result.verdict == FinalVerdict.ESCALATE
    assert result.terminal_branch == "explicit_review_requested_below_quorum" and result.quorum_met is False
    assert "The containment plan has no rollback" in result.reason
    assert engine.rerun_check("Security threat attack containment")(_votes(.95))  # no reruns first


def test_36_an_unconfident_review_request_still_needs_the_quorum():
    engine = ConsensusEngine(ConsensusRules(), "military")
    result = engine.calculate_result("Security threat attack containment", _votes(.2), "test")
    assert result.verdict == FinalVerdict.NO_CONSENSUS
    assert result.terminal_branch == "confidence_threshold_no_quorum"


# ---- 31: the board fits the window --------------------------------------------------------------------------------

def test_31_the_board_shrinks_to_fit_and_never_grows():
    assert board_scale() == 1 and board_scale(2_000, 900) == 1
    assert board_scale(WIDTH / 2) == 0.5 and board_scale(None, HEIGHT / 2) == 0.5
    assert board_scale(WIDTH * 0.8, HEIGHT * 0.6) == 0.6
    assert board_scale(50, 50) == MIN_SCALE  # unreadable below that: cut at the sides instead


def test_31_a_shrunk_board_is_drawn_full_size_then_scaled():
    full = build_deliberation_board(THEMES["military"], {}, space_width=2_000, space_height=900)
    assert full.content.width == WIDTH and full.content.scale is None  # unchanged when it fits
    small = build_deliberation_board(THEMES["military"], {}, space_width=WIDTH / 2, space_height=900)
    stack = small.content
    assert stack.data["role"] == "deliberation_board_scaled" and (stack.width, stack.height) == (WIDTH / 2, HEIGHT / 2)
    board = stack.controls[0]
    assert (board.width, board.height, board.left, board.top) == (WIDTH, HEIGHT, 0, 0)
    assert board.scale.scale == 0.5 and (board.content.width, board.content.height) == (WIDTH, HEIGHT)


def test_31_the_space_follows_the_window():
    page = type("Page", (), {"width": 900, "height": 700})()
    space = gui.deliberation_board_space(page)
    assert space["space_width"] == 900 - gui.DELIBERATION_INSET
    assert space["space_height"] == (700 - gui.FOOTER_HEIGHT - gui.DELIBERATION_INSET) * 0.4
    assert gui.deliberation_board_space(type("Page", (), {})()) == {"space_width": None, "space_height": None}


def test_31_resizing_the_window_refits_an_open_board():
    from tests.helpers.gui_harness import make_gui_state
    from tests.test_diagnostics_overlay_reentrant_guard import FakePage

    state = make_gui_state("military")
    state.deliberation_viewer_open = True
    page = FakePage()
    page.width, page.height = 1_600, 1_000
    page.on_resized = None  # the app only hooks resizing on pages that support it
    gui._render_page(page, state)
    board = state.live_panels["deliberation_board"][0]
    assert board.content.width == WIDTH  # room enough: drawn as before
    page.height = 600  # shorter, still wide: no full redraw, only the board refits
    page.on_resized(None)
    assert state.live_panels["deliberation_board"][0] is board
    assert board.content.data["role"] == "deliberation_board_scaled" and board.content.data["scale"] < 1
