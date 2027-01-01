"""10.49.7: two small fixes and four faults from the night vote and the evening review of 31 Dec 2026. Every example is
made up; no model is called, nothing is fetched and no window opens."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from config.names import BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.data_sources.rss_backbone import RssIntelligenceBackbone
from core.data_sources.rss_store import RssIntelligenceStore
from core.export.verdict import export_latest_verdict
from core.logging import log_decision_trace
from core.models import Vote, VoteValue
from core.voting.engine import ConsensusEngine
from core.voting.rules import ConsensusRules
from tests import test_night_10_49_4 as earlier
from tests import test_owner_go_ahead_10_29_0 as go_ahead
from tests.test_noos_multi_threshold_bindings import points
from tests.test_owner_go_ahead_10_29_0 import EARLIER, PASSAGE

ROOT = Path(__file__).resolve().parents[1]


# ---- two requests that share two words among many ----------------------------------------------------------------

ROLLBACK = "Keep a 14-day window for manual rollback if updates break critical tools"
MAINTENANCE = "Define a maintenance window for router updates"


@pytest.mark.parametrize("order", [(ROLLBACK, MAINTENANCE), (MAINTENANCE, ROLLBACK)])
def test_two_different_requests_are_listed_apart(order):
    answer = points(*order)
    assert len(answer["decide"]) == 2 and all(line.startswith("Required by ") for line in answer["decide"])
    assert not answer["settled"]


@pytest.mark.parametrize("texts", [
    ("Current refund rate", "Baseline refund rate established"),
    ("Assign an owner and complete a successful restore test before relying on the cloud copy",
     "Successful quarterly test restore completes within 8 hours"),
    ("Labels must be durable", "Labels must be durable and legible"),
])
def test_conditions_that_share_half_of_the_shorter_one_stay_together(texts):
    answer = points(*texts)
    assert len(answer["settled"] + answer["decide"]) == 1


# ---- one news database -------------------------------------------------------------------------------------------

def _database_path(folder: Path) -> Path:
    """Where the packaged program started from `folder` looks for the news."""
    code = ("import sys; sys.frozen=True; sys.executable=sys.argv[1]; sys.path.insert(0, sys.argv[2]);"
            "from core.data_sources.rss_store import RSS_INTELLIGENCE_DB_PATH as p; print(p)")
    done = subprocess.run([sys.executable, "-c", code, str(folder / "CONSENSUS.exe"), str(ROOT)], cwd=ROOT,
                          capture_output=True, text=True, timeout=120, check=True)
    return Path(done.stdout.strip())


def test_the_desktop_program_reads_the_repositorys_news(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    end = Path("_ARBITER", "cache", "data_sources", "intelligence.db")
    assert _database_path(dist) == dist.resolve() / end  # no repository beside it: its own
    (tmp_path / "_ARBITER").mkdir()
    assert _database_path(dist) == tmp_path.resolve() / end


# ---- current news is read first ----------------------------------------------------------------------------------

def _feed(**more):
    return {"source_id": "alpha", "name": "Alpha", "tier": 2, "enabled": True, "taxonomy_tags": ["ENERGY"], **more}


def _article(number, days_old, title="Harbour cranes harbour cranes", excerpt="Harbour cranes."):
    published = None if days_old is None else (datetime.now(timezone.utc) - timedelta(days=days_old)).isoformat()
    return {"guid": str(number), "url": f"https://example.test/{number}", "title": f"{title} {number}",
            "excerpt": excerpt, "published_at": published}


WEAK = "The town council met and spoke about schools, roads, trees, buses, parks, and at the end about the harbour cranes."


@pytest.fixture
def store(tmp_path):
    made = RssIntelligenceStore(tmp_path / "news.db")
    made.sync_sources([_feed()])
    return made


def test_old_news_does_not_crowd_out_a_current_article(store):
    store.upsert_items("alpha", [_article(n, 60) for n in range(125)], ["ENERGY"])
    store.upsert_items("alpha", [_article(900, 1, "Council meeting", WEAK)], ["ENERGY"])
    packet = RssIntelligenceBackbone({"feeds": [_feed()]}, store=store).build_packet("harbour cranes")
    assert packet["items"][0]["url"] == "https://example.test/900"


def test_an_undated_article_does_not_come_before_a_current_one(store):
    store.upsert_items("alpha", [_article(n, None) for n in range(125)], ["ENERGY"])
    store.upsert_items("alpha", [_article(900, 1, "Council meeting", WEAK)], ["ENERGY"])
    found = [item["url"] for item in store.search("harbour cranes", limit=120)]
    assert len(found) == 120 and "https://example.test/900" in found


def test_another_time_zone_counts_as_the_same_moment(store):
    store.upsert_items("alpha", [_article(n, 60) for n in range(125)], ["ENERGY"])
    moment = datetime.now(timezone.utc) - timedelta(days=14) + timedelta(hours=1)
    west = moment.astimezone(timezone(timedelta(hours=-10))).isoformat()  # as text it looks older than 14 days
    store.upsert_items("alpha", [{**_article(900, 1, "Council meeting", WEAK), "published_at": west}], ["ENERGY"])
    assert "https://example.test/900" in [item["url"] for item in store.search("harbour cranes", limit=120)]


def test_with_few_matches_all_are_found_freshest_first(store):
    store.upsert_items("alpha", [_article(1, 60), _article(2, 1, "Council meeting", WEAK), _article(3, 5)], ["ENERGY"])
    assert [item["url"][-1] for item in store.search("harbour cranes")] == ["2", "3", "1"]


# ---- the switch of the whole news source ----------------------------------------------------------------------------

def test_a_switched_off_news_source_gives_and_downloads_nothing(store):
    store.upsert_items("alpha", [_article(1, 1)], ["ENERGY"])

    def probe(*args, **kwargs):
        raise AssertionError("nothing may be downloaded")

    off = RssIntelligenceBackbone({"enabled": False, "feeds": [_feed()]}, store=store, probe_fn=probe)
    assert off.poll(force=True)["status"] == "DISABLED"
    packet = off.build_packet("harbour cranes", live=True)
    assert packet["status"] == "DISABLED" and packet["items"] == [] and packet["item_count"] == 0
    assert store.status()["item_count"] == 1  # still stored
    for config in ({"feeds": [_feed()]}, {"enabled": True, "feeds": [_feed()]}):
        on = RssIntelligenceBackbone(config, store=store).build_packet("harbour cranes")
        assert set(on) == set(packet) and on["status"] == "DATA_AVAILABLE" and on["item_count"] == 1


# ---- a source cited in the round still going on ----------------------------------------------------------------------

def test_a_source_a_peer_cites_is_citable_from_the_next_round_on(monkeypatch):
    # The helpers' two voters change places: BELLATOR, asked first, cites the earlier vote from round 1; RATIONALIS,
    # asked last, never had it in its prompt and cites it from round 2.
    monkeypatch.setattr(earlier, "BELLATOR", RATIONALIS)
    monkeypatch.setattr(go_ahead, "BELLATOR", RATIONALIS)
    monkeypatch.setattr(go_ahead, "RATIONALIS", BELLATOR)
    prompts, kept = earlier._vote(monkeypatch, earlier._no_earlier_votes)
    assert [agent for number, agent in prompts if number == 1][-1] == RATIONALIS
    first, second = prompts[1, RATIONALIS][1], prompts[2, RATIONALIS][1]
    assert EARLIER not in first["evidence_source_ids"] and PASSAGE not in json.dumps(first, default=str)
    assert EARLIER in second["evidence_source_ids"]
    assert not [item for item in kept if item["round"] == 1]
    assert [item["readable"] for item in kept if item["agent_id"] == RATIONALIS and item["round"] == 2] == [[EARLIER]]


# ---- the exported verdict says what was asked and why ------------------------------------------------------------------

def test_the_export_holds_the_question_and_the_reason(monkeypatch, tmp_path):
    question = "Should the club buy a kiln?\n\n- price: 900\n```\ncode\n```\nAnd ````four```` marks?"
    votes = {key: Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Good value.") for key in
             ("RATIONALIS", "AETERNUM", "BELLATOR")}
    result = ConsensusEngine(ConsensusRules(), "military").calculate_result(question, votes, "fixture")
    assert result.reason
    traces = []
    monkeypatch.setattr("core.logging.log_event", lambda event, payload, strict: traces.append(payload))
    log_decision_trace(result)
    exported = export_latest_verdict(traces[0], output_dir=tmp_path)
    saved = json.loads(Path(exported["json_path"]).read_text(encoding="utf-8"))
    assert saved["query"] == question and saved["reason"] == result.reason
    text = Path(exported["markdown_path"]).read_text(encoding="utf-8")
    assert f"\n`````text\n{question}\n`````\n" in text  # longer than the longest row of backticks inside
    assert f"- Reason: {' '.join(result.reason.split())}\n" in text


def test_an_older_trace_without_them_still_exports(tmp_path):
    exported = export_latest_verdict({"proposal_id": "old", "votes": {}, "final_verdict": "DENY"}, output_dir=tmp_path)
    text = Path(exported["markdown_path"]).read_text(encoding="utf-8")
    assert "## Question" not in text and "- Reason" not in text and "- Final verdict: `DENY`" in text
