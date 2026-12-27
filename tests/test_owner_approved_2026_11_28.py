"""9.23.0: the five proposals of the 2026-11-26 review the owner approved on 2026-11-28, and two minor fixes.

No model server, no window: synthetic votes and stubbed stores only.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import threading

import pytest

from config.names import BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from config.runtime import RuntimeConfig
from core.models import FinalVerdict, VoteValue
from core.voting.classifier import classify_proposal, classify_with_fallback
from core.voting.engine import ConsensusEngine
from core.voting.evidence import audit_evidence
from core.voting.rules import ConsensusRules

RULES = ConsensusRules()


def _classify(text):
    return classify_proposal(text, taxonomy=RULES.proposal_taxonomy,
                             confidence_threshold=RULES.classification_confidence_threshold)


# ---- 1: every everyday question gets a topic, and an unknown one falls back to "analysis" ------------

EVERYDAY = {
    "¿Me compro una impresora?": "finance",
    "¿Vendo el coche este año?": "finance",
    "¿Merece la pena importar café de Colombia?": "economics",
    "¿Cambio de proveedor de internet?": "operations",
    "¿Compro una tableta o un portátil nuevo?": "finance",
    "Is it worth upgrading the graphics card?": "operations",
    "Will China invade Taiwan before 2030?": "geopolitics",
}


@pytest.mark.parametrize("question, topic", EVERYDAY.items())
def test_everyday_questions_that_failed_on_27_november_now_classify(question, topic):
    result = _classify(question)
    assert result.ok, result.failure_reason
    assert result.classification.primary_class == topic


def test_a_whole_word_stem_does_not_match_a_longer_word():
    # "compro$" is the verb form only: "comprobar" (to check) is not a purchase.
    result = _classify("¿Debo comprobar el informe?")
    assert result.ok and "finance" not in result.classification.proposal_classes


def test_an_unknown_topic_falls_back_to_the_general_one():
    result = classify_with_fallback("xyzzy plugh frobnicate", taxonomy=RULES.proposal_taxonomy,
                                    confidence_threshold=RULES.classification_confidence_threshold)
    assert result.ok
    assert result.classification.proposal_classes == ("analysis",)
    payload = result.classification.to_dict()
    assert payload["fallback"] == "analysis" and payload["fallback_reason"] == "no_taxonomy_class_matched"


def test_an_empty_proposal_or_a_broken_taxonomy_still_fails():
    assert not classify_with_fallback("   ", taxonomy=RULES.proposal_taxonomy, confidence_threshold=0.6).ok
    assert not classify_with_fallback("xyzzy", taxonomy=["analysis", "unknown_class"], confidence_threshold=0.6).ok
    assert not classify_with_fallback("xyzzy", taxonomy=["finance"], confidence_threshold=0.6).ok


def _votes():
    from core.models import Vote
    return {role: Vote(role, DEFAULT_NODES[role].role, VoteValue.APPROVE, .95, "Synthetic decision", evidence_quality=.8)
            for role in (RATIONALIS, "AETERNUM", BELLATOR)}


def test_an_unknown_topic_no_longer_blocks_a_clean_majority_or_reruns():
    engine = ConsensusEngine(ConsensusRules(), "military")
    result = engine.calculate_result("xyzzy plugh frobnicate", _votes(), "fallback-test")
    assert result.verdict == FinalVerdict.APPROVE
    assert "classification_fallback:no_taxonomy_class_matched" in result.review_triggers
    assert result.proposal_classification["fallback"] == "analysis"
    assert engine.rerun_check("xyzzy plugh frobnicate")(_votes())  # settled: no rerun for an unknown topic


def test_a_proposal_that_cannot_be_classified_stops_before_any_voter_is_asked(monkeypatch):
    from core import tribunal as tribunal_module
    monkeypatch.setattr(tribunal_module, "build_context_packet", lambda query: {})
    monkeypatch.setattr(tribunal_module, "log_event", lambda *a, **kw: None)
    rules = ConsensusRules(proposal_taxonomy=["analysis", "unknown_class"])
    tribunal = tribunal_module.Tribunal(DEFAULT_NODES, runtime=object(), rules=rules)
    monkeypatch.setattr(tribunal.orchestrator, "cast_votes", lambda *a, **kw: pytest.fail("a voter was asked"))
    monkeypatch.setattr(tribunal_module, "record_result", lambda result: pytest.fail("nothing to save"))
    result = tribunal.deliberate("Should I buy a printer?")
    assert result.verdict == FinalVerdict.NO_CONSENSUS
    assert result.terminal_branch == "classification_failure"
    assert result.votes == {}


# ---- 2: a save error keeps the finished verdict ---------------------------------------------------------

def test_a_save_error_keeps_the_verdict_and_says_it_was_not_saved(monkeypatch):
    from core import tribunal as tribunal_module
    from tests.test_shared_deliberation import DiscussionRuntime

    def locked(result):
        raise PermissionError("history file is locked")
    monkeypatch.setattr(tribunal_module, "build_context_packet", lambda query: {})
    monkeypatch.setattr(tribunal_module, "record_result", locked)
    monkeypatch.setattr(tribunal_module, "log_decision_trace", lambda result: None)
    monkeypatch.setattr(tribunal_module, "upsert_session_record", lambda record: None)
    events = []
    monkeypatch.setattr(tribunal_module, "log_event", lambda name, payload, **kw: events.append(name))

    result = tribunal_module.Tribunal(DEFAULT_NODES, DiscussionRuntime()).deliberate("Analyze a prototype")
    assert result.deliberation_complete
    assert "verdict_not_saved:history" in result.review_triggers
    assert "verdict_not_saved:decision_log" not in result.review_triggers
    assert result.reason.endswith("Not saved to history (PermissionError).")
    assert "verdict_not_saved" in events and "verdict" in events


# ---- 3: an online voter gets one correction on the same route ------------------------------------------

GOOD = ("VOTE: APPROVE\nCONFIDENCE: 0.90\nEVIDENCE_QUALITY: 0.80\nCRITICAL_RISK: false\n"
        "RATIONALE: Reviewed.\nRISKS: none\nCONDITIONS: none")


@pytest.fixture
def online_route(monkeypatch):
    from core.llm import online
    from integrations.msty import runtime as runtime_module
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    monkeypatch.delenv("CONSENSUS_ONLINE_TOKEN_BUDGET", raising=False)
    runtime = runtime_module.MstyRuntime(RuntimeConfig(base_model="base"))
    route = online.parse_route(BELLATOR, "deepseek:deepseek-chat")
    session = runtime.session_registry.get_or_create(BELLATOR)
    return online, runtime, route, session


def _context():
    return {"session_id": "online-correction-test", "require_real_model": True, "system_prompt": "Synthetic"}


def test_a_malformed_online_answer_is_corrected_on_the_same_model(monkeypatch, online_route):
    online, runtime, route, session = online_route
    prompts = []

    def complete(route, system, prompt, **kwargs):
        prompts.append(prompt)
        return online.OnlineResult("I think it is fine." if len(prompts) == 1 else GOOD, 100, 20)
    monkeypatch.setattr(online, "complete", complete)

    text, execution = runtime._generate_online_response(route, session, "Synthetic prompt", _context(), "base")
    assert text == GOOD and len(prompts) == 2
    assert "YOUR PREVIOUS ANSWER WAS REJECTED" in prompts[1] and "missing vote result" in prompts[1]
    assert [attempt["status"] for attempt in execution["model_attempts"]] == ["failed", "completed"]
    assert execution["model_attempts"][1]["correction"] is True
    assert runtime._online_tokens["online-correction-test"] == 240  # both calls count against the budget


def test_a_second_malformed_online_answer_moves_on(monkeypatch, online_route):
    online, runtime, route, session = online_route
    calls = []
    monkeypatch.setattr(online, "complete", lambda *a, **kw: calls.append(1) or online.OnlineResult("still no format", 10, 5))
    with pytest.raises(ValueError, match="Invalid deliberation response"):
        runtime._generate_online_response(route, session, "Synthetic prompt", _context(), "base")
    assert len(calls) == 2


def test_the_correction_respects_the_online_token_budget(monkeypatch, online_route):
    online, runtime, route, session = online_route
    monkeypatch.setenv("CONSENSUS_ONLINE_TOKEN_BUDGET", "20000")
    calls = []
    monkeypatch.setattr(online, "complete", lambda *a, **kw: calls.append(1) or online.OnlineResult("no format", 19990, 20))
    with pytest.raises(online.OnlineModelError, match="used up"):
        runtime._generate_online_response(route, session, "Synthetic prompt", _context(), "base")
    assert len(calls) == 1


# ---- 4: current news has a maximum age ------------------------------------------------------------------

def test_news_max_age_defaults_to_14_days_and_can_be_changed(monkeypatch):
    from core.data_sources import source_config
    monkeypatch.setenv("CONSENSUS_DATA_ENV_FILE", "")
    monkeypatch.delenv("CONSENSUS_NEWS_MAX_AGE_DAYS", raising=False)
    assert source_config.news_max_age_days() == 14.0
    monkeypatch.setenv("CONSENSUS_NEWS_MAX_AGE_DAYS", "3")
    assert source_config.news_max_age_days() == 3.0
    for bad in ("soon", "-1", "0", "nan"):
        monkeypatch.setenv("CONSENSUS_NEWS_MAX_AGE_DAYS", bad)
        assert source_config.news_max_age_days() == 14.0


def test_dated_news_carries_its_maximum_age_and_old_news_is_stale(monkeypatch, tmp_path):
    from core.data_sources.rss_backbone import RssIntelligenceBackbone
    from core.data_sources.rss_store import RssIntelligenceStore
    monkeypatch.setenv("CONSENSUS_DATA_ENV_FILE", "")
    monkeypatch.delenv("CONSENSUS_NEWS_MAX_AGE_DAYS", raising=False)
    store = RssIntelligenceStore(tmp_path / "intelligence.db")
    feed = {"source_id": "bbc", "name": "BBC World", "tier": 2, "enabled": True, "taxonomy_tags": ["GEOPOLITICS"]}
    RssIntelligenceBackbone({"feeds": [feed]}, store=store)  # registers the source
    old = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
    fresh = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    store.upsert_items("bbc", [
        {"guid": "old", "title": "Alliance talks stall", "url": "https://example.test/old", "excerpt": "Alliance talks stall again.", "published_at": old},
        {"guid": "new", "title": "Alliance talks resume", "url": "https://example.test/new", "excerpt": "Alliance talks resume today.", "published_at": fresh},
        {"guid": "undated", "title": "Alliance notes", "url": "https://example.test/undated", "excerpt": "Alliance notes."},
    ], ["GEOPOLITICS"])
    items = {item["url"]: item for item in store.search("alliance")}
    assert items["https://example.test/old"]["max_age_days"] == 14.0
    # 10.20.0 (proposal 42 of the 5 Dec review, owner's yes, 7 Dec): undated news has the maximum age too.
    assert items["https://example.test/undated"]["max_age_days"] == 14.0

    from core.voting.evidence import supplied_passages
    passages = supplied_passages("Proposal", {"news": {"items": list(items.values())}})

    def freshness(url, quote):
        argument = {"claim": "c", "evidence": [{"source": url, "quote": quote}]}
        return audit_evidence(argument, {"evidence_passages": passages})[0]["freshness"]
    assert freshness("https://example.test/old", "Alliance talks stall") == "stale"
    assert freshness("https://example.test/new", "Alliance talks resume") == "current"
    assert freshness("https://example.test/undated", "Alliance notes") == "unknown"  # cannot support an approval


# ---- 5: a quote from a source with no supplied passage is refused ----------------------------------------

def test_a_quote_for_a_source_without_a_passage_is_refused():
    from tests.test_traceable_arguments_and_review import parsed, raw_vote
    context = {"memory": {"items": [{"decision_id": "decision-42", "summary": "An earlier decision"}]},
               "evidence_passages": [{"source": "proposal", "text": "Review a prototype.", "kind": "assertion"}]}
    raw = raw_vote().replace('"source": "proposal", "detail": "Supplied proposal assertions require verification."',
                             '"source": "decision-42", "detail": "It worked before.", "quote": "worked perfectly last year"')
    assert '"decision-42"' in raw
    vote = parsed(raw, context)
    assert vote.vote == VoteValue.ABSTAIN
    assert any("no passage from that source was supplied" in error for error in vote.validation_errors)


# ---- minor fixes from the 2026-11-28 review ------------------------------------------------------------

def test_the_voter_check_waits_for_a_window_or_command_line_vote(monkeypatch, capsys):
    from core import vote_lock
    from integrations.mcp import tribunal_job, voter_check
    monkeypatch.setattr(tribunal_job, "deliberation_running", lambda: False)
    monkeypatch.setattr(tribunal_job, "_free_local_ai", lambda: pytest.fail("models unloaded during a vote"))
    monkeypatch.setattr(voter_check, "check", lambda **kw: pytest.fail("voters checked during a vote"))
    with vote_lock.hold("test"):
        assert voter_check.main([]) == 2
    assert "A vote is running" in capsys.readouterr().out


def test_simultaneous_ticket_writes_leave_one_whole_record(tmp_path):
    from integrations.mcp import tribunal_job
    path = tmp_path / "abc123.json"
    errors = []

    def write(index):
        try:
            tribunal_job._write(path, {"writer": index, "padding": "x" * 20000})
        except OSError as error:  # Windows may refuse a rename onto a file being replaced; never a mixed file
            errors.append(error)
    threads = [threading.Thread(target=write, args=(index,)) for index in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["writer"] in range(8) and len(errors) < 8
    assert list(Path(tmp_path).glob("*.tmp")) == []
