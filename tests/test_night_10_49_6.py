"""10.49.6: one small fix and six faults from the reviews and the night vote of 30 Dec 2026.
Every example is made up; no model is called, nothing is fetched and no window opens."""
from __future__ import annotations

import asyncio
import itertools
import json
from datetime import datetime, timezone

import pytest

from config.nodes import DEFAULT_NODES
from core.data_sources.registry import DataSourceRegistry
from core.data_sources.rss_store import RssIntelligenceStore
from core.prompting import fit
from core.prompting.assembler import IN_EVIDENCE_PASSAGES, assemble_monolith_prompt
from core.voting.arguments import evidence_source_ids
from core.voting.decision_points import _groups, _wording
from core.voting.evidence import audit_evidence, passage_start, supplied_passages
from core.voting.orchestrator import carry_earlier_sources, supplied_by_source
from core.voting.relevance import key_words
from integrations.msty import api
from tests.test_noos_multi_threshold_bindings import points

BELLATOR = "BELLATOR"


# ---- conditions are grouped by what they share most ----------------------------------------------------------------

CAPACITY = "Confirm that the team has the capacity for monthly checks and updates"
SECURITY_A = "Confirm that the current laptops and router still receive security updates"
SECURITY_B = "Confirm that all current machines can receive security updates from their makers"


def _grouped(texts):
    conditions = [(f"V{at}", text, key_words(text), ()) for at, text in enumerate(texts)]
    return {frozenset(member[1] for member in group) for group in _groups(conditions)}


@pytest.mark.parametrize("order", list(itertools.permutations((CAPACITY, SECURITY_A, SECURITY_B))))
def test_the_two_security_conditions_go_together_in_every_order(order):
    assert _grouped(order) == {frozenset({SECURITY_A, SECURITY_B}), frozenset({CAPACITY})}


def test_the_list_names_the_voters_that_agree():
    answer = points(CAPACITY, SECURITY_A, SECURITY_B)
    [alone] = [line for line in answer["decide"] if CAPACITY in line]
    [pair] = [line for line in answer["decide"] if SECURITY_A in line]
    assert SECURITY_B in pair and CAPACITY not in pair and SECURITY_A not in alone


@pytest.mark.parametrize("order", list(itertools.permutations((
    "Confirm the roof update", "Confirm the menu update", "Confirm the parking update"))))
def test_asking_words_do_not_make_unrelated_conditions_one(order):
    assert len(_grouped(order)) == 3


@pytest.mark.parametrize("texts", [
    ("Confirm the budget", "Confirm the budget"),
    ("Confirm the budget with finance", "Confirm the budget"),
    ("Confirm and verify", "Confirm and verify"),
    ("Encrypt every backup", "Ensure backups are encrypted"),
])
def test_conditions_about_the_same_thing_still_meet(texts):
    assert len({_wording(text) for text in texts}) >= 1 and len(_grouped(texts)) == 1


def test_a_voters_own_conditions_are_never_merged():
    text = "Encrypt every nightly backup"
    conditions = [("A", text, key_words(text), ()), ("A", text + " twice", key_words(text), ()),
                  ("B", text, key_words(text), ())]
    groups = _groups(conditions)
    assert len(groups) == 2 and all(len({m[0] for m in group}) == len(group) for group in groups)


# ---- a name whose passages were trimmed still needs a quote ---------------------------------------------------------

LABEL = "S2 Example Archive"
ADDRESS = "https://archive.example.test/bridge"
WORDS = "The bridge was closed for repairs after the inspection found cracks."


def _archive(matches):
    return {"memory_context": {"external_reference_context": {"source": LABEL, "query": "Q", "matches": matches}}}


def _rounds(name, first, second):
    first["evidence_passages"] = supplied_passages("Q", first)
    given = supplied_by_source(first)
    second["evidence_passages"] = supplied_passages("Q", second)
    second["evidence_source_ids"] = evidence_source_ids(second)
    assert name in second["evidence_source_ids"]
    return second, carry_earlier_sources(second, given)


def _anchor(name, context, quote=None):
    entry = {"source": name, "detail": "It says so."}
    if quote:
        entry["quote"] = quote
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)
    return audit_evidence({"evidence": [entry]}, context, now)[0]["anchor"]


def test_an_empty_collection_still_needs_a_quote():
    context, kept = _rounds(LABEL, _archive([{"source_url": ADDRESS, "excerpt": WORDS}]), _archive([]))
    assert LABEL not in kept and ADDRESS in kept  # the name never left the prompt
    assert _anchor(LABEL, context) == "missing_quote"
    assert _anchor(LABEL, context, "closed for repairs") == "matched"
    assert _anchor(LABEL, context, "open for traffic") == "mismatch"
    assert WORDS.startswith(passage_start(LABEL, context))  # the correction shows where the passage starts
    assert passage_start(LABEL, context)


def test_a_publisher_with_one_article_left_can_be_quoted_from_the_trimmed_one():
    def news(*items):
        return {"bellator_context_packet": {"rss_intelligence": {"items": list(items)}}}
    one = {"source": "Example Wire", "url": "https://wire.example.test/1", "title": "Port opens",
           "excerpt": "The port opened its second quay.", "published_at": "2026-12-30T00:00:00+00:00", "max_age_days": 14.0}
    two = {**one, "url": "https://wire.example.test/2", "title": "Rail strike", "excerpt": "Rail staff stopped work."}
    context, _ = _rounds("Example Wire", news(one, two), news(one))
    assert _anchor("Example Wire", context) == "missing_quote"
    assert _anchor("Example Wire", context, "opened its second quay") == "matched"
    assert _anchor("Example Wire", context, "Rail staff stopped work") == "matched"


def test_a_name_that_never_had_a_passage_needs_no_quote():
    context, _ = _rounds(LABEL, _archive([]), _archive([]))
    assert _anchor(LABEL, context) == "not_quoted"
    assert "earlier_round_sources" not in context


# ---- the prompt prints each thing once, and health reports go before news -------------------------------------------

QUESTION = "Should the harbour office replace its two oldest cranes before the summer season starts next June?"


def _news(count, chars=500):
    return [{"title": f"Harbour cranes report {n}", "source": f"Example Wire {n}", "url": f"https://wire.example.test/{n}",
             "published_at": "2026-12-30T00:00:00+00:00", "max_age_days": 14.0,
             "excerpt": f"EXCERPT{n:02d} harbour cranes " + "x" * chars} for n in range(count)]


def _context(count=3, health=300):
    items = _news(count)
    return {
        "system_prompt": "SYSTEMPROMPTMARK " + "s" * 200,
        "memory_context": {"query": QUESTION, "summary": "None.", "items": [],
                           "external_reference_context": {"source": LABEL, "query": QUESTION, "matches": [
                               {"source_url": ADDRESS, "title": "Bridge", "excerpt": WORDS}]}},
        "bellator_context_packet": {
            "query_hint": QUESTION[:220], "sources": {"feed": "h" * health}, "operator_note": "feed:DISABLED",
            "rss_intelligence": {"query": QUESTION, "item_count": count, "items": items,
                                 "citations": [{key: item[key] for key in ("title", "source", "url")} for item in items]}},
        "deliberation": {},
    }


def _render(context):
    context["evidence_passages"] = supplied_passages(QUESTION, context)
    context["evidence_source_ids"] = evidence_source_ids(context)
    return assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], QUESTION, context)


def test_each_excerpt_is_printed_once_and_the_question_twice():
    context = _context()
    before = evidence_source_ids(context)
    prompt = _render(context)
    assert [prompt.count(f"EXCERPT{n:02d}") for n in range(3)] == [1, 1, 1]
    assert prompt.count(WORDS) == 1 and prompt.count(QUESTION) == 2
    assert "SYSTEMPROMPTMARK" not in prompt and '"citations"' not in prompt and '"query_hint"' not in prompt
    # The context itself stays complete: the runtime and the quote checks read it.
    assert context["system_prompt"].startswith("SYSTEMPROMPTMARK") and context["evidence_source_ids"] == before
    news = context["bellator_context_packet"]["rss_intelligence"]
    assert news["query"] == QUESTION and len(news["citations"]) == 3 and news["items"][0]["excerpt"].startswith("EXCERPT00")
    assert _anchor("https://wire.example.test/1", context, "EXCERPT01 harbour cranes") == "matched"
    assert _anchor("https://wire.example.test/1", context, "Harbour cranes report 1") == "matched"


def test_an_excerpt_that_differs_from_its_passage_is_still_printed():
    context = _context(1)
    context["evidence_passages"] = [{"source": "https://wire.example.test/0", "text": "EXCERPT00 harbour", "kind": "reference"}]
    prompt = assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], QUESTION, context)
    assert prompt.count("EXCERPT00") == 2


def test_the_same_text_from_another_source_is_still_printed():
    context = _context(1)
    context["evidence_passages"] = [{"source": "https://other.example.test/", "text": _news(1)[0]["excerpt"], "kind": "reference"}]
    assert IN_EVIDENCE_PASSAGES not in assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], QUESTION, context)


def test_health_reports_go_before_any_news(monkeypatch):
    context = _context(4, health=3_000)
    full = len(_render(_context(4, health=3_000)))
    monkeypatch.setattr(fit, "char_budget", lambda *a: full - 2_000)
    prompt, trimmed = fit.fit_prompt(_render, context, 900)
    assert trimmed == ["bellator_context_packet.sources"] and len(prompt) <= full - 2_000
    assert len(context["bellator_context_packet"]["rss_intelligence"]["items"]) == 4
    assert len(context["memory_context"]["external_reference_context"]["matches"]) == 1


def test_the_news_count_follows_the_items_left(monkeypatch):
    context = _context(6)
    full = len(_render(_context(6)))
    monkeypatch.setattr(fit, "char_budget", lambda *a: full - 2_500)
    fit.fit_prompt(_render, context, 900)
    news = context["bellator_context_packet"]["rss_intelligence"]
    assert 0 < len(news["items"]) < 6 and news["item_count"] == len(news["items"])
    assert json.dumps(news["item_count"]) == str(len(news["items"]))


# ---- the news store: a switched-off feed's article, a corrected address ----------------------------------------------

def _feed(name, enabled=True, quarantined=False):
    return {"source_id": name, "name": name.title(), "tier": 2, "enabled": enabled, "quarantined": quarantined,
            "taxonomy_tags": ["ENERGY"]}


def _entry(guid="1", url="https://example.test/a", title="Harbour opens", excerpt="The harbour opened."):
    return {"guid": guid, "url": url, "title": title, "excerpt": excerpt, "published_at": "2026-12-30T08:00:00+00:00"}


@pytest.fixture
def store(tmp_path):
    made = RssIntelligenceStore(tmp_path / "news.db")
    made.sync_sources([_feed("alpha"), _feed("beta")])
    return made


@pytest.mark.parametrize("off", [{"enabled": False}, {"quarantined": True}])
@pytest.mark.parametrize("url", ["https://example.test/a", ""])
def test_an_article_moves_to_the_feed_that_still_publishes_it(store, off, url):
    store.upsert_items("alpha", [_entry(url=url)], ["ENERGY"])
    store.sync_sources([_feed("alpha", **off)])
    assert store.search("harbour") == []
    assert store.upsert_items("beta", [_entry(guid="b-7", url=url)], ["ENERGY"]) == {"inserted": 0, "deduplicated": 1}
    assert [item["source"] for item in store.search("harbour")] == ["Beta"]


def test_with_both_feeds_on_the_first_one_keeps_it(store):
    store.upsert_items("alpha", [_entry()], ["ENERGY"])
    store.upsert_items("beta", [_entry(guid="b-7")], ["ENERGY"])
    assert [item["source"] for item in store.search("harbour")] == ["Alpha"]


def test_a_corrected_article_has_its_new_address(store):
    store.upsert_items("alpha", [_entry()], ["ENERGY"])
    store.upsert_items("alpha", [_entry(url="https://example.test/b", excerpt="The harbour opened late.")], ["ENERGY"])
    [item] = store.search("harbour")
    assert item["url"] == "https://example.test/b" and item["excerpt"] == "The harbour opened late."
    store.upsert_items("alpha", [_entry(url="", excerpt="The harbour opened very late.")], ["ENERGY"])
    [item] = store.search("harbour")
    assert item["url"] == "https://example.test/b" and item["excerpt"] == "The harbour opened very late."


def test_the_first_version_coming_back_does_not_stop_the_poll(store):
    first = _entry()
    store.upsert_items("alpha", [first], ["ENERGY"])
    store.sync_sources([_feed("alpha", enabled=False)])
    store.upsert_items("beta", [_entry(guid="b-7")], ["ENERGY"])
    store.upsert_items("beta", [_entry(guid="b-7", url="https://example.test/b", title="Harbour late")], ["ENERGY"])
    store.sync_sources([_feed("alpha")])
    assert store.upsert_items("alpha", [first, _entry(guid="2", url="https://example.test/c", title="Harbour cranes")],
                              ["ENERGY"]) == {"inserted": 1, "deduplicated": 1}
    assert store.status()["item_count"] == 2


# ---- a switched-off data source's saved copy --------------------------------------------------------------------------

@pytest.mark.parametrize("live", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_a_switched_off_sources_saved_items_reach_nobody(monkeypatch, live, enabled):
    saved = {"items": [{"item_id": "1", "source": "gdelt", "source_type": "news", "title": "Old", "summary": "Old news"}],
             "freshness": "fresh", "fetched_at": "2026-12-30T00:00:00+00:00"}

    class Cache:
        def read(self, source_id, query, ttl):
            return saved if source_id == "gdelt" else None

        def write(self, *args):
            raise AssertionError("nothing was fetched")

    registry = DataSourceRegistry(config={"sources": {"gdelt": {"enabled": enabled}}}, cache=Cache())
    monkeypatch.setattr(registry.adapters["gdelt"], "fetch",
                        lambda query: {"source": "gdelt", "status": "CLIENT_ERROR", "items": []})
    packet = registry.collect("bellator", "harbour", live=live)
    assert packet["sources"]["gdelt"]["status"] == ("CACHE_READY" if enabled else "DISABLED")
    assert len(packet["items"]) == (1 if enabled else 0)


# ---- one stuck listener -------------------------------------------------------------------------------------------------

class _Listener:
    def __init__(self, behaviour="ok"):
        self.behaviour, self.events = behaviour, []

    async def accept(self):
        pass

    async def send_json(self, event):
        if self.behaviour == "stuck":
            await asyncio.Event().wait()
        if self.behaviour == "broken":
            raise RuntimeError("gone")
        self.events.append(event)


def test_a_stuck_listener_is_left_behind(monkeypatch):
    monkeypatch.setattr(api, "EVENT_SEND_SECONDS", 0.05)

    async def run():
        hub = api.TribunalEventHub()
        stuck, broken, healthy = _Listener("stuck"), _Listener("broken"), _Listener()
        for listener in (stuck, broken, healthy):
            await hub.connect(listener)
        await asyncio.wait_for(hub.broadcast({"type": "x"}), timeout=5)
        assert healthy.events == [{"type": "x"}] and hub.connection_count == 1
        await hub.broadcast({"type": "y"})
        assert len(healthy.events) == 2

    asyncio.run(run())
