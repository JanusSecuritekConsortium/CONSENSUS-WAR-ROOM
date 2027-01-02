"""Is a looked-up passage about the proposal? (10.8.2, owner: "Yes, draft it", 2 Dec 2026)

With nobody to ask, CONSENSUS looks the voters' open questions up in its earlier votes and the GhostNotes archive
before each extra round (10.6.0). The questions are worded generically ("annual frequency", "baseline data",
"a pilot test result"), so in the test votes of 1 and 2 Dec every passage found was unrelated: an earlier vote
on another purchase, radio equipment, an army analysis manual, a hijacked airliner ("pilot") and an undersea
cable cut ("cable"). Each cost prompt room and an extra round of about 50 minutes. A passage now counts only when it shares
at least two key words with the proposal itself (one, when the proposal has only one); the questions' own words
do not count, since they match almost anything.
"""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Dict, Set

# Words of four letters or more that say nothing about a proposal's subject (English and Spanish).
COMMON = frozenset("""
about above after again against also among another because been before being below between both could does doing
down during each from further have having here into just more most once only other over same should some such than
that their them then there these they this those through under until very were what when where which while whom
would your with will shall must might every still even like many much less able using used good better best
team teams shared share make made need needs want wants fast faster slow slower quick quickly time times cost costs
data provide proposal vote votes test tests tested week weekly month monthly year years short long small large first
second third next last today
fourth fifth sixth seventh eighth ninth tenth three four five seven eight nine eleven twelve fifteen twenty thirty
forty fifty sixty hundred hundreds thousand thousands million millions billion billions percent half
likely unlikely given recent recently indicate indicates conduct assess assessment whether around within without
toward towards despite according
para como esta este estos estas pero porque cuando donde debo debemos deberia deberiamos hacer tiene tener sobre
entre desde hasta todo todos toda todas cada mismo misma otro otra otros otras mucho mucha poco poca ahora solo
tambien seria puede pueden semana semanas meses anos equipo
cuatro cinco seis siete ocho nueve diez once doce quince veinte treinta cuarenta cincuenta cien ciento cientos
mil miles millon millones ciento mitad probable reciente recientes
""".split())


# 10.16.0: number words and words such as "likely", "given" or "recent" say nothing about a subject. In a check of
# 4 Dec 2026 "three" in "the next three months" let "CISA Adds Three Known Exploited Vulnerabilities" count as
# news about Red Sea shipping (it shared "attacks" and "three").


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[:-len(suffix)]
            break
    if len(word) >= 4 and word[-1] == word[-2] and word[-1] not in "aeiou":
        word = word[:-1]  # labelled, stopped
    return word.rstrip("e")[:6]


# Short words written in capitals that are ordinary words, not acronyms (in a title written all in capitals).
COMMON_SHORT = frozenset("""
AN AS AT BE BY DO GO HE IF IN IS IT ME MY NO OF ON OR SO TO UP WE
ALL AND ANY ARE BUT CAN DID FOR GET HAD HAS HER HIM HIS HOW ITS LET MAY NEW NOT NOW OFF OLD ONE OUR OUT OWN PUT
SAY SEE SHE THE TOO TWO USE WAS WAY WHO WHY YES YET YOU
AL DE EL EN ES LA LE LO MI SE SI SU TU UN YA YO CON DEL LAS LES LOS MAS MUY POR QUE SER SIN SON SUS UNA UNO HAY
""".split())


def key_words(text: Any) -> Set[str]:
    """The subject words of a text: lower case, accents removed, common words left out, crudely stemmed so that
    cable/cables, label/labelling and move/moved/moving meet.

    Short acronyms written in capitals (GPS, ATV, CPU) count too, kept in capitals so they never meet a stem
    (proposal 29 of the 2 Dec review, owner: "Yes, all of them", 4 Dec 2026): a proposal made only of short words
    ("Fit GPS to the ATV") had no key word at all, so every looked-up passage counted as related."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    words = {_stem(word) for word in re.findall(r"[a-z]{4,}", plain.lower()) if word not in COMMON}
    return words | {word for word in re.findall(r"\b[A-Z]{2,3}\b", plain) if word not in COMMON_SHORT}


def shared_key_words(passage: Dict[str, Any], query: str) -> Set[str]:
    """The key words the passage (its title and text) has in common with the proposal."""
    return key_words(query) & key_words(f"{passage.get('title', '')} {passage.get('text', '')}")


def about_the_proposal(passage: Dict[str, Any], query: str) -> bool:
    """True when the passage (its title and text) shares enough key words with the proposal."""
    proposal = key_words(query)
    if not proposal:
        return True  # nothing to compare with: keep the old behaviour
    return len(shared_key_words(passage, query)) >= min(2, len(proposal))


# References given to every voter before the vote (10.15.0, owner, 4 Dec 2026). In a demo vote on a fictional booking
# app the voters were given an intelligence manual and archived news because they shared a word or two with the
# question ("reminders", "overdue"). Such a reference now needs a quarter of the proposal's key words: at least two,
# at most four, and one when the proposal has only one.
MATERIAL_SHARE = 0.25
MATERIAL_MIN = 2
MATERIAL_MAX = 4


def material_threshold(query: str) -> int:
    """How many of the proposal's key words a reference must share to count as being about it."""
    count = len(key_words(query))
    return min(count, max(MATERIAL_MIN, min(MATERIAL_MAX, math.ceil(count * MATERIAL_SHARE))))


# 4 Dec 2026 proposal, owner's choice of 19 Dec 2026 ("Three, but phrases count"): a long archive brief has so many
# words that two shared ones are often chance ("worthy of note", "a good reminder" kept two briefs for a question about
# a weekly reminder to tidy the shared notes folder). A long brief now needs three shared key words, unless two of the
# shared words stand side by side in both the proposal and the brief, as a name does ("North Korea"); without that,
# four of five briefs about North Korean sanctions would have been left out.
LONG_BRIEF_KEY_WORDS = 60
LONG_BRIEF_MIN = 3


def _key_word_pairs(text: Any) -> Set[tuple]:
    """Pairs of key words that stand side by side in the text (no other word between them), in key-word form."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    pairs: Set[tuple] = set()
    previous = None
    for word in re.findall(r"[A-Za-z]+", plain):
        if re.fullmatch(r"[A-Z]{2,3}", word) and word not in COMMON_SHORT:
            current = word
        elif len(word) >= 4 and word.lower() not in COMMON:
            current = _stem(word.lower())
        else:
            current = None
        if previous is not None and current is not None:
            pairs.add((previous, current))
        previous = current
    return pairs


def _share_a_pair(query: str, text: str) -> bool:
    """True when two key words stand side by side, in the same order, in both texts."""
    return bool(_key_word_pairs(query) & _key_word_pairs(text))


def materially_related(passage: Dict[str, Any], query: str, *, long_rule: bool = True) -> bool:
    """True when the reference (its title, text or excerpt) is about the proposal, not merely sharing a word.

    `long_rule=False` is for news: it skips the stricter rule for long briefs, which was chosen for archive briefs only
    (CHANGELOG 10.38.0; Codex review 20 Dec 2026). News that shares too few words still counts when two of them stand
    side by side in both, as in "European Council" (proposal 134, owner 2 Jan 2027: "Yes, build 134"). A long question
    asks for up to four shared words, and in the vote of 2 Jan all 120 news items were left out."""
    proposal = key_words(query)
    if not proposal:
        return True  # nothing to compare with: keep it
    text = " ".join(str(passage.get(field) or "") for field in ("title", "text", "excerpt"))
    passage_words = key_words(text)
    shared = proposal & passage_words
    needed = material_threshold(query)
    if not long_rule:
        return len(shared) >= needed or _share_a_pair(query, text)
    if len(shared) < needed:
        return False
    if len(passage_words) < LONG_BRIEF_KEY_WORDS or len(shared) >= min(len(proposal), max(needed, LONG_BRIEF_MIN)):
        return True
    return _share_a_pair(query, text)


def left_out_sentence(counts: Dict[str, Any] | None) -> str:
    """How many background references and news items were not given to the voters because they were not about the
    proposal (10.17.0), as one sentence for the saved report and the cable; empty when there were none."""
    counts = counts if isinstance(counts, dict) else {}
    parts = []
    for key, one, many in (("references", "background reference", "background references"),
                           ("news", "news item", "news items")):
        try:
            number = int(counts.get(key) or 0)
        except (TypeError, ValueError):
            number = 0
        if number > 0:
            parts.append(f"{number} {one if number == 1 else many}")
    return "Left out as not about the proposal: " + " and ".join(parts) + "." if parts else ""


def news_read_sentence(read: Any) -> str:
    """Which voters could not read all the news found for them, because it did not fit in their prompt (proposal 128,
    owner 1 Jan 2027: "Yes, build 128"). Empty when all of it fitted, and for a vote saved before 10.50.0."""
    parts = []
    for agent, counts in (read.items() if isinstance(read, dict) else ()):
        try:
            found, seen = int(counts["news_found"]), int(counts["news_read"])
        except (TypeError, ValueError, KeyError):
            continue
        if 0 <= seen < found:
            parts.append(f"{agent} read {seen} of {found} news item{'' if found == 1 else 's'}; the rest did not fit.")
    return " ".join(parts)


# What the system log keeps of each passage left out (10.9.1, Gemini's idea 4, owner: "add Gemini's idea 4, log
# the left-out passages", 2 Dec 2026): enough to judge later whether the two-word rule is too strict.
LEFT_OUT_TITLE_CHARS = 120
LEFT_OUT_LOGGED = 8


def left_out_record(passage: Dict[str, Any], query: str) -> Dict[str, Any]:
    """A short record of a passage left out: where it came from, its title (or its first words, for an earlier
    vote, which has no title) and the key words it did share with the proposal."""
    title = " ".join(str(passage.get("title") or passage.get("text") or "").split())
    if len(title) > LEFT_OUT_TITLE_CHARS:
        title = title[:LEFT_OUT_TITLE_CHARS - 3].rstrip() + "..."
    return {"source": str(passage.get("source", "")), "title": title,
            "shared": sorted(shared_key_words(passage, query))}
