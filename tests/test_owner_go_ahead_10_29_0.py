"""10.29.0: the proposals the owner let through on 13 Dec 2026 ("Don't allow it for me to grant permission unless it's
a very, very major change"). Example data only; no window opens and no model is called."""
from __future__ import annotations

import json

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.prompting.fit import fit_prompt
from core.voting import orchestrator as orchestrator_module
from core.voting.orchestrator import VotingOrchestrator, peer_cited_sources

EARLIER = "decision:abc123def456"
PASSAGE = ("Earlier vote: Should the team label the spare cables? Verdict: APPROVE. Labelling is cheap, quick and "
           "easy to undo.")
QUOTE = "Labelling is cheap, quick and easy to undo"


# ---- 65: the earlier votes' summary follows the votes left in the prompt ------------------------------------------

def _memory(count):
    items = [{"session_id": f"s{n}", "proposal": f"Earlier proposal number {n}", "verdict": "APPROVE",
              "source": f"decision:s{n}", "text": f"Earlier vote {n}. " + "x" * 400} for n in range(count)]
    return {"prior_decisions_used": count, "items": items, "summary": "\n".join(f"s{n} | APPROVE" for n in range(count))}


def test_65_a_trimmed_earlier_vote_leaves_the_summary_too():
    context = {"memory_context": _memory(3)}
    prompt, trimmed = fit_prompt(lambda c: json.dumps(c), context, 1600, system_prompt_chars=char_room(context))
    assert "memory_context.items" in trimmed
    kept = [item["session_id"] for item in context["memory_context"]["items"]]
    summary = context["memory_context"]["summary"]
    assert kept != ["s0", "s1", "s2"]
    for n in range(3):
        assert (f"s{n} |" in summary) == (f"s{n}" in kept)
    assert context["memory_context"]["prior_decisions_used"] == len(kept)


def test_65_all_earlier_votes_trimmed_says_none_retrieved():
    context = {"memory_context": _memory(2)}
    fit_prompt(lambda c: json.dumps(c), context, 1600, system_prompt_chars=char_room(context, keep=0))
    assert context["memory_context"]["items"] == []
    assert context["memory_context"]["summary"] == "No prior decisions retrieved."


def char_room(context, keep=1):
    """A system prompt size that leaves room for the context with only `keep` earlier votes."""
    from core.prompting.fit import char_budget
    full = len(json.dumps(context))
    per_item = len(json.dumps(context["memory_context"]["items"][0])) + 2
    drop = len(context["memory_context"]["items"]) - keep
    return char_budget(1600) - (full - drop * per_item) + 10


# ---- 62: a source a peer cited is citable by the voter who read the peer's claim ------------------------------------

class _PeerCitingRuntime:
    """RATIONALIS cites the earlier vote from round 1; BELLATOR, whose prompt never held it, copies it from round 2."""

    def __init__(self):
        self.config = type("Config", (), {"backend": "msty"})()

    def send_to_agent(self, agent_id, prompt, context):
        number = context["deliberation"]["round"]
        evidence = [{"source": "proposal", "detail": "The proposal states the plan."}]
        if agent_id == RATIONALIS or (agent_id == BELLATOR and number >= 2):
            evidence.append({"source": EARLIER, "detail": "An earlier vote approved the same kind of plan.",
                             "quote": QUOTE})
        argument = {"claim": f"{agent_id} approves.", "evidence": evidence, "assumptions": ["The plan is as stated."],
                    "strongest_objection": "It costs a little time.", "change_condition": "A real cost appears."}
        rounds = context["deliberation"]["previous_rounds"]
        peers = []
        if rounds:
            latest = rounds[-1]
            peers = [{"peer": peer, "round": latest["round"], "claim": item["argument"]["claim"],
                      "stance": "support", "reason": "We agree."}
                     for peer, item in latest["assessments"].items() if peer != agent_id]
        return ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.7\nCRITICAL_RISK: false\n"
                "RATIONALE: Cheap and reversible.\nRISKS: none\nCONDITIONS: none\n"
                f"ARGUMENT: {json.dumps(argument)}\nPEER_RESPONSES: {json.dumps(peers)}\n"
                "REVIEW_REQUIRED: false\nREVIEW_REASON: \nVOTE_CHANGE_REASON: \nUNRESOLVED_DISAGREEMENTS: []\n")


def _bellator_never_gets_earlier_votes(render, context, max_output_tokens, system_prompt_chars=0):
    if context.get("model") == DEFAULT_NODES[BELLATOR].model:
        context["memory_context"]["items"] = []
        return render(context), ["memory_context.items"]
    return render(context), []


def _vote(monkeypatch):
    events = []
    monkeypatch.setattr(orchestrator_module, "fit_prompt", _bellator_never_gets_earlier_votes)
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, payload, **k: events.append((name, payload)))
    memory = {"prior_decisions_used": 1, "summary": "One earlier vote.",
              "items": [{"session_id": "abc123def456", "source": EARLIER, "text": PASSAGE}]}
    orchestrator = VotingOrchestrator(DEFAULT_NODES, _PeerCitingRuntime())
    votes = orchestrator.cast_votes("Should the team label the drawer of spare cables?", "s62", "military",
                                    memory_context=memory, include_enrichment=False)
    return orchestrator, votes, events


def test_62_a_voter_may_cite_an_earlier_vote_a_peer_cited(monkeypatch):
    orchestrator, votes, events = _vote(monkeypatch)
    assert orchestrator.complete
    assert not any(vote.validation_errors for vote in votes.values())
    from_peers = [payload for name, payload in events if name == "peer_sources_kept"]
    assert any(item["agent_id"] == BELLATOR and item["sources"] == [EARLIER] for item in from_peers)


def test_62_without_the_fix_the_vote_stops(monkeypatch):
    monkeypatch.setattr(orchestrator_module, "peer_cited_sources", lambda *a: {})
    orchestrator, votes, _ = _vote(monkeypatch)
    assert not orchestrator.complete
    assert "argument evidence source not supplied" in votes[BELLATOR].validation_errors


def test_62_only_sources_a_peer_cited_and_was_given_count():
    record = {"source": EARLIER, "text": PASSAGE, "kind": "reference"}
    transcript = [
        {"agent_id": RATIONALIS, "argument": {"evidence": [{"source": EARLIER}, {"source": "decision:invented"}]}},
        {"agent_id": AETERNUM, "validation_errors": ["bad"], "argument": {"evidence": [{"source": "decision:x"}]}},
        {"agent_id": BELLATOR, "argument": {"evidence": [{"source": "decision:own"}]}},
    ]
    given = {RATIONALIS: {EARLIER: [record]}, AETERNUM: {"decision:x": []}, BELLATOR: {"decision:own": []}}
    assert peer_cited_sources(transcript, BELLATOR, given) == {EARLIER: [record]}


# ---- 51: cached GDELT news needs a quote and passes the news age check -------------------------------------------

def _gdelt_item(published="20261101T120000Z"):
    return {"item_id": "g1", "source": "gdelt", "source_type": "open_event_search", "title": "Port strike ends in Rotterdam",
            "summary": published, "url": "https://news.example.test/port", "published_at": published,
            "fetched_at": "2026-12-13T08:00:00+00:00"}


def test_51_a_cached_gdelt_item_has_its_title_as_passage_and_the_news_age_limit():
    from core.voting.evidence import supplied_passages
    records = supplied_passages("Q", {"bellator_context_packet": {"real_data_layer": {"items": [_gdelt_item()]}}})
    record = next(r for r in records if r["source"] == "https://news.example.test/port")
    assert record["text"] == "Port strike ends in Rotterdam"  # the date in `summary` is not text
    assert record["published_at"] == "2026-11-01T12:00:00+00:00" and record["max_age_days"] == 14.0


def test_51_citing_it_needs_a_quote_and_a_month_old_item_is_stale():
    from datetime import datetime, timezone
    from core.voting.evidence import audit_evidence, supplied_passages
    context = {"items": [_gdelt_item()]}
    context["evidence_passages"] = supplied_passages("Q", context)
    now = datetime(2026, 12, 13, tzinfo=timezone.utc)
    unquoted = audit_evidence({"evidence": [{"source": "https://news.example.test/port"}]}, context, now)
    quoted = audit_evidence({"evidence": [{"source": "https://news.example.test/port", "quote": "Port strike ends"}]},
                            context, now)
    assert unquoted[0]["anchor"] == "missing_quote"
    assert quoted[0]["anchor"] == "matched" and quoted[0]["freshness"] == "stale"


def test_51_other_data_items_are_unchanged():
    from core.voting.evidence import supplied_passages
    acled = {**_gdelt_item(), "source": "acled", "url": "https://acled.example.test/e"}
    assert [r["source"] for r in supplied_passages("Q", {"items": [acled]})] == ["proposal"]


# ---- 57: a corrected news article replaces the old text -------------------------------------------------------------

def test_57_a_republished_item_keeps_the_new_title_text_and_date(tmp_path):
    from core.data_sources.rss_store import RssIntelligenceStore
    store = RssIntelligenceStore(tmp_path / "intelligence.db")
    store.sync_sources([{"source_id": "s", "name": "Source", "tier": 1, "url": "https://example.test/feed",
                         "enabled": True, "taxonomy_tags": ["ENERGY"]}])
    first = {"guid": "1", "title": "Plant closes", "url": "https://example.test/1", "excerpt": "The plant closes.",
             "published_at": "2026-12-10T08:00:00+00:00"}
    fixed = {**first, "title": "Plant stays open", "excerpt": "Correction: the plant stays open.",
             "published_at": "2026-12-11T08:00:00+00:00"}
    store.upsert_items("s", [first], ["ENERGY"])
    assert store.upsert_items("s", [fixed], ["ENERGY"]) == {"inserted": 0, "deduplicated": 1}
    [item] = store.search("plant")
    assert item["title"] == "Plant stays open" and item["excerpt"] == "Correction: the plant stays open."
    assert item["published_at"].startswith("2026-12-11")


def test_57_an_item_matched_only_by_its_text_keeps_its_date(tmp_path):
    from core.data_sources.rss_store import RssIntelligenceStore
    store = RssIntelligenceStore(tmp_path / "intelligence.db")
    store.sync_sources([{"source_id": "s", "name": "Source", "tier": 1, "url": "https://example.test/feed",
                         "enabled": True, "taxonomy_tags": ["ENERGY"]}])
    first = {"guid": "1", "title": "Plant closes", "url": "", "excerpt": "The plant closes.",
             "published_at": "2026-12-10T08:00:00+00:00"}
    store.upsert_items("s", [first], ["ENERGY"])
    again = {**first, "guid": "2", "published_at": "2026-12-12T08:00:00+00:00"}
    assert store.upsert_items("s", [again], ["ENERGY"]) == {"inserted": 0, "deduplicated": 1}
    [item] = store.search("plant")
    assert item["published_at"].startswith("2026-12-10")  # a copy, not a correction: nothing rewritten


# ---- 59: a publisher's name kept from an earlier round keeps its articles' passages --------------------------------

def test_59_a_kept_publisher_name_needs_a_quote_and_its_age_is_checked():
    from datetime import datetime, timezone
    from core.voting.evidence import audit_evidence, supplied_passages
    from core.voting.orchestrator import carry_earlier_sources, supplied_by_source
    article = {"source": "Reuters", "url": "https://reuters.example.test/a", "title": "Rates held",
               "excerpt": "The central bank held rates at four percent.", "published_at": "2026-10-01T00:00:00+00:00",
               "max_age_days": 14.0}
    round_one = {"bellator_context_packet": {"rss_intelligence": {"items": [article]}}}
    round_one["evidence_passages"] = supplied_passages("Q", round_one)
    given = supplied_by_source(round_one)
    assert [r["source"] for r in given["Reuters"]] == ["https://reuters.example.test/a"]
    round_two = {"evidence_passages": supplied_passages("Q", {}), "evidence_source_ids": ["proposal"]}
    assert "Reuters" in carry_earlier_sources(round_two, given)
    now = datetime(2026, 12, 13, tzinfo=timezone.utc)
    unquoted = audit_evidence({"evidence": [{"source": "Reuters"}]}, round_two, now)
    quoted = audit_evidence({"evidence": [{"source": "Reuters", "quote": "held rates at four percent"}]}, round_two, now)
    assert unquoted[0]["anchor"] == "missing_quote"
    assert quoted[0]["anchor"] == "matched" and quoted[0]["freshness"] == "stale"


# ---- 60: a long earlier proposal leaves room for its verdict and summary --------------------------------------------

def test_60_a_long_earlier_proposal_is_shortened_inside_its_passage():
    from core.memory.retrieval import DECISION_PROPOSAL_CHARS, decision_passage
    item = {"proposal": "Replace the office printer " + "with careful planning " * 60, "verdict": "APPROVE",
            "summary": "Approved on condition that the old toner is used up first."}
    text = decision_passage(item)
    assert text.endswith("Approved on condition that the old toner is used up first.")
    assert "Verdict: APPROVE" in text and "[...]" in text
    assert len(text.split(" Verdict:")[0]) < DECISION_PROPOSAL_CHARS + 30


def test_60_a_short_earlier_proposal_is_whole():
    from core.memory.retrieval import decision_passage
    text = decision_passage({"proposal": "Label the cables?", "verdict": "APPROVE", "summary": "Cheap."})
    assert text == "Earlier vote: Label the cables? Verdict: APPROVE. Cheap."


# ---- 64: units after a number count -------------------------------------------------------------------------------

def test_64_days_and_years_differ_but_times_and_retries_agree():
    from core.voting.decision_points import _units
    assert _units("keep logs 30 days") != _units("keep logs 30 years")
    assert _units("keep logs thirty days") == _units("keep logs for 30 days") == ("day",)
    # 10.35.1 reads times and retries as one "count" unit; they still agree (10.35.4 updated this label).
    assert _units("retry 3 times") == _units("retry 3 retries") == ("count",)
    assert _units("cap at 5 GB") == ("gb",) and _units("pay 40 euros") == ("euro",)


def test_64_opposite_units_go_under_voters_differ():
    from core.models import FinalVerdict, Vote, VoteValue
    from core.voting.decision_points import decision_points

    def vote(key, condition):
        return Vote(node_key=key, role=key, vote=VoteValue.APPROVE, confidence=0.9, reasoning="ok",
                    conditions=[condition], model="m")

    result = type("Result", (), {"verdict": FinalVerdict.APPROVE, "votes": {
        RATIONALIS: vote(RATIONALIS, "Keep the audit logs 30 days"),
        AETERNUM: vote(AETERNUM, "Keep the audit logs 30 years"),
        BELLATOR: vote(BELLATOR, "Keep the audit logs 30 days")}})()
    points = decision_points(result)
    assert not points["settled"]
    assert any(item.startswith("Voters differ") for item in points["decide"])


# ---- 61: outcomes are saved under a lock --------------------------------------------------------------------------

def test_61_an_outcome_is_saved_under_a_lock_that_is_released(tmp_path, monkeypatch):
    from core.memory import outcomes
    history = tmp_path / "history.json"
    history.write_text(json.dumps([{"session_id": "a1", "verdict": "APPROVE", "backend": "msty-runtime",
                                    "real_model": True, "query": "Label the cables?"}]), encoding="utf-8")
    monkeypatch.setattr(outcomes, "_decisions_strict", lambda path: [{"session_id": "a1"}, {"session_id": "b2"}])
    path = tmp_path / "outcomes.json"
    seen = []
    real_write = outcomes._write
    monkeypatch.setattr(outcomes, "_write", lambda p, data: (seen.append((p.with_name(p.name + ".lock")).exists()),
                                                             real_write(p, data)))
    outcomes.record_outcome("a1", followed=True, result="good", path=path, history_path=history)
    outcomes.record_outcome("b2", followed=False, result="bad", path=path, history_path=history)
    assert seen == [True, True]
    assert set(outcomes.load_outcomes(path)) == {"a1", "b2"}
    assert not (tmp_path / "outcomes.json.lock").exists()


def test_61_a_held_lock_makes_the_second_writer_wait_and_reread(tmp_path, monkeypatch):
    import threading
    import time as clock
    from core.memory import outcomes
    monkeypatch.setattr(outcomes, "_decisions_strict", lambda path: [{"session_id": "a1"}, {"session_id": "b2"}])
    path = tmp_path / "outcomes.json"
    lock_path = tmp_path / "outcomes.json.lock"
    held = outcomes._acquire_lock(lock_path)
    worker = threading.Thread(target=lambda: outcomes.record_outcome("b2", followed=True, result="good", path=path,
                                                                     history_path=tmp_path / "h.json"))
    worker.start()
    clock.sleep(0.2)
    path.write_text(json.dumps({"a1": {"followed": True, "result": "good"}}), encoding="utf-8")  # the other program
    outcomes._release_lock(held, lock_path)
    worker.join(5)
    assert set(outcomes.load_outcomes(path)) == {"a1", "b2"}


# ---- 50: only "not found" counts as no scheduled jobs -------------------------------------------------------------

def test_50_a_failed_listing_is_not_no_jobs():
    from core import scheduled_jobs
    assert "SilentlyContinue" not in scheduled_jobs._SCRIPT.split("Get-ScheduledTaskInfo")[0]
    assert "exit 3" in scheduled_jobs._SCRIPT

    def failed(*args, **kwargs):
        return type("Done", (), {"returncode": 3, "stdout": "", "stderr": ""})()

    status, summary = scheduled_jobs.scheduled_jobs_check(failed, windows=True)
    assert status == "DEGRADED" and "could not be read" in summary


# ---- 55: one rule for a voter's model -----------------------------------------------------------------------------

class _Config:
    def __init__(self, node_overrides=None, agent_model_overrides=None):
        self.node_overrides = node_overrides or {}
        self.agent_model_overrides = agent_model_overrides or {}


def test_55_the_node_setting_wins_then_the_model_setting_then_the_default():
    from config.nodes import DEFAULT_NODES, configured_nodes, voter_model
    both = _Config({RATIONALIS: {"model": "node-model"}}, {RATIONALIS: "agent-model"})
    only_agent = _Config({RATIONALIS: {"temperature": 0.2}}, {RATIONALIS: "agent-model"})
    assert voter_model(both, RATIONALIS) == "node-model"
    assert voter_model(only_agent, RATIONALIS) == "agent-model"
    assert voter_model(_Config(), RATIONALIS, "fallback") == "fallback"
    assert configured_nodes(only_agent)[RATIONALIS].model == "agent-model"
    assert configured_nodes(only_agent)[RATIONALIS].temperature == 0.2
    assert configured_nodes(_Config())[BELLATOR].model == DEFAULT_NODES[BELLATOR].model


def test_55_the_phone_voter_check_and_the_memory_map_follow_the_vote():
    from integrations.mcp.voter_check import voter_models
    from integrations.msty.api import required_model_map
    from config.nodes import configured_nodes
    config = _Config({AETERNUM: {"model": "node-model"}}, {AETERNUM: "agent-model"})
    config.base_model = ""
    assert voter_models(config, ["node-model", "agent-model"])[AETERNUM] == "node-model"
    assert required_model_map(configured_nodes(config), config)[AETERNUM] == "node-model"


# ---- 66: the countdown takes the limit of the request now waiting ------------------------------------------------

def test_66_a_local_backup_after_an_online_route_gets_its_own_limit(monkeypatch):
    from tests.helpers.gui_harness import make_gui_state
    from ui import flet_app as gui
    from ui.components import activity_clock as ac
    state = make_gui_state("eva")
    state.deliberation_clocks = {BELLATOR: ac.Clock(10.0, 180.0)}  # started on the 3-minute online route
    monkeypatch.setattr(gui.time, "monotonic", lambda: 200.0)
    gui._clock_progress(state, BELLATOR, "WAITING", 1500.0)  # the local backup reports its 25 minutes
    assert state.deliberation_clocks[BELLATOR] == ac.Clock(200.0, 1500.0)
    gui._clock_progress(state, BELLATOR, "WAITING")  # nothing reported: the clock keeps its limit
    assert state.deliberation_clocks[BELLATOR] == ac.Clock(200.0, 1500.0)


def test_66_each_request_reports_its_limit_to_the_control():
    from core.llm.generation import GenerationControl
    seen = []
    control = GenerationControl(on_progress=seen.append, timeout=1500.0)
    control.progress("WAITING", limit=180.0)
    assert control.request_limit == 180.0
    control.progress("GENERATING")
    assert control.request_limit == 180.0 and seen == ["WAITING", "GENERATING"]


def test_66_an_online_call_reports_its_route_limit():
    from core.llm import online
    from core.llm.generation import GenerationControl
    control = GenerationControl(timeout=1500.0)
    route = SimpleRoute()

    def post(url, headers, body, timeout):
        raise RuntimeError("no network in tests")

    try:
        online.complete(route, "system", "prompt", timeout=123.0, control=control, post=post)
    except Exception:
        pass
    assert control.request_limit == 123.0


class SimpleRoute:
    """An API route (not a command-line tool) for test_66; the call itself fails before any network use."""
    provider = type("Provider", (), {"subscription": False, "name": "example"})()
    model = "example-model"
