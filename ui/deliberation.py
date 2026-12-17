"""Live view of the structured, public assessments emitted by the tribunal.

Since 10.12.0 each answer is a card in its voter's colour, with a vote badge, labelled parts, the theme's words and
marks (ui/components/deliberation_style.py), a line when a voter changes its vote, dividers between rounds and a
verdict banner at the end. The header and the "now answering" line above the cards are built here too."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import flet as ft
import flet.canvas as cv

from config.names import TRIBUNAL_AGENT_IDS
from core.models import Vote
from core.public_text import public_text
from ui.components.deliberation_board import PULSE_SECONDS, fill_color, status_words
from ui.components.deliberation_style import (ALERT_RED, JANUS_COLD, SEAL_RED, DeliberationStyle, clock_text,
                                              round_label, stripe_strip, style_for, voter_color)


def assessment_record(vote: Vote, round_number: int, phase: str, *, simulation: bool = False) -> dict:
    """Allowlist output fields; omit prompts, context and raw provider responses."""
    lines = []
    if vote.validation_errors:
        lines.append("Assessment unavailable: the response failed validation. Review local diagnostics.")
    else:
        lines.append(public_text(vote.reasoning))
        argument = vote.argument or {}
        for key, label in (("claim", "Claim"), ("strongest_objection", "Strongest objection"),
                           ("change_condition", "Would change decision if")):
            if argument.get(key):
                lines.append(f"{label}: {public_text(argument[key])}")
        for evidence in argument.get("evidence", []) or []:
            if isinstance(evidence, dict):
                lines.append(f"Evidence stated by model [{public_text(evidence.get('source'))}]: {public_text(evidence.get('detail'))}")
        for assumption in argument.get("assumptions", []) or []:
            lines.append(f"Assumption: {public_text(assumption)}")
        for peer in vote.peer_responses:
            lines.append(f"{public_text(peer.get('stance'))} {public_text(peer.get('peer'))}: {public_text(peer.get('reason'))}")
        for key, label in (("vote_change_reason", "Decision revision"), ("review_reason", "Review requested")):
            if getattr(vote, key):
                lines.append(f"{label}: {public_text(getattr(vote, key))}")
        for values, label in ((vote.risks, "Risk"), (vote.conditions, "Condition"),
                              (vote.suggestions, "Suggestion (optional)"),
                              (vote.unresolved_disagreements, "Unresolved disagreement")):
            lines.extend(f"{label}: {public_text(value)}" for value in values)
    return {"agent_id": vote.node_key, "round": round_number, "phase": phase,
            "vote": vote.vote.value, "model": public_text(vote.model), "timestamp": vote.timestamp,
            "body": "\n\n".join(line for line in lines if line), "simulation": simulation,
            # 10.12.0: the same public text in labelled parts, so the card can show each part on its own.
            "parts": assessment_parts(vote),
            "confidence": vote.confidence, "backend": public_text(vote.backend),
            # For the voice buttons (10.0.0): which exact answer to read, and whether it passed validation.
            "valid": not vote.validation_errors,
            "record_id": f"{round_number}-{phase}-{vote.node_key}-{vote.timestamp}"}


def assessment_parts(vote: Vote) -> List[Dict[str, str]]:
    """The answer's public parts in reading order: reasoning, claim, evidence, objection and the rest."""
    if vote.validation_errors:
        return [{"kind": "unavailable",
                 "text": "Assessment unavailable: the response failed validation. Review local diagnostics."}]
    parts: List[Dict[str, str]] = []
    def add(kind: str, value: Any, **extra: str) -> None:
        text = public_text(value) if value else ""
        if text:
            parts.append({"kind": kind, "text": text, **extra})
    add("reasoning", vote.reasoning)
    argument = vote.argument or {}
    add("claim", argument.get("claim"))
    for evidence in argument.get("evidence", []) or []:
        if isinstance(evidence, dict):
            add("evidence", evidence.get("detail") or evidence.get("quote"),
                source=public_text(evidence.get("source")) if evidence.get("source") else "",
                quote=public_text(evidence.get("quote")) if evidence.get("quote") else "")
    add("objection", argument.get("strongest_objection"))
    add("change_condition", argument.get("change_condition"))
    for assumption in argument.get("assumptions", []) or []:
        add("assumption", assumption)
    for peer in vote.peer_responses:
        if isinstance(peer, dict):
            add("peer", peer.get("reason") or peer.get("stance"), stance=public_text(peer.get("stance")) or "",
                peer=public_text(peer.get("peer")) or "")
    add("revision", vote.vote_change_reason)
    add("review", vote.review_reason)
    for values, kind in ((vote.risks, "risk"), (vote.conditions, "condition"), (vote.suggestions, "suggestion"),
                         (vote.unresolved_disagreements, "unresolved")):
        for value in values:
            add(kind, value)
    return parts


SPEAKING = {"preparing", "playing"}
STANCE_WORDS = {"support": "SUPPORTS", "challenge": "CHALLENGES", "accept": "ACCEPTS", "reject": "REJECTS"}
CARD_CORNER = 14  # the cut corner of the military and EVA cards


def node_title(theme, agent: str) -> str:
    """A voter as the theme names it, with its own name after: "TACTICAL OPERATIONS CENTER (BELLATOR)" (owner,
    3 Dec 2026: the names should follow the theme in LIVE DELIBERATION too)."""
    labels = (getattr(theme, "monolith_labels", None) or {}).get(agent) or {}
    node = str(labels.get("node") or "")
    return f"{node} ({agent})" if node and node != agent else str(agent)


def voice_controls(theme, key: str, status, on_speak, on_stop, label: str = "SPEAK") -> ft.Row:
    """A SPEAK (or STOP) button and the voice's current state for one answer."""
    state, message = status or ("", "")
    busy = state in SPEAKING
    button = ft.TextButton("STOP" if busy else label, on_click=(lambda _=None: on_stop()) if busy else (lambda _=None: on_speak(key)),
                           style=ft.ButtonStyle(color=theme.accent_color), height=28,
                           data={"role": "voice_button", "key": key})
    note = ft.Text(message, size=10, color=theme.secondary_text or theme.text_color, selectable=True,
                   font_family=theme.font_family, data={"role": "voice_status"})
    return ft.Row([button, note], spacing=8, wrap=True)


def _muted(theme) -> str:
    return theme.muted_text or theme.secondary_text or theme.text_color


def _text(theme, value, color=None, size=12, bold=False, selectable=True, **extra) -> ft.Text:
    return ft.Text(value, color=color or theme.text_color, size=size, selectable=selectable,
                   font_family=theme.font_family, weight=ft.FontWeight.BOLD if bold else None, **extra)


def vote_badge(theme, style: DeliberationStyle, vote: str) -> List[ft.Control]:
    """A filled badge with the vote in the theme's word, and the English vote beside it when the word differs."""
    kind, word, english = status_words(theme, vote)
    color = fill_color(theme, kind) or (theme.error_color if kind == "error" else _muted(theme))
    badge = ft.Container(_text(theme, word, theme.background_color, 11, True), bgcolor=color,
                         padding=ft.padding.symmetric(horizontal=8, vertical=1),
                         data={"role": "vote_badge", "kind": kind})
    return [badge] + ([_text(theme, english, _muted(theme), 10)] if word != english else [])


def invalid_badge(theme) -> List[ft.Control]:
    """A failed answer's badge: INVALID in the theme's error colour, the same word in every theme (10.12.3).

    A malformed answer is counted as ABSTAIN inside the engine; the tribunal board shows ERROR for it, so the card
    must not suggest a valid undecided vote either."""
    return [ft.Container(_text(theme, "INVALID", theme.background_color, 11, True), bgcolor=theme.error_color,
                         padding=ft.padding.symmetric(horizontal=8, vertical=1),
                         data={"role": "vote_badge", "kind": "invalid"})]


def round_divider(theme, style: DeliberationStyle, round_number, phase: str) -> ft.Container:
    return ft.Container(_text(theme, f"— {round_label(style, round_number, phase)} —", theme.primary_color, 12, True,
                              text_align=ft.TextAlign.CENTER),
                        alignment=ft.alignment.center, padding=ft.padding.only(top=8),
                        data={"role": "round_divider", "round": round_number, "phase": phase})


def _part(theme, style: DeliberationStyle, part: Dict[str, str]) -> ft.Control:
    kind, value = part.get("kind", ""), part.get("text", "")
    if kind == "reasoning":
        return _text(theme, value)
    if kind == "unavailable":
        return _text(theme, value, theme.warning_color)
    label = style.section(kind)
    if kind == "evidence":
        source = part.get("source") or "unnamed source"
        lines = [_text(theme, f"{label} · {source}", theme.accent_color, 10, True), _text(theme, value)]
        if part.get("quote") and part["quote"] != value:
            lines.append(_text(theme, f"“{part['quote']}”", theme.secondary_text or theme.text_color, 11))
        return ft.Container(ft.Column(lines, spacing=2), border=ft.border.all(1, _muted(theme)), padding=8,
                            data={"role": "card_part", "kind": kind})
    if kind == "risk":
        return ft.Row([ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=theme.warning_color, size=16),
                       ft.Column([_text(theme, label, theme.warning_color, 10, True), _text(theme, value)],
                                 spacing=2, expand=True)],
                      spacing=6, vertical_alignment=ft.CrossAxisAlignment.START, data={"role": "card_part", "kind": kind})
    if kind == "peer":
        peer = str(part.get("peer") or "").upper()
        color = voter_color(theme, peer) if peer in TRIBUNAL_AGENT_IDS else theme.text_color
        stance = str(part.get("stance") or "")
        chip = ft.Container(_text(theme, f"{STANCE_WORDS.get(stance.lower(), stance.upper())} {peer}".strip(), color, 10,
                                  True), border=ft.border.all(1, color),
                            padding=ft.padding.symmetric(horizontal=6, vertical=1), data={"role": "peer_chip"})
        return ft.Row([chip, _text(theme, value, expand=True)], spacing=8,
                      vertical_alignment=ft.CrossAxisAlignment.START, data={"role": "card_part", "kind": kind})
    return ft.Column([_text(theme, label, _muted(theme), 10, True), _text(theme, value)], spacing=2,
                     data={"role": "card_part", "kind": kind})


def _corner(theme, bottom: bool = False) -> ft.Row:
    """A band the card's corner is cut from: a small triangle in the colour behind the card."""
    size = CARD_CORNER
    points = [(0, size), (size, size), (size, 0)] if bottom else [(0, 0), (size, 0), (size, size)]
    triangle = cv.Path([cv.Path.MoveTo(*points[0]), *[cv.Path.LineTo(*p) for p in points[1:]], cv.Path.Close()],
                       paint=ft.Paint(color=theme.surface_color, style=ft.PaintingStyle.FILL))
    return ft.Row([ft.Container(expand=True), ft.Container(cv.Canvas([triangle], width=size, height=size),
                                                           width=size, height=size, data={"role": "card_corner"})],
                  spacing=0, height=size)


def _double_rule(theme) -> ft.Column:
    line = lambda: ft.Container(height=1, bgcolor=theme.primary_color)  # noqa: E731
    return ft.Column([line(), line()], spacing=2, data={"role": "card_rule"})


def assessment_card(theme, style: DeliberationStyle, record: Dict[str, Any], before: Optional[str],
                    voice: Dict[str, Any], on_speak=None, on_stop=None) -> ft.Container:
    """One answer: the voter's name in its colour, the vote badge, when it came, then its parts."""
    agent = str(record["agent_id"])
    color = voter_color(theme, agent)
    labels = (getattr(theme, "monolith_labels", None) or {}).get(agent) or {}
    node = str(labels.get("node") or agent)
    header: List[ft.Control] = [_text(theme, node, color, 13, True)]
    if node != agent:
        header.append(_text(theme, f"({agent})", _muted(theme), 10))
    header += vote_badge(theme, style, record["vote"]) if record.get("valid", True) else invalid_badge(theme)
    title: ft.Control = ft.Row(header, wrap=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)
    if style.card_mark == "double":
        # A wrapping row cannot hold a stretching spacer: the window drew the whole card as a grey box (10.12.2).
        # The seal sits in an ordinary row instead, beside the title that still wraps.
        seal = ft.Container(_text(theme, "+ PURITY SEAL +", "#fff1b8", 10, True), bgcolor=SEAL_RED,
                            padding=ft.padding.symmetric(horizontal=6, vertical=1), data={"role": "card_seal"})
        title = ft.Row([ft.Container(title, expand=True), seal], spacing=8,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER)
    rows: List[ft.Control] = []
    if style.card_mark == "stripe":
        rows.append(stripe_strip(theme))
    if style.card_mark == "memo":
        rows.append(_text(theme, "CONFIDENTIAL · INTERNAL USE ONLY", theme.primary_color, 10, True))
    if style.card_mark == "double":
        rows.append(_double_rule(theme))
    rows.append(title)
    rows.append(_text(theme, f"{clock_text(style, record.get('timestamp'))} · {record.get('model', '')}",
                      theme.secondary_text or theme.text_color, 10))
    parts = record.get("parts") or [{"kind": "reasoning", "text": record.get("body", "")}]
    changed = before is not None and before != record["vote"] and record.get("valid", True)
    if changed:
        reason = next((part["text"] for part in parts if part.get("kind") == "revision"), "")
        line: List[ft.Control] = [_text(theme, style.changed, theme.warning_color, 11, True)]
        line += vote_badge(theme, style, before) + [_text(theme, "→", theme.warning_color, 12, True)]
        line += vote_badge(theme, style, record["vote"])
        box = [ft.Row(line, wrap=True, spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        if reason:
            box.append(_text(theme, reason))
        rows.append(ft.Container(ft.Column(box, spacing=4), border=ft.border.all(1, theme.warning_color), padding=8,
                                 data={"role": "vote_change"}))
    for part in parts:
        if changed and part.get("kind") == "revision":
            continue
        rows.append(_part(theme, style, part))
    if on_speak and record.get("record_id"):
        rows.append(voice_controls(theme, record["record_id"], voice.get(record["record_id"]), on_speak, on_stop))
    if style.card_mark == "double":
        rows.append(_double_rule(theme))
    border = ft.border.only(left=ft.BorderSide(6, color),
                            right=ft.BorderSide(2, JANUS_COLD) if style.card_mark == "split" else None)
    data = {"role": "public_assessment", "agent": agent, "vote": record["vote"]}
    if style.card_mark in {"cut", "cut2"}:
        body = ft.Container(ft.Column(rows, spacing=6), padding=ft.padding.only(left=12, right=12, bottom=12))
        column = [_corner(theme), body] + ([_corner(theme, bottom=True)] if style.card_mark == "cut2" else [])
        return ft.Container(ft.Column(column, spacing=0), border=border, bgcolor=theme.background_color, data=data)
    return ft.Container(ft.Column(rows, spacing=6), padding=12, border=border, bgcolor=theme.background_color,
                        data=data)


def verdict_banner(theme, style: DeliberationStyle, result) -> ft.Container:
    """ARBITER's verdict at the end, filled in the verdict's colour, with the confidence as a bar."""
    verdict = str(getattr(result.verdict, "value", result.verdict) or "")
    kind, word, english = status_words(theme, verdict, verdict=True)
    fill = fill_color(theme, kind)
    ink = theme.background_color if fill else theme.text_color
    lines: List[ft.Control] = [_text(theme, f"ARBITER · {style.verdict_title}", ink, 11, True),
                               _text(theme, word, ink, 24, True)]
    if word != english:
        lines.append(_text(theme, english, ink, 11))
    confidence = getattr(result, "confidence", None)
    if isinstance(confidence, (int, float)):
        share = max(0.0, min(1.0, float(confidence)))
        lines += [_text(theme, f"CONFIDENCE {round(share * 100)}%", ink, 10, True),
                  ft.ProgressBar(value=share, color=ink, bgcolor=ft.Colors.with_opacity(0.25, ink), bar_height=8)]
    reason = public_text(getattr(result, "reason", "") or "")
    if reason:
        lines.append(_text(theme, reason, ink))
    return ft.Container(ft.Column(lines, spacing=4), bgcolor=fill or theme.surface_color, padding=14,
                        border=None if fill else ft.border.all(2, theme.accent_color),
                        data={"role": "verdict_banner", "kind": kind})


def build_speaking_line(theme, pending: Dict[str, Any], now: Optional[float] = None,
                        reduced_motion: bool = False) -> ft.Container:
    """Under the board: which voter is writing now, in its colour, gently pulsing (not with reduced motion)."""
    style = style_for(theme)
    rows = []
    for agent, turn in pending.items():
        color = voter_color(theme, agent)
        detail = str(turn).replace(" | ", " · ")
        rows.append(ft.Row([ft.Icon(ft.Icons.PLAY_ARROW, color=color, size=16),
                            _text(theme, f"{style.speaking} {node_title(theme, agent)} · {detail}…", color, 12,
                                  expand=True)], spacing=6))
    if not rows:
        return ft.Container(None, data={"role": "deliberation_speaking"})
    dim = now is not None and not reduced_motion and int(now / PULSE_SECONDS) % 2 == 0
    return ft.Container(ft.Container(ft.Column(rows, spacing=2), opacity=0.45 if dim else 1.0,
                                     data={"role": "speaking_pulse", "dim": dim}),
                        data={"role": "deliberation_speaking"})


def build_deliberation_header(theme, on_close, on_latest=None, on_inspect=None) -> ft.Container:
    """The window's title bar in the theme's style: its name, its tag line, LATEST and CLOSE."""
    style = style_for(theme)
    alert = style.header == "alert"
    light = "#ffffff"
    row: List[ft.Control] = [
        _text(theme, "LIVE DELIBERATION", light if alert else theme.primary_color, 14, True, selectable=False),
        _text(theme, theme.display_name, "#ffd0c8" if alert else _muted(theme), 11, selectable=False),
        _text(theme, style.tag, light if alert else theme.accent_color, 11, selectable=False),
        ft.Container(expand=True),
    ]
    button_style = ft.ButtonStyle(color=light if alert else theme.accent_color)
    if on_inspect is not None:
        row.append(ft.TextButton("INSPECT", icon=ft.Icons.ACCOUNT_TREE_OUTLINED, on_click=on_inspect,
                                 style=button_style, tooltip="Evidence, replay and decision details"))
    if on_latest is not None:
        row.append(ft.TextButton("LATEST", icon=ft.Icons.ARROW_DOWNWARD, on_click=on_latest, style=button_style,
                                 tooltip="Scroll to the newest answer"))
    row.append(ft.TextButton("CLOSE", on_click=on_close, style=button_style))
    return ft.Container(ft.Row(row, spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        bgcolor=ALERT_RED if alert else theme.background_color,
                        border=ft.border.only(left=ft.BorderSide(6, theme.primary_color)) if style.header == "bar"
                        else None,
                        padding=ft.padding.symmetric(horizontal=10, vertical=2), data={"role": "deliberation_header"})


def build_assessments(state, on_speak=None, on_stop=None) -> ft.Column:
    theme = state.theme
    style = style_for(theme)
    voice = getattr(state, "monolith_voice_status", {}) or {}
    def text(value, color=None, size=12):
        return _text(theme, value, color, size)
    records = tuple(state.deliberation_records)
    controls = [text("Assessments appear when each model turn finishes. Assessment → critique → revision.",
                     theme.secondary_text or theme.text_color)]
    if state.config.backend == "mock" or any(record["simulation"] for record in records):
        controls.append(text("SIMULATION — mock assessments", theme.warning_color))
    controls.append(text(f"TRIBUNAL: {state.lifecycle_state}"))
    if not records:
        controls.append(text("No completed assessments in this session."))
    last_votes: Dict[str, str] = {}
    shown_round = None
    for record in records:
        marker = (record["round"], record["phase"])
        if marker != shown_round:
            controls.append(round_divider(theme, style, *marker))
            shown_round = marker
        agent = str(record["agent_id"])
        controls.append(assessment_card(theme, style, record, last_votes.get(agent), voice, on_speak, on_stop))
        if record.get("valid", True):
            last_votes[agent] = record["vote"]
    if state.current_result:
        controls.append(verdict_banner(theme, style, state.current_result))
        if on_speak:
            key = f"verdict-{getattr(state.current_result, 'session_id', '') or 'latest'}"
            controls.append(voice_controls(theme, key, voice.get(key), on_speak, on_stop))
    # Keep this Column mounted during updates so the operator's reading position survives.
    return ft.Column(controls, scroll=ft.ScrollMode.AUTO, expand=True, spacing=12, auto_scroll=False,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH, data={"role": "deliberation_assessments"})
