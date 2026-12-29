"""10.49.5: two small fixes and three faults from the evening review of 29 Dec 2026, and approved proposal 125 (a).
Every example is made up; no model is called, nothing is fetched and no window opens."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from core import logging as consensus_logging
from core.data_sources.rss_store import MAX_SEARCH_WORDS, RssIntelligenceStore, search_words
from core.verdict_save import save_verdict_safely
from core.voting.decision_points import _numbers, _units
from core.voting.evidence import audit_evidence, supplied_passages
from tests.test_noos_multi_threshold_bindings import points


# ---- a minus sign before a currency sign --------------------------------------------------------------------------

@pytest.mark.parametrize("written, numbers", [
    ("above -$5", ("-5",)),
    ("above \u2212$5", ("-5",)),
    ("above -€.5", ("-0.5",)),
    ("above -$5 million", ("-5",)),
    ("above -£ 5", ("-5",)),
    ("above $5", ("5",)),
    ("between $5-$10", ("5", "10")),
])
def test_a_minus_sign_before_a_currency_counts(written, numbers):
    assert _numbers(written) == numbers


def test_the_currency_stays_the_unit_of_a_negative_amount():
    assert _units("above -$5") == _units("above $5")
    assert _units("above -$5 million") == _units("above $5 million")


def test_opposite_amounts_are_for_the_owner_and_shown_as_written():
    low, high = "Keep the account balance above -$5", "Keep the account balance above $5"
    answer = points(low, high, low)
    assert not answer["settled"] and "Voters differ" in answer["decide"][0]
    assert "above -$5" in answer["decide"][0] and "above $5" in answer["decide"][0]


def test_the_same_negative_amount_is_settled_as_written():
    same = "Keep the account balance above -$5"
    answer = points(same, same, same)
    assert not answer["decide"] and len(answer["settled"]) == 1 and "above -$5" in answer["settled"][0]


# ---- a decision record that could not be written ------------------------------------------------------------------

def _result():
    return SimpleNamespace(
        session_id="s1", votes={}, proposal_classification="analysis", verdict=SimpleNamespace(value="APPROVE"),
        confidence=0.9, terminal_branch="", review_triggers=[], reason="Agreed.", deliberation_transcript=[],
        deliberation_complete=True, simulation=False, context_left_out={}, next_steps=[])


@pytest.fixture
def unwritable_log(tmp_path, monkeypatch):
    path = tmp_path / "system.log"
    path.mkdir()  # a folder in the log's place: it can never be opened for writing, on Windows or Linux
    monkeypatch.setattr(consensus_logging, "SYSTEM_LOG_PATH", path)
    monkeypatch.setattr("core.voting.decision_points.decision_points", lambda result: {})
    monkeypatch.setattr("core.voting.follow_up.unresolved_next_steps", lambda result: [])


def test_an_ordinary_log_line_that_cannot_be_written_is_silent(unwritable_log):
    consensus_logging.log_event("anything", {"a": 1})


def test_an_ordinary_log_line_is_silent_when_the_folder_cannot_be_made(tmp_path, monkeypatch):
    (tmp_path / "file").write_text("x", encoding="utf-8")
    monkeypatch.setattr(consensus_logging, "SYSTEM_LOG_PATH", tmp_path / "file" / "system.log")
    consensus_logging.log_event("anything")


def test_a_decision_record_that_cannot_be_written_is_reported(unwritable_log):
    with pytest.raises(OSError):
        consensus_logging.log_decision_trace(_result())
    result = _result()
    failed = save_verdict_safely(result, (("decision log", consensus_logging.log_decision_trace),))
    assert failed == ["decision log"] and result.verdict.value == "APPROVE"
    assert "Not saved to decision log" in result.reason
    assert result.review_triggers == ["verdict_not_saved:decision_log"]


# ---- the news store -----------------------------------------------------------------------------------------------

def _feed(source_id, **values):
    return {"source_id": source_id, "name": source_id.title(), "tier": 1, "url": f"https://{source_id}.example.test/feed",
            "enabled": True, "taxonomy_tags": ["ENERGY"], **values}


def _item(guid, title, url, excerpt="Details follow."):
    return {"guid": guid, "title": title, "url": url, "excerpt": excerpt, "published_at": "2026-12-20T08:00:00+00:00"}


@pytest.fixture
def store(tmp_path):
    store = RssIntelligenceStore(tmp_path / "intelligence.db")
    store.sync_sources([_feed("alpha"), _feed("beta")])
    return store


def test_two_feeds_may_use_the_same_id(store):
    store.upsert_items("alpha", [_item("123", "Harbour reopens", "https://alpha.example.test/1")], [])
    second = store.upsert_items("beta", [_item("123", "Harbour dredging", "https://beta.example.test/9")], [])
    assert second == {"inserted": 1, "deduplicated": 0}
    found = {item["source"]: (item["title"], item["url"]) for item in store.search("harbour")}
    assert found == {"Alpha": ("Harbour reopens", "https://alpha.example.test/1"),
                     "Beta": ("Harbour dredging", "https://beta.example.test/9")}


def test_two_feeds_with_the_same_id_and_no_address_are_both_found(store):
    store.upsert_items("alpha", [_item("123", "Harbour reopens", "")], [])
    store.upsert_items("beta", [_item("123", "Harbour dredging", "")], [])
    assert {item["title"] for item in store.search("harbour")} == {"Harbour reopens", "Harbour dredging"}


def test_a_correction_in_the_same_feed_still_replaces_the_old_text(store):
    store.upsert_items("alpha", [_item("123", "Harbour closes", "https://alpha.example.test/1")], [])
    store.upsert_items("alpha", [_item("123", "Harbour stays open", "https://alpha.example.test/1b")], [])
    assert [item["title"] for item in store.search("harbour")] == ["Harbour stays open"]


def test_the_same_address_in_two_feeds_is_still_one_item(store):
    store.upsert_items("alpha", [_item("1", "Harbour reopens", "https://alpha.example.test/1")], [])
    store.upsert_items("beta", [_item("2", "Harbour reopens", "https://alpha.example.test/1")], [])
    assert len(store.search("harbour")) == 1


@pytest.mark.parametrize("query", ["harbour", ""])
@pytest.mark.parametrize("withdrawn", [{"enabled": False}, {"quarantined": True}])
def test_news_from_a_withdrawn_feed_is_not_returned_but_kept(store, query, withdrawn):
    store.upsert_items("alpha", [_item("1", "Harbour reopens", "https://alpha.example.test/1")], [])
    assert len(store.search(query)) == 1
    store.sync_sources([_feed("alpha", **withdrawn)])
    assert store.search(query) == []
    store.sync_sources([_feed("alpha")])
    assert len(store.search(query)) == 1


def test_the_subject_of_a_long_question_is_searched(store):
    store.upsert_items("alpha", [_item("1", "New rules for ferry operators in Norway", "https://alpha.example.test/1")], [])
    question = ("Could the tribunal please review this proposal for our team today and tell us what it would mean "
                "concerning Norway ferry rules?")
    assert len(store.search(question)) == 1


@pytest.mark.parametrize("word", ["inundación", "inundacio\u0301n", "INUNDACIÓN", "inundacion"])
def test_words_with_accents_are_found(store, word):
    store.upsert_items("alpha", [_item("1", "Inundación en el valle", "https://alpha.example.test/1")], [])
    assert len(store.search(f"¿Qué hacemos con la {word}?")) == 1


def test_search_words_leaves_out_common_words_and_repeats():
    assert search_words("Should the ferry and the Ferry stop in Oslo?") == ["ferry", "stop", "Oslo"]
    assert len(search_words(" ".join(f"word{number}" for number in range(90)))) == MAX_SEARCH_WORDS


def test_a_question_of_only_common_words_does_not_fail(store):
    store.upsert_items("alpha", [_item("1", "Harbour reopens", "https://alpha.example.test/1")], [])
    assert search_words("Should we do this now?") == ["Should", "we", "do", "this", "now"]
    assert store.search("Should we do this now?") == []
    assert len(store.search("?!")) == 1  # no word at all: the freshest news, as before


# ---- proposal 125 (a): a cached RSS item is news ------------------------------------------------------------------

URL = "https://news.example.test/ferry"
NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)


def _cached(published="2026-12-18T12:00:00+00:00", source="rss"):
    return {"item_id": "r1", "source": source, "source_type": "public_news_feed", "title": "Ferry strike ends in Oslo",
            "summary": "Crews return on Monday.", "url": URL, "published_at": published,
            "fetched_at": "2026-12-19T08:00:00+00:00"}


def _audit(item, **evidence):
    context = {"aeternum_context_packet": {"real_data_layer": {"items": [item]}}}
    context["evidence_passages"] = supplied_passages("Q", context)
    return audit_evidence({"evidence": [{"source": URL, **evidence}]}, context, NOW)[0]


def test_125_a_cached_rss_item_needs_a_quote():
    assert _audit(_cached())["anchor"] == "missing_quote"


@pytest.mark.parametrize("quote", ["Ferry strike ends", "Crews return on Monday."])
def test_125_a_quote_from_its_title_or_summary_passes(quote):
    audit = _audit(_cached(), quote=quote)
    assert audit["anchor"] == "matched" and audit["freshness"] == "current"


@pytest.mark.parametrize("published, freshness", [("2026-11-01T12:00:00+00:00", "stale"), ("", "unknown")])
def test_125_its_age_is_checked(published, freshness):
    assert _audit(_cached(published), quote="Ferry strike ends")["freshness"] == freshness


def test_125_search_results_are_unchanged():
    assert [r["source"] for r in supplied_passages("Q", {"items": [_cached(source="search")]})] == ["proposal"]
