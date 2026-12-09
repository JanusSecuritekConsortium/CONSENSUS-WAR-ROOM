"""Anniversary editions of the start-up screen (10.23.0, owner 2026-12-09).

On a few dates the start-up screen becomes an edition of its own: New Year (1 January, Janus theme, the god of
beginnings facing both years), CONSENSUS's anniversary (28 April, EVA theme: it was conceived on 28 April 2025 as a
MAGI of its own, three minds that decide by two-thirds) and the Commander's birthday (Military theme). An edition
puts a banner under the key line, its own lines before the loading bar, and its own greeting in the Drake ship
computer's voice (voice/boot_greeting.py).

When the start-up theme is RANDOM the date also picks the edition's theme; a theme the operator chose stays, and
the edition shows on it.

The owner's own dates are kept outside Git, so a personal date never reaches the public repository: a JSON object
{"MM-DD": "edition or theme"} in .local/boot-surprise-dates.json of the checkout (CONSENSUS.exe runs from the
checkout's dist folder). The Commander's birthday is set only there. A date naming a theme shows that theme
without an edition.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

CONCEIVED = date(2025, 4, 28)
# The first vote on record, from the system's first version (decision_history_genesis.json).
FIRST_VOTE = ("27 MAY 2025", "AUTHORIZE EMERGENCY PROTOCOL ALPHA-7?", "DEADLOCK")
LOCAL_DATES_FILE = "boot-surprise-dates.json"


@dataclass(frozen=True)
class Edition:
    key: str
    theme: str
    greeting: str  # said in the Drake ship computer's voice as the Enter prompt appears


EDITIONS = {
    "new_year": Edition("new_year", "janus", "Happy New Year, Commander."),
    "anniversary": Edition("anniversary", "eva", "Happy anniversary. CONSENSUS was conceived on this day."),
    "birthday": Edition("birthday", "military", "Happy birthday, Commander."),
}
BUILT_IN_DATES = {(1, 1): "new_year", (4, 28): "anniversary"}


@dataclass(frozen=True)
class Surprise:
    theme: str
    edition: str | None = None


@dataclass(frozen=True)
class EditionScreen:
    """What an edition adds to the screen: banner lines under the key line, lines before the loading bar."""

    key: str
    banner: tuple[str, ...]
    lines: tuple[str, ...]


def local_dates_path() -> Path:
    from core.paths import SYSTEM_ROOT, is_frozen_runtime

    return (SYSTEM_ROOT.parent if is_frozen_runtime() else SYSTEM_ROOT) / ".local" / LOCAL_DATES_FILE


def surprise_dates(path: Path | None = None) -> dict[tuple[int, int], Surprise]:
    """The built-in dates with the owner's own from the local file; a date or name it cannot read is skipped."""
    from ui.themes.catalog import get_gui_theme_key, get_gui_theme_options

    dates = {day: Surprise(EDITIONS[name].theme, name) for day, name in BUILT_IN_DATES.items()}
    try:
        own = json.loads((path or local_dates_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dates
    if not isinstance(own, dict):
        return dates
    themes = {theme.key for theme in get_gui_theme_options()}
    for day, name in own.items():
        match = re.fullmatch(r"(\d{1,2})-(\d{1,2})", str(day).strip())
        if not match or not isinstance(name, str):
            continue
        key = name.strip().lower().replace(" ", "_").replace("-", "_")
        if key in EDITIONS:
            dates[(int(match[1]), int(match[2]))] = Surprise(EDITIONS[key].theme, key)
        elif get_gui_theme_key(name) in themes:
            dates[(int(match[1]), int(match[2]))] = Surprise(get_gui_theme_key(name))
    return dates


def surprise_for(today: date, dates: dict[tuple[int, int], Surprise] | None = None) -> Surprise | None:
    return (surprise_dates() if dates is None else dates).get((today.month, today.day))


def _real_votes(records: Iterable[dict[str, Any]]) -> list[tuple[date, str]]:
    votes = []
    for record in records:
        if not isinstance(record, dict) or record.get("simulation"):
            continue
        try:
            moment = datetime.fromisoformat(str(record.get("timestamp", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        votes.append((moment.date(), str(record.get("verdict") or "").upper()))
    return votes


VERDICT_GROUPS = (  # the words ARBITER's verdicts use, grouped as the edition counts them
    ("APPROVED", ("APPROV",)),
    ("DENIED", ("DENY", "DENIED", "REJECT")),
    ("ESCALATED", ("ESCALAT", "HUMAN_REVIEW")),
    ("NO CONSENSUS", ("NO_CONSENSUS", "DEADLOCK")),
)


def _tally(verdicts: list[str]) -> str:
    """How the votes ended, such as "482 APPROVED, 2 ESCALATED, 429 NO CONSENSUS"."""
    counts = {label: sum(verdict.startswith(starts) for verdict in verdicts) for label, starts in VERDICT_GROUPS}
    other = len(verdicts) - sum(counts.values())
    parts = [f"{count} {label}" for label, count in counts.items() if count] + ([f"{other} OTHER"] if other else [])
    return ", ".join(parts)


def _review(heading: str, verdicts: list[str]) -> tuple[str, ...]:
    if not verdicts:
        return (f"{heading}: NO VOTES RECORDED",)
    return (f"{heading}: {len(verdicts)} VOTES", f"  {_tally(verdicts)}")


def _ordinal(number: int) -> str:
    suffix = "TH" if 10 <= number % 100 <= 20 else {1: "ST", 2: "ND", 3: "RD"}.get(number % 10, "TH")
    return f"{number}{suffix}"


def edition_screen(key: str, today: date, records: Iterable[dict[str, Any]] | None = None) -> EditionScreen:
    """The edition's lines for today, with real figures from the decision history (the War Room's own, which keeps
    its last 1000 votes)."""
    if records is None:
        from core.analytics.decision_metrics import load_decisions
        from core.paths import HISTORY_PATH

        records = load_decisions(HISTORY_PATH)
    votes = _real_votes(records)
    year = today.year
    if key == "new_year":
        past = [verdict for day, verdict in votes if day.year == year - 1]
        return EditionScreen(key, ("JANUS NEW YEAR EDITION", f"FACING {year - 1}  ||  FACING {year}"), (
            *_review(f"{year - 1} IN REVIEW", past),
            f"THE PRIMARY FACE CLOSES {year - 1}. THE COUNTERPART FACE OPENS {year}.",
            "HAPPY NEW YEAR, COMMANDER.",
        ))
    if key == "anniversary":
        years = year - CONCEIVED.year
        since = date(year - 1, CONCEIVED.month, CONCEIVED.day)
        recent = [verdict for day, verdict in votes if since <= day < today]
        first_day, first_question, first_verdict = FIRST_VOTE
        return EditionScreen(key, (
            "CONSENSUS ANNIVERSARY EDITION",
            f"CONCEIVED 28 APRIL 2025  -  {_ordinal(max(1, years))} ANNIVERSARY",
        ), (
            "ORIGIN: A MAGI OF ITS OWN. THREE MINDS, AND TWO-THIRDS DECIDE.",
            f'FIRST VOTE: {first_day}, "{first_question}" - {first_verdict}',
            *_review("SINCE THE LAST ANNIVERSARY", recent),
            "HAPPY ANNIVERSARY, CONSENSUS.",
        ))
    if key == "birthday":
        return EditionScreen(key, ("EXCOMM COMMANDER'S DAY", "ALL MONOLITHS STAND AT ATTENTION"), (
            "RATIONALIS : ANOTHER ORBIT OF THE SUN COMPLETED. TRAJECTORY NOMINAL.",
            "AETERNUM   : FORECAST FOR TODAY: CAKE. CONFIDENCE 0.99.",
            "BELLATOR   : TWENTY-ONE GUN SALUTE FIRED. NO CASUALTIES.",
            "ARBITER    : VERDICT UNANIMOUS. HAPPY BIRTHDAY, COMMANDER.",
        ))
    raise ValueError(f"Unknown edition: {key}")
