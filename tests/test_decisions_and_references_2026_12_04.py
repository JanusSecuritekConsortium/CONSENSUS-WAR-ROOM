"""10.15.0: an approval says what is settled and what is still the owner's to decide; everyday questions get only
references that are about them, or only the proposal (owner, 4 Dec 2026). Example data only; no model is called and
no window opens.
"""
from __future__ import annotations

import json

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.models import FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting.decision_points import decision_lines, decision_points
from core.voting.parser import parse_vote
from core.voting.relevance import materially_related

SCHEDULING = ("Should the booking app send late reminders to customers whose appointment payment is overdue, "
              "and stop the reminders once enough bookings are paid?")


def _vote(key, value, conditions=(), suggestions=(), errors=()):
    return Vote(key, DEFAULT_NODES[key].role, value, .9, "Reasoned", conditions=list(conditions),
                suggestions=list(suggestions), validation_errors=list(errors))


def _result(votes, verdict=FinalVerdict.APPROVE):
    return TribunalResult(SCHEDULING, verdict, .9, "Majority approves.", votes, {}, True, [], "s1", "military")


DEMO = {
    RATIONALIS: _vote(RATIONALIS, VoteValue.APPROVE, ["Stop late reminders once 5% of bookings are late",
                                                      "Log every reminder sent"]),
    AETERNUM: _vote(AETERNUM, VoteValue.APPROVE, ["Stop late reminders once 10% of bookings are late",
                                                  "Log every reminder sent"], ["Offer an opt-out link"]),
    BELLATOR: _vote(BELLATOR, VoteValue.APPROVE, ["Log every reminder sent", "Run a two-week pilot first"]),
}


# ---- 1: settled conditions, the owner's decisions and suggestions -------------------------------------------------

def test_an_approval_separates_what_is_settled_from_what_the_owner_decides():
    points = decision_points(_result(DEMO))
    assert points["settled"] == ["Log every reminder sent (every approving voter)"]
    assert points["decide"] == [
        "Voters differ: RATIONALIS: Stop late reminders once 5% of bookings are late; "
        "AETERNUM: Stop late reminders once 10% of bookings are late",
        "Required by BELLATOR, not by AETERNUM and RATIONALIS: Run a two-week pilot first"]
    assert points["suggestions"] == ["AETERNUM: Offer an opt-out link"]
    lines = decision_lines(points)
    assert lines[0] == "Settled:" and "For you to decide:" in lines and "Suggestions (optional):" in lines


def test_no_consensus_is_invented_and_a_denial_has_no_decision_points():
    one = {RATIONALIS: _vote(RATIONALIS, VoteValue.APPROVE, ["Stop reminders at 5%"]),
           AETERNUM: _vote(AETERNUM, VoteValue.APPROVE, ["Stop reminders at 5%"]),
           BELLATOR: _vote(BELLATOR, VoteValue.DENY, ["Never send reminders"])}
    points = decision_points(_result(one))
    assert points["settled"] == ["Stop reminders at 5% (every approving voter)"]  # the denier's is not a condition
    assert not points["decide"]
    for verdict in (FinalVerdict.DENY, FinalVerdict.NO_CONSENSUS, FinalVerdict.ESCALATE, FinalVerdict.CAUTION):
        assert decision_points(_result(DEMO, verdict)) == {"settled": [], "decide": [], "suggestions": []}
    failed = {**DEMO, BELLATOR: _vote(BELLATOR, VoteValue.APPROVE, ["Anything"], ["x"], errors=["bad answer"])}
    points = decision_points(_result(failed))
    assert not any("Anything" in item for item in points["settled"] + points["decide"])
    assert points["suggestions"] == ["AETERNUM: Offer an opt-out link"]


def test_the_answer_format_has_a_suggestions_line_kept_apart_from_conditions():
    from core.prompting.assembler import assemble_monolith_prompt
    text = assemble_monolith_prompt(DEFAULT_NODES[AETERNUM], SCHEDULING, {})
    assert "SUGGESTIONS:" in text and "CONDITIONS:" in text
    raw = ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.7\nCRITICAL_RISK: false\nRATIONALE: Fine.\n"
           "RISKS: none\nCONDITIONS: Stop reminders at 5%\nSUGGESTIONS: Offer an opt-out link, Use plain words\n")
    vote = parse_vote(raw, DEFAULT_NODES[AETERNUM], 0.1, "mock")
    assert vote.conditions == ["Stop reminders at 5%"]
    assert vote.suggestions == ["Offer an opt-out link", "Use plain words"]
    as_json = json.dumps({"VOTE": "APPROVE", "CONFIDENCE": 0.9, "EVIDENCE_QUALITY": 0.7, "CRITICAL_RISK": False,
                          "RATIONALE": "Fine.", "RISKS": [], "CONDITIONS": ["Stop reminders at 5%"],
                          "SUGGESTIONS": ["Offer an opt-out link"]})
    assert parse_vote(as_json, DEFAULT_NODES[AETERNUM], 0.1, "mock").suggestions == ["Offer an opt-out link"]
    older = parse_vote(raw.replace("SUGGESTIONS: Offer an opt-out link, Use plain words\n", ""),
                       DEFAULT_NODES[AETERNUM], 0.1, "mock")
    assert older.suggestions == [] and not older.validation_errors  # a model that leaves it out is not refused


def test_suggestions_are_never_asked_as_questions():
    from core.voting.orchestrator import owner_questions
    votes = {AETERNUM: _vote(AETERNUM, VoteValue.ABSTAIN, ["How many bookings are late now?"], ["Offer an opt-out"])}
    asks = owner_questions(votes)[0]["asks"]
    assert "How many bookings are late now?" in asks and "Offer an opt-out" not in asks


def test_the_report_and_the_cable_show_the_decision_points():
    from core.export.cable import render_cable
    from core.export.verdict import _markdown
    result = _result(DEMO)
    cable = render_cable(result)
    assert "SETTLED AND FOR YOU TO DECIDE" in cable and "Voters differ: RATIONALIS" in cable
    payload = {"proposal_id": "p", "votes": {}, "final_verdict": "APPROVE", "decision_points": decision_points(result)}
    text = _markdown(payload)
    assert "## Settled and for you to decide" in text and "- Log every reminder sent (every approving voter)" in text


def test_the_saved_verdict_and_a_background_vote_keep_the_decision_points():
    from core.history import result_to_dict
    from integrations.mcp.tribunal_job import summary
    payload = result_to_dict(_result(DEMO))
    assert payload["decision_points"]["settled"] == ["Log every reminder sent (every approving voter)"]
    assert payload["votes"][AETERNUM]["suggestions"] == ["Offer an opt-out link"]
    assert summary(payload)["decision_points"]["decide"][0].startswith("Voters differ")


def test_the_verdict_panel_shows_settled_and_your_decision():
    import flet as ft
    from ui.components.verdict_panel import build_verdict_panel
    from ui.themes.catalog import THEMES
    panel = build_verdict_panel(THEMES["military"], _result(DEMO))

    def texts(control):
        found = []
        if isinstance(control, ft.Text) and isinstance(control.value, str):
            found.append(control.value)
        for child in (getattr(control, "controls", None) or []) + [getattr(control, "content", None)]:
            if child is not None:
                found.extend(texts(child))
        return found
    shown = "\n".join(texts(panel))
    assert "SETTLED" in shown and "YOUR DECISION" in shown and "Voters differ" in shown
    plain = "\n".join(texts(build_verdict_panel(THEMES["military"], _result(DEMO, FinalVerdict.DENY))))
    assert "YOUR DECISION" not in plain  # nothing added when there is nothing to decide


# ---- 2: references must be about the question; a proposal-only mode -----------------------------------------------

MANUAL = {"title": "Collection management handbook",
          "excerpt": "Analysts schedule collection tasks and reminders for overdue intelligence requirements."}
ABOUT = {"title": "Booking app reminders",
         "excerpt": "Late payment reminders for booking appointments cut overdue customers by a third."}


def test_a_reference_must_share_a_real_part_of_the_questions_subject():
    assert materially_related(ABOUT, SCHEDULING)
    assert not materially_related(MANUAL, SCHEDULING)  # one or two words in common is not enough here
    assert materially_related({"text": "The kettle was descaled."}, "Buy a kettle?")


def test_the_background_keeps_only_material_references(monkeypatch):
    from core.memory import context
    monkeypatch.setattr(context, "retrieve_relevant_context", lambda *a, **k: {"items": [], "prior_decisions_used": 0,
                                                                                "summary": "none"})
    monkeypatch.setattr(context, "shared_brain_context", lambda: {"summary": "brief"})
    asked = {}

    def search(query, limit=3):
        asked["limit"] = limit
        return {"source": "S2 Underground GhostNotes", "status": "available",
                "matches": [{**MANUAL, "source_url": "https://example.test/manual"},
                            {**ABOUT, "source_url": "https://example.test/booking"}]}
    monkeypatch.setattr(context, "search_ghostnotes", search)
    packet = context.build_context_packet(SCHEDULING)
    assert asked["limit"] == 8  # more candidates, then only the material ones
    assert [m["source_url"] for m in packet["external_reference_context"]["matches"]] == ["https://example.test/booking"]
    assert packet["external_reference_context"]["left_out"] == 1
    monkeypatch.setattr(context, "search_ghostnotes", lambda query, limit=3: {"matches": [
        {**MANUAL, "source_url": "https://example.test/manual"}]})
    assert "external_reference_context" not in context.build_context_packet(SCHEDULING)


def test_proposal_only_uses_nothing_but_the_proposal(monkeypatch):
    from core.memory import context
    monkeypatch.setattr(context, "retrieve_relevant_context", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    monkeypatch.setattr(context, "search_ghostnotes", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    monkeypatch.setattr(context, "shared_brain_context", lambda: (_ for _ in ()).throw(AssertionError))
    packet = context.build_context_packet(SCHEDULING, proposal_only=True)
    assert packet["items"] == [] and packet["prior_decisions_used"] == 0 and "second_brain" not in packet
    assert packet["proposal_only"] is True


def test_news_must_be_about_the_question(monkeypatch):
    from core.data_sources import rss_backbone
    backbone = rss_backbone.RssIntelligenceBackbone.__new__(rss_backbone.RssIntelligenceBackbone)
    stored = [{"title": "Strait patrols increase", "source": "Wire", "url": "https://example.test/a",
               "excerpt": "Naval patrols near the strait increased this week."},
              {"title": "Booking apps add reminders", "source": "Wire", "url": "https://example.test/b",
               "excerpt": "Booking apps now send late payment reminders for overdue appointments."}]
    asked = {}

    class Store:
        def search(self, query, taxonomy_tags=None, limit=12):
            asked["limit"] = limit
            return list(stored)
    backbone.store = Store()
    packet = backbone.build_packet(SCHEDULING)
    assert asked["limit"] > 12
    assert [item["url"] for item in packet["items"]] == ["https://example.test/b"]
    assert [item["url"] for item in packet["citations"]] == ["https://example.test/b"]
    assert packet["left_out"] == 1 and packet["item_count"] == 1


def test_a_proposal_only_vote_has_no_background_no_look_ups_and_says_so(monkeypatch):
    from core import tribunal as tribunal_module
    calls = {}
    monkeypatch.setattr(tribunal_module, "build_context_packet",
                        lambda query, proposal_only=False: calls.setdefault("proposal_only", proposal_only) and
                        {"prior_decisions_used": 0, "items": [], "summary": "Proposal only.", "proposal_only": True}
                        or {"prior_decisions_used": 0, "items": [], "summary": "Proposal only.", "proposal_only": True})
    monkeypatch.setattr(tribunal_module, "log_event", lambda *a, **kw: None)
    court = tribunal_module.Tribunal(DEFAULT_NODES, runtime=object())

    def cast_votes(query, session_id, theme, sequential, memory_context, *, include_enrichment=True, look_up=None,
                   **_rerun):
        calls.update(enrichment=include_enrichment, look_up=look_up, memory=memory_context)
        return {}
    monkeypatch.setattr(court.orchestrator, "cast_votes", cast_votes)
    monkeypatch.setattr(court.orchestrator, "attach_audit", lambda result: None)
    for name in ("_save_verdict", "_announce_verdict", "_queue_verdict_note"):
        monkeypatch.setattr(court, name, lambda result: None)
    monkeypatch.setattr(court, "_record_session_memory", lambda *a: None)
    result = court.deliberate(SCHEDULING, proposal_only=True)
    assert calls["proposal_only"] is True and calls["enrichment"] is False and calls["look_up"] is None
    assert "proposal_only" in result.review_triggers


def test_the_command_line_background_votes_and_mcp_accept_proposal_only(monkeypatch, tmp_path):
    import inspect
    from core import cli
    from integrations.mcp import consensus_mcp_server as server, tribunal_job
    source = inspect.getsource(cli.main)
    assert '"--proposal-only"' in source and "proposal_only=bool(args.proposal_only)" in source
    ticket = tribunal_job.start("Buy a kettle?", jobs_dir=tmp_path, launch=lambda ticket: None,
                                check_memory=lambda: None, free_local_ai=lambda: [],
                                options={"proposal_only": True})["ticket"]
    assert json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))["options"] == {"proposal_only": True}
    assert "proposal_only=bool(options.get(\"proposal_only\"))" in inspect.getsource(tribunal_job)
    started = {}
    monkeypatch.setattr(tribunal_job, "start", lambda question, options=None: started.update(
        question=question, options=options) or {"status": "queued", "ticket": "t"})
    server.tribunal_deliberate({"question": "Buy a kettle?", "proposal_only": True})
    assert started == {"question": "Buy a kettle?", "options": {"proposal_only": True}}
    server.tribunal_deliberate({"question": "Buy a kettle?"})
    assert started["options"] is None  # the default is unchanged
    import pytest
    with pytest.raises(ValueError):
        server.tribunal_deliberate({"question": "q", "model": "x"})
    schema = next(tool for tool in server.TOOLS if tool["name"] == "tribunal_deliberate")["inputSchema"]
    assert schema["properties"]["proposal_only"]["type"] == "boolean"
