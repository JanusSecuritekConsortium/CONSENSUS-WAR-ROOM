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
para como esta este estos estas pero porque cuando donde debo debemos deberia deberiamos hacer tiene tener sobre
entre desde hasta todo todos toda todas cada mismo misma otro otra otros otras mucho mucha poco poca ahora solo
tambien seria puede pueden semana semanas meses anos equipo
""".split())


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[:-len(suffix)]
            break
    if len(word) >= 4 and word[-1] == word[-2] and word[-1] not in "aeiou":
        word = word[:-1]  # labelled, stopped
    return word.rstrip("e")[:6]


def key_words(text: Any) -> Set[str]:
    """The subject words of a text: lower case, accents removed, common words left out, crudely stemmed so that
    cable/cables, label/labelling and move/moved/moving meet."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return {_stem(word) for word in re.findall(r"[a-z]{4,}", plain) if word not in COMMON}


def about_the_proposal(passage: Dict[str, Any], query: str) -> bool:
    """True when the passage (its title and text) shares enough key words with the proposal."""
    proposal = key_words(query)
    if not proposal:
        return True  # nothing to compare with: keep the old behaviour
    shared = proposal & key_words(f"{passage.get('title', '')} {passage.get('text', '')}")
    return len(shared) >= min(2, len(proposal))
