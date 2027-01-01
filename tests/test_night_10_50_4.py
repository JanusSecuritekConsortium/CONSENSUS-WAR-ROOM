"""10.50.4: five small fixes and two faults from the evening review and the night vote of 1 Jan 2027. Every example is
made up; no model is called, nothing is fetched and no window opens."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from itertools import permutations

import pytest

from core.data_sources.rss_backbone import RssIntelligenceBackbone
from core.data_sources.rss_store import RssIntelligenceStore, canonicalize_url
from core.export.verdict import deliberation_markdown
from integrations.rss.probe import discover_feed_url, probe_feed
from tests.test_noos_multi_threshold_bindings import points


# ---- numbers written as words ------------------------------------------------------------------------------------

LOGS = "Keep the audit logs for {} days"
REGISTROS = "Conservar los registros de auditoría durante {} días"


@pytest.mark.parametrize("text,first,second", [
    (LOGS, "eighteen", "nineteen"), (LOGS, "sixty", "ninety"), (LOGS, "sixty-five", "ninety-five"),
    (REGISTROS, "sesenta", "noventa"), (REGISTROS, "veinticinco", "veintiséis"),
])
def test_different_number_words_are_not_settled(text, first, second):
    answer = points(text.format(first), text.format(second))
    assert not answer["settled"] and answer["decide"][0].startswith("Voters differ: ")


@pytest.mark.parametrize("text,first,second", [
    (LOGS, "fourteen", "14"), (LOGS, "sixty-five", "65"), (REGISTROS, "catorce", "14"), (REGISTROS, "dieciseis", "16"),
    (REGISTROS, "veintidós", "22"), ("Reach {} of the members", "eighty percent", "80%"),
])
def test_a_number_word_agrees_with_its_digits(text, first, second):
    answer = points(text.format(first), text.format(second))
    assert len(answer["settled"]) == 1 and not answer["decide"]


# ---- one broad condition between two unrelated ones --------------------------------------------------------------

BRIDGE = ("Require encrypted storage", "Require encrypted storage, daily backups", "Require daily backups")


@pytest.mark.parametrize("order", list(permutations(BRIDGE)))
def test_a_broad_condition_does_not_settle_two_unrelated_ones(order):
    answer = points(*order)
    assert not answer["settled"]
    assert all(any(text in line for line in answer["decide"]) for text in BRIDGE)


def test_three_wordings_of_one_condition_are_still_settled():
    answer = points("Require encrypted storage", "Encrypted storage is required", "Storage must be encrypted")
    assert len(answer["settled"]) == 1 and not answer["decide"]


# ---- undated news after dated news -------------------------------------------------------------------------------

def _feed(source_id="alpha"):
    return {"source_id": source_id, "name": source_id.title(), "url": f"https://{source_id}.test/feed", "tier": 2,
            "enabled": True, "taxonomy_tags": ["ENERGY"]}


def _article(number, published):
    return {"guid": str(number), "url": f"https://example.test/{number}", "title": f"Harbour cranes {number}",
            "excerpt": "The harbour cranes were inspected.", "published_at": published}


@pytest.fixture
def store(tmp_path):
    made = RssIntelligenceStore(tmp_path / "news.db")
    made.sync_sources([_feed()])
    return made


def _packet(store):
    return RssIntelligenceBackbone({"feeds": [_feed()]}, store=store).build_packet("harbour cranes")["items"]


def test_dated_news_is_kept_before_undated_news(store):
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    store.upsert_items("alpha", [_article(n, None) for n in range(12)], ["ENERGY"])
    store.upsert_items("alpha", [_article(n, yesterday) for n in range(100, 112)], ["ENERGY"])
    items = _packet(store)
    assert len(items) == 12 and all(item["published_at"] for item in items)


def test_undated_news_is_still_given_when_there_is_room(store):
    store.upsert_items("alpha", [_article(n, None) for n in range(3)], ["ENERGY"])
    assert len(_packet(store)) == 3


# ---- a broken address --------------------------------------------------------------------------------------------

class Response:
    status_code = 200

    def __init__(self, url, content, content_type="application/rss+xml", text=None):
        self.url, self.content, self.headers = url, content, {"Content-Type": content_type}
        # What `requests` does: the named character set, or ISO-8859-1 for text without one.
        self.text = text if text is not None else content.decode(
            "utf-8" if "utf-8" in content_type.lower() else "iso-8859-1")


class Session:
    def __init__(self, *responses):
        self.responses = {response.url: response for response in responses}

    def get(self, url, **_kwargs):
        return self.responses[url]


def _rss(*items, declared="utf-8"):
    body = "".join(f"<item>{item}</item>" for item in items)
    return (f'<?xml version="1.0" encoding="{declared}"?><rss xmlns:a="http://www.w3.org/2005/Atom"><channel>{body}'
            "</channel></rss>").encode(declared)


def test_a_broken_article_address_does_not_stop_the_later_feeds(tmp_path):
    store = RssIntelligenceStore(tmp_path / "news.db")
    session = Session(
        Response("https://alpha.test/feed", _rss("<title>Bad</title><link>https://[broken/article</link>",
                                                 "<title>Good</title><link>https://alpha.test/good</link>")),
        Response("https://beta.test/feed", _rss("<title>Later</title><link>https://beta.test/later</link>")))
    summary = RssIntelligenceBackbone({"feeds": [_feed("alpha"), _feed("beta")]}, store=store, session=session).poll()
    assert summary["stored"] == 3 and summary["failed"] == 0
    assert {source["source_id"]: source["status"] for source in store.sources()} == {"alpha": "READY", "beta": "READY"}
    assert canonicalize_url("https://[broken/article") == ""


def test_a_broken_link_on_a_directory_page_does_not_hide_the_feed():
    page = b'<a href="https://[broken">x</a><a href="/news/rss.xml">feed</a>'
    session = Session(Response("https://alpha.test/feeds", page, "text/html"))
    found = discover_feed_url({"discovery_url": "https://alpha.test/feeds", "discovery_match": "rss"}, session)
    assert found == "https://alpha.test/news/rss.xml"


# ---- the feed's own character set --------------------------------------------------------------------------------

def _first(response):
    result = probe_feed({"source_id": "alpha", "url": response.url, "enabled": True}, session=Session(response))
    assert result.status == "READY", result.error
    return result.entries[0]


@pytest.mark.parametrize("title,declared,content_type", [
    ("The customers’ café", "utf-8", "text/xml"),
    ("The customers’ café", "utf-8", "text/xml; charset=utf-8"),
    ("The café", "iso-8859-1", "text/xml"),
])
def test_signs_and_accents_are_read_right(title, declared, content_type):
    content = _rss(f"<title>{title}</title>", declared=declared)
    assert _first(Response("https://alpha.test/feed", content, content_type))["title"] == title


def test_a_feed_that_declares_an_unknown_character_set_is_read_as_before():
    content = _rss("<title>Signal</title>").replace(b"utf-8", b"no-such-set")
    assert _first(Response("https://alpha.test/feed", content, "text/xml"))["title"] == "Signal"


# ---- a date in an Atom field ------------------------------------------------------------------------------------

@pytest.mark.parametrize("fields,date", [
    ("<a:updated>2026-12-30T10:00:00Z</a:updated>", "2026-12-30"),
    ("<a:updated>2026-12-30T10:00:00Z</a:updated><a:published>2026-12-29T10:00:00Z</a:published>", "2026-12-29"),
    ("<a:updated>2026-12-30T10:00:00Z</a:updated><pubDate>Mon, 28 Dec 2026 09:00:00 GMT</pubDate>", "2026-12-28"),
])
def test_an_rss_item_dated_in_an_atom_field_has_its_date(fields, date):
    entry = _first(Response("https://alpha.test/feed", _rss(f"<title>Statement</title>{fields}")))
    assert entry["published_at"].startswith(date)


# ---- the quote in the readable report ---------------------------------------------------------------------------

def _report(**evidence):
    return deliberation_markdown({"deliberation_transcript": [
        {"round": 1, "phase": "assessment", "agent_id": "BELLATOR",
         "argument": {"evidence": [{"source": "rss:1", "detail": "The cranes are safe.", **evidence}]}}]})


def test_the_report_shows_the_quote_under_its_source():
    text = _report(quote="inspected on\n Monday")
    assert 'Evidence (rss:1): The cranes are safe.\n\nQuote: "inspected on Monday"\n' in text
    assert "Quote:" not in _report() and "Quote:" not in _report(quote="")
