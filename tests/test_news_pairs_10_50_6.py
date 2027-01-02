"""10.50.6 (proposal 134, owner 2 Jan 2027: "Yes, build 134"): a long question keeps the news that shares two subject
words standing side by side. Every article is made up; no model is called and nothing is fetched."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from core.data_sources.rss_backbone import RssIntelligenceBackbone
from core.data_sources.rss_store import RssIntelligenceStore
from core.voting.relevance import material_threshold, materially_related

LONG = ("Should the club newsletter include a short explainer on the latest European Council sanctions on Russia, "
        "written by one named person and checked by a second within 14 days?")


def news(title, excerpt=""):
    return materially_related({"title": title, "excerpt": excerpt}, LONG, long_rule=False)


def test_two_words_side_by_side_are_enough_for_news():
    assert material_threshold(LONG) == 4
    assert news("European Council meets in Brussels")
    assert news("Leaders gather", "The European Council adopted its conclusions.")


def test_the_same_words_apart_or_the_other_way_round_are_not():
    assert not news("European leaders praise the city council")
    assert not news("Council of European mayors opens")
    assert not news("Russia opens a new club")


def test_four_shared_words_are_still_enough_without_a_pair():
    assert news("Russia answers: sanctions by the council anger European traders")


def test_an_archive_brief_keeps_the_stricter_rule():
    assert not materially_related({"title": "European Council meets in Brussels"}, LONG)


def test_bellators_packet_gets_the_article_and_not_the_others(tmp_path):
    store = RssIntelligenceStore(tmp_path / "news.db")
    feed = {"source_id": "demo", "name": "Demo", "url": "https://example.org/feed", "tier": 1, "taxonomy_tags": [],
            "enabled": True}
    store.sync_sources([feed])
    when = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    store.upsert_items("demo", [
        {"guid": str(at), "url": f"https://example.org/{at}", "title": title, "excerpt": "", "published_at": when}
        for at, title in enumerate(["European Council meets in Brussels", "Russia opens a new club"])], [])
    packet = RssIntelligenceBackbone({"feeds": [feed]}, store=store).build_packet(LONG)
    assert [item["title"] for item in packet["items"]] == ["European Council meets in Brussels"]
    assert packet["left_out"] == 1
