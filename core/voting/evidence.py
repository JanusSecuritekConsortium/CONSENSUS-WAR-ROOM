"""Host passage checks. Quote anchoring is not semantic or factual verification."""
from __future__ import annotations

from datetime import datetime, timezone
import math
import re
from typing import Any


def _text(value: str) -> str:
    return " ".join(value.split())


_APOSTROPHES = "'’"


def _inside_word(text: str, at: int) -> bool:
    """True when position `at` of `text` is part of a word (a letter or digit, or an apostrophe between two)."""
    if not 0 <= at < len(text):
        return False
    if text[at].isalnum():
        return True
    return (text[at] in _APOSTROPHES and 0 < at < len(text) - 1
            and text[at - 1].isalnum() and text[at + 1].isalnum())


def quoted_in(quote: str, text: str) -> bool:
    """True when `quote` appears in `text` starting and ending on whole words (proposal 35 of the 3 Dec review,
    owner: "Yes, all of them", 4 Dec 2026). A plain search let "The operator can" match "The operator cannot",
    and "can" match "can't": a quote cut inside a word can reverse what the passage says."""
    if not quote:
        return False
    start = text.find(quote)
    while start != -1:
        end = start + len(quote)
        cut_before = quote[0].isalnum() and _inside_word(text, start - 1)
        cut_after = quote[-1].isalnum() and _inside_word(text, end)
        if not cut_before and not cut_after:
            return True
        start = text.find(quote, start + 1)
    return False


# Quoted words inside an evidence entry's detail: "...", “...”, ‘...’ or '...' (not an apostrophe inside a word).
QUOTED_IN_DETAIL = re.compile(r'"([^"]+)"|“([^”]+)”|‘([^’]+)’|(?<!\w)\'([^\']+)\'(?!\w)')
MIN_DETAIL_QUOTE_WORDS = 3
_SKIPPED_KEYS = {"deliberation", "system_prompt", "evidence_passages", "claim_reviews"}


def _identity(value: dict) -> Any:
    return value.get("source_url") or value.get("url") or value.get("source_id") or value.get("source")


def brief_text(value: dict) -> str:
    """The text of the owner's startup brief (core.knowledge.second_brain), or "". It is kept under `content`, which
    the quote check never read, so an exact quote from the brief was refused while a citation without one passed
    (proposal 102, owner 23 Dec 2026: "all of the above"). It is now a passage like any other. Online voters never get
    it: it is taken out of the context before the passages are collected (online.strip_personal_context)."""
    content = value.get("content")
    if value.get("status") == "available" and "scope" in value and isinstance(content, str):
        return content
    return ""


def _own_text(value: dict) -> str:
    text = value.get("excerpt") or value.get("text") or value.get("body")
    if isinstance(text, str) and text.strip():
        return text
    return brief_text(value) or _news_item_passage(value)[0]  # a cached news item's title and summary (proposal 51)


def collection_members(label: Any, context: dict) -> set[str]:
    """The passages a collection's label or a publisher's name stands for (3 and 4 Dec 2026). GhostNotes'
    reference packet is named by its own source ("S2 Underground GhostNotes") but has no text; its passages are
    listed under it, each named by its web address. Both names are supplied source ids, so a citation of the label is checked against those passages like
    a citation of one of them. Before, the label needed no quote while the web address did, and in the test vote
    of 3 Dec two voters' own models were refused for citing the address while their backups passed with the label."""
    members: set[str] = set()
    if not isinstance(label, str) or not label.strip():
        return members

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            identity = _identity(value)
            if (_own_text(value) and value.get("source") == label and isinstance(identity, str)
                    and identity.strip() and identity != label):
                # A publisher's name ("Reuters") stands for its supplied articles, each named by its web address
                # (proposal 34 of the 3 Dec review, owner: "Yes, all of them", 4 Dec 2026). Both names are
                # supplied source ids; cited by the name, news needed no quote and its age was never checked.
                members.add(identity)
            if identity == label and not _own_text(value):
                for child in value.values():
                    for item in child if isinstance(child, list) else [child]:
                        if isinstance(item, dict) and _own_text(item):
                            source = _identity(item)
                            if isinstance(source, str) and source.strip() and source != label:
                                members.add(source)
            for key, item in value.items():
                if key not in _SKIPPED_KEYS:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(context)
    return members


def _candidates(source: Any, records: list) -> list[dict]:
    return [r for r in records if isinstance(r, dict) and r.get("source") == source]


def passages_for(source: Any, context: dict) -> list[dict]:
    """The supplied passages a cited source points to: its own, or those of the collection it names."""
    records = context.get("evidence_passages", []) or []
    found = _candidates(source, records)
    if not found:
        members = collection_members(source, context)
        found = [r for r in records if isinstance(r, dict) and r.get("source") in members]
    return found


def quote_in_detail(detail: Any, passages: list[dict]) -> str:
    """Words quoted inside detail that match a passage exactly. In the test vote of 3 Dec 2026 two voters, told to
    add a quote, copied the passage's words exactly but into detail instead of a "quote" field, and were refused."""
    if not isinstance(detail, str):
        return ""
    texts = [_text(str(r.get("text", ""))) for r in passages if r.get("kind") == "reference"]
    for match in QUOTED_IN_DETAIL.finditer(detail):
        span = _text(next(group for group in match.groups() if group))
        for words in dict.fromkeys((span, span.rstrip(".,;:!?"))):
            if len(words.split()) >= MIN_DETAIL_QUOTE_WORDS and any(quoted_in(words, text) for text in texts):
                return words
    return ""


def passage_start(source: Any, context: dict, chars: int = 60) -> str:
    """The first words of the passage a voter must quote, for the correction message."""
    for record in passages_for(source, context):
        text = _text(str(record.get("text", "")))
        if record.get("kind") == "reference" and text:
            if len(text) <= chars:
                return text
            cut = text[:chars]
            return cut if text[chars] == " " else (cut.rsplit(" ", 1)[0] or cut)
    return ""


# Data-source items that are news (proposal 51, owner 13 Dec 2026: "Don't ask me unless it's very major"). Cached
# GDELT articles reached BELLATOR as citable sources whose words sit in `title` and `summary`, which the quote check
# never read, and with no age limit, so a months-old cached article could back an approval unquoted.
# Cached RSS items are news too (proposal 125, owner 29 Dec 2026: "Only close the gap").
NEWS_DATA_SOURCES = {"gdelt", "rss"}
_GDELT_DATE = re.compile(r"^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z$")


def _news_item_passage(value: dict) -> tuple[str, dict]:
    """A normalized news item's citable text (its title and summary) and its age fields; ("", {}) otherwise."""
    if value.get("source") not in NEWS_DATA_SOURCES or "item_id" not in value or "source_type" not in value:
        return "", {}
    text = " ".join(part.strip() for part in (value.get("title"), value.get("summary"))
                    if isinstance(part, str) and part.strip() and not _GDELT_DATE.match(part.strip()))
    if not text:
        return "", {}
    from core.data_sources.source_config import news_max_age_days  # imported here: keeps this module light
    published = str(value.get("published_at") or "").strip()
    stamp = _GDELT_DATE.match(published)
    if stamp:
        published = "{}-{}-{}T{}:{}:{}+00:00".format(*stamp.groups())
    return text, {"published_at": published, "max_age_days": value.get("max_age_days", news_max_age_days())}


def supplied_passages(query: str, context: dict) -> list[dict]:
    records = [{"source": "proposal", "text": query, "kind": "assertion"}]

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            source = value.get("source_url") or value.get("url") or value.get("source_id") or value.get("source")
            text = value.get("excerpt") or value.get("text") or value.get("body")
            ages: dict = {}
            title = value.get("title")
            if (isinstance(text, str) and text.strip() and "max_age_days" in value and isinstance(title, str)
                    and title.strip() and not _text(text).startswith(_text(title))):
                # A news item (only news has a maximum age): the voter is shown the headline too, so an exact quote
                # from it is a correct one (proposal 94, owner 26 Dec 2026: "Yes, include them"), as for GDELT news.
                text = title.strip() + " " + text
            if not (isinstance(text, str) and text.strip()):
                text = brief_text(value)
            if not (isinstance(text, str) and text.strip()):
                text, ages = _news_item_passage(value)
            if isinstance(source, str) and isinstance(text, str) and text.strip():
                record = {"source": source, "text": text, "kind": "reference"}
                for key in ("published_at", "page", "max_age_days"):
                    if key in value:
                        record[key] = value[key]
                record.update(ages)
                if record not in records:
                    records.append(record)
            for key, item in value.items():
                if key not in {"deliberation", "system_prompt", "evidence_passages", "claim_reviews"}:
                    collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    collect(context)
    return records


def audit_evidence(argument: dict, context: dict, now: datetime | None = None) -> list[dict]:
    """Semantic reviews must be host supplied and match the exact claim and quote."""
    now = now or datetime.now(timezone.utc)
    records = context.get("evidence_passages", []) or []
    audits = []
    evidence = argument.get("evidence", [])
    if not isinstance(evidence, list):
        return audits
    for item in evidence:
        if not isinstance(item, dict):
            continue
        source, quote = item.get("source"), item.get("quote")
        candidates = passages_for(source, context) if records else []
        if not quote:
            quote = quote_in_detail(item.get("detail"), candidates) or quote
        anchored = [r for r in candidates
                    if isinstance(quote, str) and _text(quote) and quoted_in(_text(quote), _text(str(r.get("text", ""))))]
        audit = {"source": source, "anchor": "matched" if anchored else ("mismatch" if quote else "not_quoted"),
                 "support": "unreviewed", "freshness": "not_required"}
        if quote and not candidates:
            audit["anchor"] = "passage_unavailable"
        elif not quote and any(r.get("kind") == "reference" and _text(r.get("text", "")) for r in candidates):
            # The prompt asks for an exact quote whenever a passage is supplied; without one a claim about an
            # outside reference is unchecked. The proposal itself (an assertion every voter sees) needs none.
            audit["anchor"] = "missing_quote"
        matches = anchored or candidates
        freshness = []
        for record in matches:
            if "max_age_days" not in record:
                continue
            try:
                days = float(record["max_age_days"])
                published = datetime.fromisoformat(str(record.get("published_at", "")).replace("Z", "+00:00"))
                if published.tzinfo is None:
                    published = published.replace(tzinfo=timezone.utc)
                age = (now - published).total_seconds() / 86400
                freshness.append("unknown" if not math.isfinite(days) or days < 0 or age < 0 else ("stale" if age > days else "current"))
            except (ValueError, TypeError, OverflowError):
                freshness.append("unknown")
        if freshness:
            audit["freshness"] = "current" if "current" in freshness else ("unknown" if "unknown" in freshness else "stale")
        reviews = [review for review in context.get("host_claim_reviews", [])
                   if anchored and isinstance(review, dict) and review.get("source") == source
                   and review.get("claim") == argument.get("claim")
                   and _text(str(review.get("quote", ""))) == _text(quote)
                   and review.get("reviewer") and review.get("verdict") in {"supports", "contradicts"}]
        if reviews:
            audit["support"] = "contradicts" if any(r["verdict"] == "contradicts" for r in reviews) else "supports"
        audits.append(audit)
    return audits
