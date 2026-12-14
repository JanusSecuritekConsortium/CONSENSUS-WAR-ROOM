"""How each theme dresses LIVE DELIBERATION (10.12.0, owner, 3 Dec 2026: "make live deliberation visually
distinctive ... also thematically", built from the mock-up the owner approved).

Each theme has its own words for the rounds, the parts of an answer, the votes and the verdict; a colour for each
voter, used on its board panel and on its answers; a hazard-stripe frame in the theme's colours (the owner liked the
Helldivers margin best, so every theme gets one); and a small mark on each answer card. Only words and looks change:
what a voter said is shown in full, and a themed vote word always has the plain English vote beside it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

import flet as ft
import flet.canvas as cv

from config.names import AETERNUM, BELLATOR, RATIONALIS

# Labels every theme shares for the less common parts of an answer.
COMMON_SECTIONS = {
    "change_condition": "WOULD CHANGE IF",
    "assumption": "ASSUMPTION",
    "review": "REVIEW REQUESTED",
    "revision": "DECISION REVISION",
    "unresolved": "UNRESOLVED",
    "suggestion": "SUGGESTION (OPTIONAL)",
}
PLAIN_SECTIONS = {"claim": "CLAIM", "evidence": "EVIDENCE", "objection": "STRONGEST OBJECTION", "risk": "RISK",
                  "condition": "CONDITION"}
PLAIN_PHASES = {"assessment": "ASSESSMENT", "critique": "CRITIQUE", "revision": "REVISION"}
ORDINALS = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH", "NINTH", "TENTH"]
KANJI = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


@dataclass(frozen=True)
class DeliberationStyle:
    tag: str                                   # the line beside the window title
    round_format: str                          # {n}, {n2}, {ordinal}, {kanji}, {phase}
    phases: Dict[str, str]
    sections: Dict[str, str]                   # claim, evidence, objection, risk, condition
    votes: Dict[str, Optional[str]]            # approve, deny, hold: the theme's word; None keeps the English
    working: str                               # a board panel whose voter is still answering
    busy: str                                  # the RESOLUTION box while the vote runs
    motion: str
    resolution: str
    verdict_title: str
    speaking: str                              # before the name of the voter writing now
    changed: str                               # a voter changed its vote
    voter_colors: Dict[str, str]
    stripe: str                                # the frame's stripe colour; the other stripe is the background
    card_mark: str = ""                        # cut, cut2, double, stripe, memo, split
    header: str = "plain"                      # plain, alert (red band), bar (red bar on the left)
    clock: str = "plain"                       # plain, dtg, imperial, set, memo
    extra_sections: Dict[str, str] = field(default_factory=dict)
    repair: str = "REPAIR"                     # 10.30.0: a voter whose refused answer or failed model is repaired

    def section(self, kind: str) -> str:
        return (self.sections.get(kind) or self.extra_sections.get(kind) or COMMON_SECTIONS.get(kind)
                or PLAIN_SECTIONS.get(kind) or kind.replace("_", " ").upper())


JAPANESE_VOTES = {"approve": "承認", "deny": "否定", "hold": "保留"}
JAPANESE_SECTIONS = {"claim": "主張 CLAIM", "evidence": "根拠 EVIDENCE", "objection": "反論 OBJECTION",
                     "risk": "危険 RISK", "condition": "条件 CONDITION"}

STYLES: Dict[str, DeliberationStyle] = {
    "military": DeliberationStyle(
        tag="SITREP // LIVE FEED", round_format="PHASE {n} · {phase}",
        phases={"assessment": "INITIAL ASSESSMENT", "critique": "CROSS-EXAMINATION", "revision": "REVISED ESTIMATE"},
        sections={"claim": "BOTTOM LINE", "evidence": "INTEL", "objection": "COUNTER-ARGUMENT", "risk": "THREAT",
                  "condition": "REQUIREMENT"},
        votes={"approve": None, "deny": None, "hold": None}, working="DELIBERATING", busy="DELIBERATING",
        motion="MOTION", resolution="RESOLUTION", verdict_title="COMMAND DECISION", speaking="TRANSMITTING:",
        changed="POSITION CHANGED", voter_colors={AETERNUM: "#39ff14", RATIONALIS: "#b9a4ff", BELLATOR: "#f0f0f0"},
        stripe="#ffbf00", card_mark="cut", clock="dtg", repair="COMSEC BREACH"),
    "eva": DeliberationStyle(
        tag="審議中 DELIBERATING", round_format="第{kanji}審 · {phase}", phases=PLAIN_PHASES,
        sections=JAPANESE_SECTIONS, votes=JAPANESE_VOTES, working="審議中", busy="審議中  DELIBERATING",
        motion="提訴  MOTION", resolution="決議  RESOLUTION", verdict_title="決議 RESOLUTION",
        speaking="演算中 COMPUTING:", changed="判断変更 VOTE CHANGED",
        voter_colors={AETERNUM: "#00d5ff", RATIONALIS: "#c38cff", BELLATOR: "#fff2df"}, stripe="#ff8a00",
        card_mark="cut2", repair="修復作業中"),
    "nerv": DeliberationStyle(
        tag="INTERLOCK ENGAGED", round_format="SEQUENCE {n2} · {phase}", phases=PLAIN_PHASES,
        sections={"claim": "CLAIM", "evidence": "EVIDENCE", "objection": "OBJECTION", "risk": "ALERT",
                  "condition": "CONDITION"},
        votes=JAPANESE_VOTES, working="審議中", busy="審議中  DELIBERATING", motion="提訴  MOTION",
        resolution="決議  RESOLUTION", verdict_title="MAGI 決議 FINAL", speaking="ANALYSING:", changed="VOTE CHANGED",
        voter_colors={AETERNUM: "#ffffff", RATIONALIS: "#7fd4ff", BELLATOR: "#c38cff"}, stripe="#ff1f1f",
        header="alert", repair="修復作業中"),
    "wh40k": DeliberationStyle(
        tag="+++ COGITATION IN PROGRESS +++", round_format="{ordinal} LITANY · {phase}",
        phases={"assessment": "ASSESSMENT", "critique": "DISPUTATION", "revision": "REVISION"},
        sections={"claim": "THESIS", "evidence": "DATA-RELIC", "objection": "COUNTER-DOCTRINE", "risk": "PERIL",
                  "condition": "STRICTURE"},
        votes={"approve": "SANCTIONED", "deny": "CONDEMNED", "hold": "DEFERRED"}, working="COGITATING",
        busy="COGITATING", motion="PETITION", resolution="JUDGEMENT",
        verdict_title="+++ JUDGEMENT OF THE TRIBUNAL +++", speaking="THE COGITATOR SPEAKS:",
        changed="POSITION RECANTED", voter_colors={AETERNUM: "#fff1b8", RATIONALIS: "#9fc5e8", BELLATOR: "#a3b18a"},
        stripe="#ffcc4d", card_mark="double", clock="imperial", repair="SCRAPCODE PURGE"),
    "helldivers": DeliberationStyle(
        tag="DEMOCRACY IN SESSION", round_format="{phase} · ROUND {n}",
        phases={"assessment": "BRIEFING", "critique": "DEBRIEF", "revision": "REVISED ORDERS"},
        sections={"claim": "POSITION", "evidence": "FIELD INTEL", "objection": "DISSENT (LOGGED)", "risk": "HAZARD",
                  "condition": "REQUIREMENT"},
        votes={"approve": "FOR LIBERTY", "deny": "DENIED", "hold": "UNDER REVIEW"}, working="DELIBERATING",
        busy="IN SESSION", motion="PROPOSED DIRECTIVE", resolution="DEMOCRATIC OUTCOME",
        verdict_title="OFFICIAL DECISION OF SUPER EARTH", speaking="INCOMING TRANSMISSION:",
        changed="OPINION CORRECTED", voter_colors={AETERNUM: "#2da1ff", RATIONALIS: "#f5f5f5", BELLATOR: "#a9d8ff"},
        stripe="#ffd100", card_mark="stripe", clock="set", repair="SIGNAL JAMMED"),
    "arasaka": DeliberationStyle(
        tag="EXECUTIVE SESSION · CONFIDENTIAL", round_format="AGENDA ITEM {n} · {phase}",
        phases={"assessment": "POSITION PAPERS", "critique": "REBUTTALS", "revision": "FINAL POSITIONS"},
        sections={"claim": "POSITION", "evidence": "SUPPORTING DATA", "objection": "DISSENT", "risk": "LIABILITY",
                  "condition": "TERMS"},
        votes={"approve": "RATIFIED", "deny": "VETOED", "hold": "TABLED"}, working="DELIBERATING",
        busy="IN SESSION", motion="AGENDA", resolution="RESOLUTION", verdict_title="BOARD RESOLUTION",
        speaking="DIVISION REPORTING:", changed="POSITION REVISED",
        voter_colors={AETERNUM: "#f5f5f5", RATIONALIS: "#8a8a8a", BELLATOR: "#c9a96e"}, stripe="#ff1f2d",
        card_mark="memo", header="bar", clock="memo", repair="ICE BREACH"),
    "janus": DeliberationStyle(
        tag="TWO FACES · ONE VERDICT", round_format="{phase} · ROUND {n}",
        phases={"assessment": "FIRST FACE", "critique": "OTHER FACE", "revision": "CONVERGENCE"},
        sections={"claim": "CLAIM", "evidence": "EVIDENCE", "objection": "THE OTHER SIDE", "risk": "EXPOSURE",
                  "condition": "CONDITION"},
        votes={"approve": "ENDORSE", "deny": "OPPOSE", "hold": "WATCH"}, working="WEIGHING", busy="WEIGHING",
        motion="QUESTION", resolution="FINDING", verdict_title="CONSORTIUM FINDING", speaking="SIGNAL FROM",
        changed="SIDE CHANGED", voter_colors={AETERNUM: "#ff58e3", RATIONALIS: "#7fd4ff", BELLATOR: "#ffffff"},
        stripe="#ff58e3", card_mark="split", repair="INTEGRITY FAULT"),
}
JANUS_COLD = "#7fd4ff"   # the second face of the Janus cards
SEAL_RED = "#8b1a1a"     # the WH40K purity seal
ALERT_RED = "#b11226"    # the NERV header band


def style_for(theme) -> DeliberationStyle:
    """The theme's style; a theme without one gets plain English words and the theme's own colours."""
    known = STYLES.get(getattr(theme, "key", ""))
    if known is not None:
        return known
    return DeliberationStyle(
        tag="LIVE FEED", round_format="ROUND {n} · {phase}", phases=PLAIN_PHASES, sections=PLAIN_SECTIONS,
        votes={"approve": None, "deny": None, "hold": None}, working="DELIBERATING", busy="DELIBERATING",
        motion="MOTION", resolution="RESOLUTION", verdict_title="VERDICT", speaking="NOW ANSWERING:",
        changed="VOTE CHANGED",
        voter_colors={AETERNUM: getattr(theme, "primary_color", "#ffffff"),
                      RATIONALIS: getattr(theme, "accent_color", "#ffffff"),
                      BELLATOR: getattr(theme, "text_color", "#ffffff")},
        stripe=getattr(theme, "warning_color", "#ffbf00"))


def voter_color(theme, agent: str) -> str:
    return style_for(theme).voter_colors.get(str(agent or "").upper(), getattr(theme, "text_color", "#ffffff"))


def vote_word(style: DeliberationStyle, kind: str, english: str) -> str:
    """The theme's word for an approve, deny or hold vote; any other state keeps its English word."""
    if kind == "working":
        return style.working
    return style.votes.get(kind) or english


def round_label(style: DeliberationStyle, round_number, phase: str) -> str:
    try:
        number = int(round_number)
    except (TypeError, ValueError):
        number = 0
    name = style.phases.get(str(phase).lower()) or str(phase).upper()
    return style.round_format.format(
        n=number, n2=f"{number:02d}", phase=name,
        ordinal=ORDINALS[number - 1] if 1 <= number <= len(ORDINALS) else f"#{number}",
        kanji=KANJI[number - 1] if 1 <= number <= len(KANJI) else str(number))


def clock_text(style: DeliberationStyle, timestamp) -> str:
    """When an answer arrived, written the theme's way; a time that cannot be read is shown as it is."""
    try:
        moment = datetime.fromisoformat(str(timestamp))
    except (TypeError, ValueError):
        return str(timestamp or "")
    if style.clock == "dtg":   # military date-time group, J = local time
        return f"DTG {moment:%d%H%M}J {MONTHS[moment.month - 1]} {moment:%y}"
    if style.clock == "imperial":
        start = datetime(moment.year, 1, 1)
        days = (datetime(moment.year + 1, 1, 1) - start).total_seconds()
        fraction = min(999, int((moment - start).total_seconds() / days * 1000))
        return f"0 {fraction:03d} {moment.year % 1000:03d}.M{moment.year // 1000 + 1}"
    if style.clock == "set":
        return f"{moment:%H:%M} SET"
    if style.clock == "memo":
        return f"MEMO {moment:%y%m%d}-{moment:%H%M}"
    return f"{moment:%H:%M:%S}"


def stripe_gradient(theme, width: Optional[float], height: Optional[float], period: float = 24) -> ft.LinearGradient:
    """Diagonal hazard stripes for a frame of about width x height pixels: the theme's stripe colour on its
    background. The gradient repeats every `period` pixels along a 45-degree line."""
    width = max(float(width or 0) or 1400.0, 200.0)
    height = max(float(height or 0) or 800.0, 200.0)
    step = period / math.sqrt(2)
    color = style_for(theme).stripe
    dark = getattr(theme, "background_color", "#000000")
    return ft.LinearGradient(begin=ft.alignment.Alignment(-1, -1),
                             end=ft.alignment.Alignment(-1 + 2 * step / width, -1 + 2 * step / height),
                             colors=[color, color, dark, dark], stops=[0.0, 0.5, 0.5, 1.0],
                             tile_mode=ft.GradientTileMode.REPEATED)


def stripe_strip(theme, height: float = 7, length: float = 2400) -> ft.Container:
    """A thin band of hazard stripes across the top of a card (the Helldivers mark)."""
    color, dark = style_for(theme).stripe, getattr(theme, "background_color", "#000000")
    shapes: List[cv.Shape] = []
    x = -height
    while x < length:
        shapes.append(cv.Path([cv.Path.MoveTo(x, height), cv.Path.LineTo(x + height, 0),
                               cv.Path.LineTo(x + 2 * height, 0), cv.Path.LineTo(x + height, height), cv.Path.Close()],
                              paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL)))
        x += 2.6 * height
    # The width matters: without one the band took no width and the stripes never showed (10.12.2). The window
    # trims it to the card's width.
    return ft.Container(cv.Canvas(shapes=shapes, height=height), width=length, height=height, bgcolor=dark,
                        clip_behavior=ft.ClipBehavior.HARD_EDGE, data={"role": "card_stripe"})
