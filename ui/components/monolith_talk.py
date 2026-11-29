"""TALK TO A MONOLITH: a one-to-one conversation with one voter (10.0.0, owner 2026-11-29)."""
from __future__ import annotations

import flet as ft

from core.monolith_chat import CHAT_AGENTS
from ui.deliberation import voice_controls
from voice.monolith_voice import VOICE_LABELS


def talk_key(conversation_id: str, index: int) -> str:
    return f"talk:{conversation_id}:{index}"


def build_talk_turns(theme, conversation, pending: str, busy: bool, voice_status: dict, on_speak, on_stop) -> ft.Column:
    """The conversation so far: the owner's messages and the monolith's answers, each answer with SPEAK."""
    def text(value, color=None, size=12):
        return ft.Text(value, color=color or theme.text_color, size=size, selectable=True, font_family=theme.font_family)
    controls = []
    turns = list(conversation.turns) if conversation else []
    if not turns and not pending:
        controls.append(text("No messages yet. Write below and press SEND.", theme.secondary_text or theme.text_color))
    for index, turn in enumerate(turns):
        owner = turn.speaker == "OWNER"
        header = f"YOU · {turn.at}" if owner else f"{turn.speaker} · {turn.at}" + (f" · {turn.model}" if turn.model else "")
        card = [text(header, theme.primary_color if owner else theme.accent_color, 11), text(turn.text)]
        if not owner:
            key = talk_key(conversation.conversation_id, index)
            card.append(voice_controls(theme, key, voice_status.get(key), on_speak, on_stop))
        controls.append(ft.Container(ft.Column(card, spacing=6), padding=10,
                                     border=ft.border.all(1, theme.secondary_color),
                                     bgcolor=theme.background_color, data={"role": "talk_turn"}))
    if pending:
        controls.append(ft.Container(ft.Column([text("YOU", theme.primary_color, 11), text(pending)], spacing=6),
                                     padding=10, border=ft.border.all(1, theme.secondary_color),
                                     bgcolor=theme.background_color, data={"role": "talk_turn"}))
    return ft.Column(controls, scroll=ft.ScrollMode.AUTO, expand=True, spacing=10, auto_scroll=True,
                     data={"role": "talk_turns"})


def build_talk_overlay(theme, *, agent: str, turns_panel: ft.Control, draft: str, busy: bool, message: str,
                       speak_replies: bool, on_choose, on_draft, on_send, on_speak_replies, on_stop, on_close) -> ft.Control:
    def choose(name):
        selected = name == agent
        return ft.TextButton(
            f"{name} · {VOICE_LABELS.get(name, '')}", on_click=lambda _=None, chosen=name: on_choose(chosen),
            style=ft.ButtonStyle(color=theme.primary_color if selected else theme.accent_color,
                                 side=ft.BorderSide(2 if selected else 1, theme.primary_color if selected else theme.secondary_color),
                                 shape=ft.RoundedRectangleBorder(radius=0)),
            height=32, data={"role": "talk_agent", "agent": name, "selected": selected})
    field = ft.TextField(value=draft, multiline=True, min_lines=1, max_lines=4, expand=True,
                         hint_text=f"Write to {agent}…", on_change=on_draft, on_submit=on_send, disabled=busy,
                         text_style=ft.TextStyle(color=theme.text_color, font_family=theme.font_family, size=12),
                         border_color=theme.secondary_color, data={"role": "talk_input"})
    return ft.Column([
        ft.Row([ft.Text("TALK TO A MONOLITH", color=theme.primary_color, weight=ft.FontWeight.BOLD, expand=True),
                ft.TextButton("STOP VOICE", on_click=on_stop, style=ft.ButtonStyle(color=theme.accent_color)),
                ft.TextButton("CLOSE", on_click=on_close, style=ft.ButtonStyle(color=theme.accent_color))]),
        ft.Row([choose(name) for name in CHAT_AGENTS], spacing=8, wrap=True),
        ft.Text("A conversation, not a vote: nothing said here becomes a verdict or enters the decision records. "
                "It runs on this PC's own model and waits while a vote is running.",
                size=10, color=theme.secondary_text or theme.text_color, font_family=theme.font_family),
        turns_panel,
        ft.Text(message, size=11, color=theme.warning_color if message and not busy else theme.accent_color,
                font_family=theme.font_family, data={"role": "talk_message"}),
        ft.Row([field,
                ft.TextButton("SEND", on_click=on_send, disabled=busy, style=ft.ButtonStyle(color=theme.primary_color),
                              height=36, data={"role": "talk_send"}),
                ft.Checkbox(label="Speak replies", value=speak_replies, on_change=on_speak_replies,
                            label_style=ft.TextStyle(color=theme.text_color, size=11))],
               spacing=8, vertical_alignment=ft.CrossAxisAlignment.END),
    ], expand=True, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
