"""4 Dec proposal, owner's choice of 2026-12-19 ("Three, but phrases count"): a long archive brief needs three shared
key words, unless two of the shared words stand side by side in both texts, as a name does."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.voting import relevance
from core.voting.relevance import LONG_BRIEF_KEY_WORDS, key_words, materially_related

# Made-up words that differ in their first letters, since key words are cut to six letters.
FILLER = " ".join(f"{chr(97 + i // 26)}{chr(97 + i % 26)}qvxk" for i in range(LONG_BRIEF_KEY_WORDS + 5))


def _brief(text: str, long: bool = True) -> dict:
    return {"title": "The Wire", "excerpt": f"{text} {FILLER}" if long else text}


def test_the_filler_makes_a_long_brief() -> None:
    assert len(key_words(_brief("").get("excerpt"))) >= LONG_BRIEF_KEY_WORDS


def test_two_chance_words_no_longer_keep_a_long_brief() -> None:
    query = "Should the team add a short weekly reminder to tidy the shared notes folder?"
    brief = _brief("This finding is worthy of note. Analysts got a good reminder of the risks.")
    assert not materially_related(brief, query)


def test_the_same_two_words_still_keep_a_short_brief() -> None:
    query = "Should the team add a short weekly reminder to tidy the shared notes folder?"
    brief = _brief("This finding is worthy of note. Analysts got a good reminder of the risks.", long=False)
    assert materially_related(brief, query)


def test_a_name_of_two_words_keeps_a_long_brief() -> None:
    query = "Should North Korea sanctions enforcement focus on ship-to-ship transfers?"
    brief = _brief("Pyongyang said North Korea would answer the drills with more launches.")
    assert materially_related(brief, query)


def test_the_two_words_apart_do_not_count_as_a_name() -> None:
    query = "Should North Korea sanctions enforcement focus on ship-to-ship transfers?"
    brief = _brief("Korea's exports rose while the north of Italy saw floods.")
    assert not materially_related(brief, query)


def test_three_shared_words_keep_a_long_brief() -> None:
    query = "Should Spain raise defence spending given NATO pressure?"
    brief = _brief("Spain told NATO allies its spending would rise.")
    assert materially_related(brief, query)


def test_a_short_proposal_needs_no_more_words_than_it_has() -> None:
    query = "Cut fuel subsidies?"
    assert len(key_words(query)) == 2
    assert materially_related(_brief("Fuel prices and subsidies were cut in March."), query)


def test_side_by_side_pairs_skip_common_words() -> None:
    assert ("north", "korea") in relevance._key_word_pairs("North Korea fired")
    assert ("north", "korea") not in relevance._key_word_pairs("north of Korea")
