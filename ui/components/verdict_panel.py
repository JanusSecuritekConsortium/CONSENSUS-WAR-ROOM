from __future__ import annotations

import flet as ft

from core.models import Theme, TribunalResult
from core.voting.decision_points import decision_points
from ui.components.reasoning_stream import build_phase_timeline, build_reasoning_stream, convergence_bar_text
from ui.directorate import contrast_ratio
from ui.war_room_runtime import lifecycle_banner_label

VERDICT_PANEL_PADDING = 10
VERDICT_PANEL_SPACING = 1
VERDICT_TIMELINE_HEIGHT = 18
# TRIBUNAL VECTOR: one row per voter (proposal 67; owner, 19 Dec 2026: "Taller box"). It was 20 px, so only the
# first voter's vote showed. Three rows fit the panel's budget at 864 px high without taking room from other parts.
VERDICT_VECTOR_ROW_HEIGHT = 15
VERDICT_VECTOR_ROW_SPACING = 2
VERDICT_VECTOR_ROWS = 3
VERDICT_VECTOR_HEIGHT = VERDICT_VECTOR_ROWS * VERDICT_VECTOR_ROW_HEIGHT + (VERDICT_VECTOR_ROWS - 1) * VERDICT_VECTOR_ROW_SPACING
VERDICT_SYNTHESIS_MAX_LINES = 2
VERDICT_REASONING_HEIGHT = 26
VERDICT_HEADLINE_SIZE = 30
VERDICT_DECISION_LINES = 3  # of each kind; the saved report and the cable list them all
VERDICT_MIN_CONTRAST = 2.0  # below this a colour nearly vanishes on the panel (Arasaka's secondary: 1.05)


def _decision_rows(theme: Theme, result: TribunalResult | None) -> list[ft.Control]:
    """After an approval: what every approving voter required (SETTLED) and what the owner still decides (10.15.0).
    Nothing is added when there is neither, so other verdicts look as before."""
    points = decision_points(result) if result is not None else {}
    rows: list[ft.Control] = []
    for kind, title in (("settled", "SETTLED"), ("decide", "YOUR DECISION")):
        items = points.get(kind) or []
        if not items:
            continue
        rows.append(ft.Text(title, color=theme.primary_color, weight=ft.FontWeight.BOLD, size=12))
        rows.extend(ft.Text(f"- {item}", color=theme.text_color, size=11, selectable=True, max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS) for item in items[:VERDICT_DECISION_LINES])
        if len(items) > VERDICT_DECISION_LINES:
            rows.append(ft.Text(f"+{len(items) - VERDICT_DECISION_LINES} more in the saved report", size=10,
                                color=theme.muted_text or theme.secondary_color))
    return rows


def _confidence_color(theme: Theme, value: float) -> str:
    if value >= 0.75:
        return theme.primary_color
    if value >= 0.45:
        return theme.warning_color
    return theme.error_color


def _verdict_color(theme: Theme, verdict: str, confidence: float) -> str:
    normalized = verdict.upper()
    if normalized in {"APPROVE", "APPROVED"}:
        return theme.primary_color
    if normalized in {"DENY", "DENIED", "CAUTION", "ESCALATE", "ERROR"}:
        return theme.error_color
    if normalized in {"NO_CONSENSUS", "ABSTAIN", "DEADLOCK", "HUMAN_REVIEW_REQUIRED", "CONDITIONAL_APPROVAL"}:
        return theme.warning_color
    return _confidence_color(theme, confidence)


def _readable_secondary(theme: Theme) -> str:
    """Text drawn in the theme's secondary colour (the voter names in TRIBUNAL VECTOR since 10.27.1, "CONSENSUS LINK
    ACTIVE" and "No tribunal vote vector." since 10.28.1): that colour, unless it nearly vanishes on the panel
    (Arasaka's #1a1a1a on #151515); then the theme's own secondary text colour."""
    if contrast_ratio(theme.secondary_color, theme.surface_color) >= VERDICT_MIN_CONTRAST:
        return theme.secondary_color
    return theme.secondary_text or theme.text_color


def _vote_breakdown(theme: Theme, result: TribunalResult) -> ft.Control:
    rows = []
    name_color = _readable_secondary(theme)
    for key, vote in result.votes.items():
        labels = theme.monolith_labels.get(key, {"node": key})
        rows.append(
            ft.Container(
                ft.Row(
                    [
                        ft.Text(labels["node"], color=name_color, width=190, size=11, max_lines=1, no_wrap=True),
                        ft.Text(vote.vote.value, color=theme.accent_color, width=90, weight=ft.FontWeight.BOLD, size=11),
                        ft.Text(f"{vote.confidence:.0%}", color=theme.text_color, size=11),
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                height=VERDICT_VECTOR_ROW_HEIGHT,
                data={"role": "verdict_vote_row", "agent": key},
            )
        )
    return ft.Column(rows, spacing=VERDICT_VECTOR_ROW_SPACING)


def build_verdict_panel(
    theme: Theme,
    result: TribunalResult | None,
    current_proposal: str = "",
    lifecycle_state: str = "IDLE",
    synthesis_text: str = "",
    displayed_confidence: float | None = None,
    prior_decisions_used: int = 0,
    context_summary: str = "",
    cursor_visible: bool = True,
    consensus_locked: bool = False,
    lifecycle_events: list[dict[str, object]] | None = None,
    reasoning_events: list[str] | None = None,
    convergence_percent: float = 0.0,
    phase_durations: dict[str, float] | None = None,
) -> ft.Control:
    if result is None:
        verdict = f"AWAITING PROPOSAL {'_' if cursor_visible else ' '}"
        confidence_value = displayed_confidence or 0.0
        confidence = "--"
        reason = synthesis_text or "NO ACTIVE PROPOSAL\nTRIBUNAL READY FOR DELIBERATION\nALL MONOLITHS SYNCHRONIZED"
        votes = ft.Text("No tribunal vote vector.", color=_readable_secondary(theme), font_family=theme.font_family, size=11)
    else:
        verdict = f"{result.verdict.value}{'_' if cursor_visible and not consensus_locked else ''}"
        confidence_value = result.confidence if displayed_confidence is None else displayed_confidence
        confidence = f"{confidence_value:.0%}"
        reason = synthesis_text or result.reason
        votes = _vote_breakdown(theme, result)
    lock_text = "[CONSENSUS LOCKED]" if consensus_locked else "CONSENSUS LINK ACTIVE"
    banner = lifecycle_banner_label(lifecycle_state, consensus_locked=consensus_locked)
    confidence_color = _confidence_color(theme, confidence_value)
    verdict_color = _verdict_color(theme, result.verdict.value, confidence_value) if result is not None else theme.primary_color
    banner_color = verdict_color if result is not None else theme.primary_color
    event_stream = lifecycle_events or []
    reasoning_stream = reasoning_events or []
    convergence = max(convergence_percent, confidence_value if result is not None else 0.0)
    return ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("ARBITER VERDICT", color=theme.primary_color, weight=ft.FontWeight.BOLD),
                        ft.Text("LIVE", color=theme.accent_color, font_family=theme.font_family),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Container(
                    ft.Text(banner, color=banner_color, weight=ft.FontWeight.BOLD, size=12, font_family=theme.font_family),
                    padding=ft.padding.symmetric(horizontal=8, vertical=4),
                    border=ft.border.all(1, banner_color),
                    bgcolor=theme.background_color,
                ),
                ft.Text(f"LIFECYCLE: {lifecycle_state}", color=theme.primary_color, weight=ft.FontWeight.BOLD, size=12),
                ft.Container(
                    build_phase_timeline(theme, lifecycle_state, event_stream),
                    height=VERDICT_TIMELINE_HEIGHT,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    data={"role": "verdict_phase_timeline"},
                ),
                ft.Text(
                    f"CURRENT: {current_proposal or '--'}",
                    color=theme.text_color,
                    size=12,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(verdict, color=verdict_color, weight=ft.FontWeight.BOLD, size=VERDICT_HEADLINE_SIZE),
                ft.Text(lock_text, color=theme.primary_color if consensus_locked else _readable_secondary(theme), size=11, font_family=theme.font_family),
                ft.Row(
                    [
                        ft.Text("CONVERGENCE", color=theme.primary_color, width=140, size=11, weight=ft.FontWeight.BOLD),
                        ft.Text(convergence_bar_text(convergence), color=theme.accent_color, font_family=theme.font_family, size=11),
                    ],
                    spacing=8,
                ),
                ft.Row(
                    [
                        ft.Text(f"CONFIDENCE: {confidence}", color=theme.text_color, width=140),
                        ft.ProgressBar(value=confidence_value, color=confidence_color, bgcolor=theme.background_color, expand=True),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Text("TRIBUNAL VECTOR", color=theme.primary_color, weight=ft.FontWeight.BOLD, size=12),
                ft.Container(
                    votes,
                    height=VERDICT_VECTOR_HEIGHT,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    data={"role": "verdict_vote_vector"},
                ),
                ft.Text("ARBITER SYNTHESIS", color=theme.primary_color, weight=ft.FontWeight.BOLD, size=12),
                ft.Text(
                    reason,
                    color=theme.text_color,
                    selectable=True,
                    max_lines=VERDICT_SYNTHESIS_MAX_LINES,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                *_decision_rows(theme, result),
                ft.Text("REASONING STATE", color=theme.primary_color, weight=ft.FontWeight.BOLD, size=12),
                ft.Container(
                    build_reasoning_stream(theme, reasoning_stream, max_lines=4),
                    height=VERDICT_REASONING_HEIGHT,
                    clip_behavior=ft.ClipBehavior.HARD_EDGE,
                    data={"role": "verdict_reasoning_stream"},
                ),
                ft.Text(f"Context used: {prior_decisions_used} prior decisions", color=theme.secondary_text or theme.secondary_color, size=11),
                ft.Text(
                    context_summary or "No retrieved context.",
                    color=theme.muted_text or theme.secondary_color,
                    size=10,
                    selectable=True,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=VERDICT_PANEL_SPACING,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=VERDICT_PANEL_PADDING,
        border=ft.border.all(2, theme.primary_color),
        bgcolor=theme.surface_color,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        data={"role": "arbiter_verdict_panel"},
    )
