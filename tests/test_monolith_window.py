"""10.0.0: the window's SPEAK buttons and TALK TO A MONOLITH, rendered with a stand-in page (no real window)."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import flet as ft
import pytest

from config.names import AETERNUM, BELLATOR
from core.models import Vote, VoteValue
from tests.helpers.gui_harness import make_gui_state
from tools.gui_smoke_check import SmokePage
from ui import flet_app as gui
from ui.deliberation import assessment_record
from ui.visual_checks import flatten_text


def walk(control):
    yield control
    if getattr(control, "content", None) is not None:
        yield from walk(control.content)
    for child in getattr(control, "controls", []) or []:
        yield from walk(child)


def everything(page):
    return [c for root in page.controls + page.overlay for c in walk(root)]


def button(page, label):
    return next(c for c in everything(page) if isinstance(c, ft.TextButton) and c.text == label)


class Page(SmokePage):
    def __init__(self):
        super().__init__()
        self.jobs = []

    def run_thread(self, handler, *args):
        self.jobs.append((handler, args))

    def update(self, *controls):
        pass

    def run_jobs(self):
        while self.jobs:
            handler, args = self.jobs.pop(0)
            handler(*args)


class StubSpeaker:
    def __init__(self):
        self.spoken, self.stopped = [], 0

    def speak(self, key, agent, text):
        self.spoken.append((key, agent, text))

    def stop(self):
        self.stopped += 1


@pytest.fixture
def window(monkeypatch):
    monkeypatch.setattr(gui, "save_directorate_preferences", lambda state: None)
    state = make_gui_state()
    state.monolith_speaker = StubSpeaker()
    page = Page()
    gui._render_page(page, state)
    return page, state


def test_talk_button_sits_next_to_live_deliberation_and_opens_the_talk(window):
    page, state = window
    labels = [c.text for c in everything(page) if isinstance(c, ft.TextButton)]
    assert labels.index("TALK TO A MONOLITH") == labels.index("LIVE DELIBERATION") + 1
    button(page, "TALK TO A MONOLITH").on_click(None)
    assert state.talk_open
    overlay = next(c for c in page.overlay if getattr(c, "data", None) == "monolith_talk")
    agents = [c.data["agent"] for c in walk(overlay) if isinstance(c.data, dict) and c.data.get("role") == "talk_agent"]
    assert agents == ["BELLATOR", "AETERNUM", "RATIONALIS"]
    names = [c.text for c in walk(overlay) if isinstance(c.data, dict) and c.data.get("role") == "talk_agent"]
    assert names == agents  # only the monolith's name, never its voice's name (owner, 5 Dec 2026)
    assert "not a vote" in "\n".join(flatten_text(overlay))
    button(page, "CLOSE").on_click(None)
    assert not state.talk_open and not any(getattr(c, "data", None) == "monolith_talk" for c in page.overlay)


def test_simulation_mode_does_not_pretend_to_talk(window):
    page, state = window
    button(page, "TALK TO A MONOLITH").on_click(None)
    state.talk_draft = "Hello"
    button(page, "SEND").on_click(None)
    assert "simulation mode" in state.talk_message and not page.jobs


def test_a_talk_reply_appears_and_is_read_in_the_monoliths_voice(window, monkeypatch):
    page, state = window
    state.config = replace(state.config, backend="msty-local")

    class Runtime:
        def __init__(self, config):
            self.last_execution = {}

        def send_to_agent(self, agent_id, prompt, context=None):
            assert context["conversation"] and agent_id == AETERNUM
            self.last_execution[agent_id] = {"model": "gemma"}
            return "Patience compounds."

    monkeypatch.setattr(gui, "MstyRuntime", Runtime)
    button(page, "TALK TO A MONOLITH").on_click(None)
    state.talk_agent = AETERNUM
    state.talk_draft = "Keep the old car?"
    button(page, "SEND").on_click(None)
    assert state.talk_busy and state.talk_pending == "Keep the old car?"
    page.run_jobs()
    conversation = state.talk_conversations[AETERNUM]
    assert [turn.text for turn in conversation.turns] == ["Keep the old car?", "Patience compounds."]
    assert not state.talk_busy and state.talk_message == ""
    key, agent, text = state.monolith_speaker.spoken[-1]
    assert agent == AETERNUM and text == "Patience compounds." and key.startswith(f"talk:{conversation.conversation_id}:")
    turns = state.live_panels["monolith_talk_turns"][0]
    assert "Patience compounds." in "\n".join(flatten_text(turns))


def test_speak_reads_the_exact_card_pressed(window):
    page, state = window
    older = assessment_record(Vote(BELLATOR, "growth", VoteValue.DENY, .7, "Older answer", timestamp="t1"), 1, "assessment")
    newer = assessment_record(Vote(BELLATOR, "growth", VoteValue.APPROVE, .9, "Newer answer", timestamp="t2"), 2, "revision")
    state.deliberation_records = [older, newer]
    button(page, "LIVE DELIBERATION").on_click(None)
    speak_buttons = [c for c in everything(page) if isinstance(c.data, dict) and c.data.get("role") == "voice_button"]
    assert [c.data["key"] for c in speak_buttons] == [older["record_id"], newer["record_id"]]
    speak_buttons[0].on_click(None)
    key, agent, text = state.monolith_speaker.spoken[-1]
    assert key == older["record_id"] and agent == BELLATOR
    assert text.startswith("BELLATOR votes DENY.") and "Older answer" in text and "Newer answer" not in text
    assert state.monolith_voice_status[older["record_id"]][0] == "preparing"


def test_a_new_vote_stops_any_reading_from_the_last_one(window):
    page, state = window
    state.monolith_voice_status = {"old-card": ("playing", "BELLATOR is speaking.")}
    gui.submit_proposal_for_gui(state, "Should the archive move to the new drive?")  # a simulated (mock) vote
    assert state.monolith_speaker.stopped == 1
    assert "old-card" not in state.monolith_voice_status


class VoiceHoldingTheLock(StubSpeaker):
    """A monolith's voice being made: it holds the vote lock until stop() (if it lets go at all)."""

    def __init__(self, lets_go=True):
        import threading
        from core import vote_lock
        super().__init__()
        self.lets_go, self.held, self.release = lets_go, threading.Event(), threading.Event()

        def voice():
            with vote_lock.hold("BELLATOR's voice"):
                self.held.set()
                self.release.wait(10)
        self.thread = threading.Thread(target=voice, daemon=True)
        self.thread.start()
        assert self.held.wait(5)

    def stop(self):
        super().stop()
        if self.lets_go:
            self.release.set()

    def finish(self):
        self.release.set()
        self.thread.join(5)


def test_a_desktop_vote_stops_a_voice_that_holds_the_lock_and_then_starts(window, monkeypatch):
    """Codex review 2026-11-29: the vote used to be refused before it could stop the voice."""
    page, state = window
    state.config = replace(state.config, backend="msty-local")
    state.monolith_speaker = voice = VoiceHoldingTheLock()
    ran = []
    monkeypatch.setattr(gui, "_run_window_vote", lambda state, proposal, *rest: ran.append(voice.stopped) or "result")
    try:
        assert gui.submit_proposal_live_for_gui(state, "Move the archive?") == "result"
        assert ran == [1]  # the voice was stopped before the vote ran
    finally:
        voice.finish()


def test_a_lock_that_stays_held_still_refuses_the_vote_after_the_wait(window, monkeypatch):
    from core.vote_lock import VoteBusy
    page, state = window
    state.config = replace(state.config, backend="msty-local")
    state.monolith_speaker = voice = VoiceHoldingTheLock(lets_go=False)
    monkeypatch.setattr(gui, "VOICE_STOP_WAIT_SECONDS", 0.5)
    monkeypatch.setattr(gui, "_run_window_vote", lambda *args: pytest.fail("the vote must not run"))
    try:
        with pytest.raises(VoteBusy):
            gui.submit_proposal_live_for_gui(state, "Move the archive?")
        assert voice.stopped == 1
    finally:
        voice.finish()


def test_a_talk_message_over_the_limit_is_refused_not_cut(window, monkeypatch):
    """Codex review 2026-11-29: a long message was cut silently, maybe losing its key condition."""
    from core.monolith_chat import MESSAGE_CHARS
    page, state = window
    state.config = replace(state.config, backend="msty-local")
    monkeypatch.setattr(gui, "MstyRuntime", lambda config: pytest.fail("no conversation call may be made"))
    button(page, "TALK TO A MONOLITH").on_click(None)
    draft = "x" * (MESSAGE_CHARS + 1)
    state.talk_draft = draft
    button(page, "SEND").on_click(None)
    assert not page.jobs and not state.talk_busy
    assert str(MESSAGE_CHARS) in state.talk_message and str(MESSAGE_CHARS + 1) in state.talk_message
    assert state.talk_draft == draft and not state.talk_conversations
