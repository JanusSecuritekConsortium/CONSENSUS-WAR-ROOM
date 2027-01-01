from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from core.paths import SHARED_ARBITER_DIR


# One news database for every way of starting a vote. Until 10.49.7 the desktop program looked in dist\_ARBITER, which
# the feed refresh never fills, so its votes had no news.
RSS_INTELLIGENCE_DB_PATH = SHARED_ARBITER_DIR / "cache" / "data_sources" / "intelligence.db"
RSS_HEALTH_STATES = {
    "READY",
    "STALE",
    "INVALID_FORMAT",
    "HTTP_ERROR",
    "REDIRECTED_TO_HTML",
    "DISABLED",
}
TRACKING_QUERY_PREFIXES = ("utm_", "fbclid", "gclid")


# The most items one search returns (the full-text match reads 120): a caller that filters them, such as the
# BELLATOR packet (10.15.0), asks for more than it keeps.
MAX_SEARCH_ITEMS = 120


class RssIntelligenceStore:
    def __init__(self, path: Path = RSS_INTELLIGENCE_DB_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS rss_sources (
                    source_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL DEFAULT '',
                    tier INTEGER NOT NULL,
                    taxonomy_tags TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 0,
                    quarantined INTEGER NOT NULL DEFAULT 0,
                    discovered_from TEXT,
                    status TEXT NOT NULL DEFAULT 'STALE',
                    etag TEXT,
                    last_modified TEXT,
                    last_attempt_at TEXT,
                    last_success_at TEXT,
                    next_poll_at TEXT,
                    failure_count INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    http_status INTEGER,
                    content_type TEXT,
                    final_url TEXT
                );
                CREATE TABLE IF NOT EXISTS rss_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id TEXT NOT NULL UNIQUE,
                    source_id TEXT NOT NULL,
                    guid TEXT NOT NULL DEFAULT '',
                    canonical_url TEXT NOT NULL DEFAULT '',
                    content_hash TEXT NOT NULL,
                    title TEXT NOT NULL,
                    excerpt TEXT NOT NULL,
                    published_at TEXT,
                    fetched_at TEXT NOT NULL,
                    taxonomy_tags TEXT NOT NULL,
                    sentiment_label TEXT,
                    sentiment_confidence REAL,
                    FOREIGN KEY(source_id) REFERENCES rss_sources(source_id)
                );
                CREATE INDEX IF NOT EXISTS idx_rss_items_guid ON rss_items(guid);
                CREATE INDEX IF NOT EXISTS idx_rss_items_url ON rss_items(canonical_url);
                CREATE INDEX IF NOT EXISTS idx_rss_items_hash ON rss_items(content_hash);
                CREATE INDEX IF NOT EXISTS idx_rss_items_source ON rss_items(source_id);
                CREATE VIRTUAL TABLE IF NOT EXISTS rss_items_fts USING fts5(
                    title,
                    excerpt,
                    content='rss_items',
                    content_rowid='id'
                );
                CREATE TRIGGER IF NOT EXISTS rss_items_ai AFTER INSERT ON rss_items BEGIN
                    INSERT INTO rss_items_fts(rowid, title, excerpt) VALUES (new.id, new.title, new.excerpt);
                END;
                CREATE TRIGGER IF NOT EXISTS rss_items_ad AFTER DELETE ON rss_items BEGIN
                    INSERT INTO rss_items_fts(rss_items_fts, rowid, title, excerpt) VALUES ('delete', old.id, old.title, old.excerpt);
                END;
                CREATE TRIGGER IF NOT EXISTS rss_items_au AFTER UPDATE ON rss_items BEGIN
                    INSERT INTO rss_items_fts(rss_items_fts, rowid, title, excerpt) VALUES ('delete', old.id, old.title, old.excerpt);
                    INSERT INTO rss_items_fts(rowid, title, excerpt) VALUES (new.id, new.title, new.excerpt);
                END;
                """
            )

    def sync_sources(self, feeds: Iterable[Dict[str, Any]]) -> None:
        with self.connect() as connection:
            for feed in feeds:
                status = "DISABLED" if not feed.get("enabled", False) or feed.get("quarantined", False) else "STALE"
                connection.execute(
                    """
                    INSERT INTO rss_sources(source_id, name, url, tier, taxonomy_tags, enabled, quarantined, discovered_from, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source_id) DO UPDATE SET
                        name=excluded.name, url=excluded.url, tier=excluded.tier,
                        taxonomy_tags=excluded.taxonomy_tags, enabled=excluded.enabled,
                        quarantined=excluded.quarantined, discovered_from=excluded.discovered_from,
                        status=CASE WHEN excluded.enabled=0 OR excluded.quarantined=1 THEN 'DISABLED' ELSE rss_sources.status END
                    """,
                    (
                        str(feed["source_id"]),
                        str(feed["name"]),
                        str(feed.get("url") or ""),
                        int(feed.get("tier", 2)),
                        json.dumps(feed.get("taxonomy_tags", [])),
                        int(bool(feed.get("enabled", False))),
                        int(bool(feed.get("quarantined", False))),
                        str(feed.get("discovery_url") or ""),
                        status,
                    ),
                )

    def source(self, source_id: str) -> Dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM rss_sources WHERE source_id=?", (source_id,)).fetchone()
        return dict(row) if row else None

    def sources(self) -> List[Dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM rss_sources ORDER BY tier, source_id").fetchall()
        return [dict(row) for row in rows]

    def update_source(self, source_id: str, **values: Any) -> None:
        allowed = {
            "url", "status", "etag", "last_modified", "last_attempt_at", "last_success_at",
            "next_poll_at", "failure_count", "last_error", "http_status", "content_type", "final_url",
        }
        fields = [(key, value) for key, value in values.items() if key in allowed]
        if not fields:
            return
        with self.connect() as connection:
            connection.execute(
                f"UPDATE rss_sources SET {', '.join(f'{key}=?' for key, _ in fields)} WHERE source_id=?",
                (*[value for _, value in fields], source_id),
            )

    def upsert_items(
        self,
        source_id: str,
        entries: Iterable[Dict[str, Any]],
        taxonomy_tags: List[str],
        fetched_at: str | None = None,
    ) -> Dict[str, int]:
        inserted = 0
        deduplicated = 0
        with self.connect() as connection:
            in_use = {row["source_id"] for row in connection.execute(
                "SELECT source_id FROM rss_sources WHERE enabled=1 AND quarantined=0")}
            for entry in entries:
                # A feed's id (GUID) only promises to be unique in its own feed: two feeds both using "123" were merged
                # into one item with the first publisher's name and the second one's text (29 Dec review).
                normalized = normalize_rss_item(source_id, {**entry, "fetched_at": fetched_at or entry.get("fetched_at")}, taxonomy_tags)
                existing = connection.execute(
                    """
                    SELECT id, source_id, guid, canonical_url FROM rss_items
                    WHERE (? <> '' AND guid=? AND source_id=?)
                       OR (? <> '' AND canonical_url=?)
                       OR content_hash=? OR item_id=?
                    ORDER BY CASE WHEN ? <> '' AND guid=? AND source_id=? THEN 0
                                  WHEN ? <> '' AND canonical_url=? THEN 1
                                  WHEN content_hash=? THEN 2 ELSE 3 END, source_id=? DESC, id
                    LIMIT 1
                    """,
                    # item_id: an item that has since changed its address or feed keeps the item_id of its first
                    # version, so that version coming back is the same item, not a new one (30 Dec review).
                    (
                        normalized["guid"], normalized["guid"], source_id,
                        normalized["canonical_url"], normalized["canonical_url"],
                        normalized["content_hash"], normalized["item_id"],
                        normalized["guid"], normalized["guid"], source_id,
                        normalized["canonical_url"], normalized["canonical_url"],
                        normalized["content_hash"], source_id,
                    ),
                ).fetchone()
                if existing:
                    if existing["source_id"] not in in_use and source_id in in_use:
                        # The feed that brought this article is switched off or quarantined and this one still
                        # publishes it: it is this feed's now, or the search would keep hiding it (30 Dec review).
                        connection.execute("UPDATE rss_items SET source_id=?, guid=? WHERE id=?",
                                           (source_id, normalized["guid"], existing["id"]))
                    same_item = ((normalized["guid"] and existing["guid"] == normalized["guid"]
                                  and existing["source_id"] == source_id)
                                 or (normalized["canonical_url"] and existing["canonical_url"] == normalized["canonical_url"]))
                    if same_item:
                        # A feed that republishes an item under the same id or address has corrected it: keep the new
                        # title, text and date (proposal 57, owner 13 Dec 2026: "Don't ask me unless it's very
                        # major"). Only the fetch time and tags were refreshed, so BELLATOR could cite the old, wrong
                        # version. A missing new date keeps the old one, and so does a missing new address; a new
                        # address is kept with its text, so a citation leads to the corrected page (30 Dec review).
                        connection.execute(
                            """
                            UPDATE rss_items SET fetched_at=?, taxonomy_tags=?, title=?, excerpt=?,
                                published_at=COALESCE(?, published_at), content_hash=?,
                                canonical_url=COALESCE(NULLIF(?, ''), canonical_url),
                                sentiment_label=COALESCE(?, sentiment_label),
                                sentiment_confidence=COALESCE(?, sentiment_confidence)
                            WHERE id=?
                            """,
                            (normalized["fetched_at"], normalized["taxonomy_tags"], normalized["title"],
                             normalized["excerpt"], normalized["published_at"], normalized["content_hash"],
                             normalized["canonical_url"],
                             normalized["sentiment_label"], normalized["sentiment_confidence"], existing["id"]),
                        )
                    else:
                        connection.execute(
                            "UPDATE rss_items SET fetched_at=?, taxonomy_tags=? WHERE id=?",
                            (normalized["fetched_at"], normalized["taxonomy_tags"], existing["id"]),
                        )
                    deduplicated += 1
                    continue
                connection.execute(
                    """
                    INSERT INTO rss_items(
                        item_id, source_id, guid, canonical_url, content_hash, title, excerpt,
                        published_at, fetched_at, taxonomy_tags, sentiment_label, sentiment_confidence
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    tuple(normalized[key] for key in (
                        "item_id", "source_id", "guid", "canonical_url", "content_hash", "title",
                        "excerpt", "published_at", "fetched_at", "taxonomy_tags", "sentiment_label",
                        "sentiment_confidence",
                    )),
                )
                inserted += 1
        return {"inserted": inserted, "deduplicated": deduplicated}

    def search(self, query: str = "", taxonomy_tags: List[str] | None = None, limit: int = 12) -> List[Dict[str, Any]]:
        """The stored news that matches any subject word of the question, freshest first. News from a feed that is
        switched off or quarantined stays stored but is not returned (29 Dec review). The 120 best matches are read,
        those young enough to support an approval first, so old news cannot crowd them out (31 Dec review)."""
        from core.data_sources.source_config import news_max_age_days
        max_age = news_max_age_days()
        requested_tags = {tag.upper() for tag in taxonomy_tags or []}
        tokens = search_words(query)
        with self.connect() as connection:
            if tokens:
                match = " OR ".join(f'"{token}"' for token in tokens)
                rows = connection.execute(
                    """
                    SELECT rss_items.*, rss_sources.name AS source_name FROM rss_items_fts
                    JOIN rss_items ON rss_items.id=rss_items_fts.rowid
                    JOIN rss_sources ON rss_sources.source_id=rss_items.source_id
                    WHERE rss_items_fts MATCH ? AND rss_sources.enabled=1 AND rss_sources.quarantined=0
                    ORDER BY COALESCE(julianday(rss_items.published_at) >= julianday('now') - ?, 0) DESC,
                             bm25(rss_items_fts)
                    LIMIT 120
                    """,
                    (match, max_age),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT rss_items.*, rss_sources.name AS source_name FROM rss_items
                    JOIN rss_sources ON rss_sources.source_id=rss_items.source_id
                    WHERE rss_sources.enabled=1 AND rss_sources.quarantined=0
                    ORDER BY fetched_at DESC LIMIT 120
                    """
                ).fetchall()
        ranked: List[Dict[str, Any]] = []
        seen: set[Any] = set()
        for row in rows:
            item = dict(row)
            tags = [str(tag).upper() for tag in json.loads(item["taxonomy_tags"])]
            if requested_tags and not requested_tags.intersection(tags):
                continue
            identity = item["canonical_url"] or (item["guid"] and (item["source_id"], item["guid"])) or item["content_hash"]
            if identity in seen:
                continue
            seen.add(identity)
            freshness = freshness_seconds(item.get("published_at") or item.get("fetched_at"))
            ranked.append(
                {
                    "title": item["title"],
                    "source": item["source_name"],
                    "url": item["canonical_url"],
                    "published_at": item["published_at"],
                    "fetched_at": item["fetched_at"],
                    "freshness_seconds": freshness,
                    "taxonomy_tags": tags,
                    "excerpt": item["excerpt"],
                    # Every news item gets the maximum age, so ARBITER's freshness gate can refuse stale news. An
                    # undated one then counts as "freshness unknown" and cannot support an approval on its own
                    # (proposal 42 of the 5 Dec review, owner's yes, 7 Dec); before, it needed no freshness at all.
                    "max_age_days": max_age,
                    **(
                        {
                            "sentiment_label": item["sentiment_label"],
                            "sentiment_confidence": item["sentiment_confidence"],
                        }
                        if item.get("sentiment_confidence") is not None
                        else {}
                    ),
                }
            )
        # Undated news last (1 Jan 2027 review): its download time is not its age, and it cannot support an approval.
        ranked.sort(key=lambda item: (parse_timestamp(item["published_at"]) is None, item["freshness_seconds"]))
        return ranked[: max(0, min(limit, MAX_SEARCH_ITEMS))]

    def status(self) -> Dict[str, Any]:
        sources = self.sources()
        with self.connect() as connection:
            item_count = int(connection.execute("SELECT COUNT(*) FROM rss_items").fetchone()[0])
        return {
            "database_path": str(self.path),
            "source_count": len(sources),
            "item_count": item_count,
            "source_health": sources,
            "fts5_enabled": True,
        }


# The most words of a question one news search looks for.
MAX_SEARCH_WORDS = 40


def search_words(query: str) -> List[str]:
    """The words of a question to look for in the news: the whole question, accents kept, without common words or
    repeats. Until 10.49.5 only its first 12 words counted, common ones too, and "sanción" was looked for as "sanci"
    (29 Dec review). A question of only common words is searched by its first 12 words, as before."""
    # Imported here: core.voting loads the orchestrator, which loads the news modules (10.15.1).
    from core.voting.relevance import COMMON, COMMON_SHORT
    words = re.findall(r"\w{2,}", unicodedata.normalize("NFC", str(query or "")))
    kept: Dict[str, str] = {}
    for word in words:
        plain = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
        if plain.lower() not in COMMON and plain.upper() not in COMMON_SHORT:
            kept.setdefault(word.lower(), word)
    return list(kept.values())[:MAX_SEARCH_WORDS] or words[:12]


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    try:
        split = urlsplit(url.strip())
    except ValueError:  # "https://[broken/article": kept without an address, so the later feeds are still read
        return ""
    query = urlencode(
        sorted((key, value) for key, value in parse_qsl(split.query, keep_blank_values=True) if not key.lower().startswith(TRACKING_QUERY_PREFIXES))
    )
    return urlunsplit((split.scheme.lower(), split.netloc.lower(), split.path, query, ""))


def normalize_rss_item(source_id: str, entry: Dict[str, Any], taxonomy_tags: List[str]) -> Dict[str, Any]:
    guid = str(entry.get("guid") or "").strip()
    canonical_url = canonicalize_url(str(entry.get("url") or ""))
    title = str(entry.get("title") or "").strip()
    excerpt = str(entry.get("excerpt") or entry.get("summary") or "").strip()[:1200]
    published_at = iso_timestamp(entry.get("published_at"))
    fetched_at = iso_timestamp(entry.get("fetched_at")) or now_iso()
    content_hash = hashlib.sha256(f"{title}|{excerpt}|{canonical_url}".encode("utf-8", errors="replace")).hexdigest()
    return {
        "item_id": hashlib.sha256(f"{source_id}|{guid}|{canonical_url}|{content_hash}".encode("utf-8")).hexdigest()[:24],
        "source_id": source_id,
        "guid": guid,
        "canonical_url": canonical_url,
        "content_hash": content_hash,
        "title": title,
        "excerpt": excerpt,
        "published_at": published_at,
        "fetched_at": fetched_at,
        "taxonomy_tags": json.dumps(sorted({tag.upper() for tag in taxonomy_tags})),
        "sentiment_label": entry.get("sentiment_label") if entry.get("sentiment_confidence") is not None else None,
        "sentiment_confidence": entry.get("sentiment_confidence"),
    }


def freshness_seconds(value: Any) -> int:
    parsed = parse_timestamp(value)
    return max(0, int((datetime.now(timezone.utc) - parsed).total_seconds())) if parsed else 0


def iso_timestamp(value: Any) -> str | None:
    parsed = parse_timestamp(value)
    return parsed.isoformat() if parsed else None


def parse_timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        from email.utils import parsedate_to_datetime

        try:
            parsed = parsedate_to_datetime(str(value))
        except (TypeError, ValueError):
            return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
