"""Talk to one monolith alone (10.0.0, owner 2026-11-29).

The owner can hold a separate conversation with BELLATOR, AETERNUM or RATIONALIS. It is not a vote:
nothing said here becomes a tribunal verdict, enters the decision history or the decision log, or is
added to AURELIUS's memory. The monolith keeps its own instructions and way of thinking, its own model
and its same-maker backups, exactly as in a vote.

The conversation stays on this PC: only the local model is used, even for a voter that votes online, and
no personal brief is sent. Each answer takes the voters' lock while it is made, so a talk never runs
beside a vote: during a vote the talk says so and waits for the owner to try again. The conversation is
kept only while the window is open; the system log records that a turn happened, never its words.
Closing the window stops an answer still being made (10.2.0): it frees the voters and is never shown or spoken.
"""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.llm.generation import SubmissionCancelled
from core.logging import log_event

CHAT_AGENTS = (BELLATOR, AETERNUM, RATIONALIS)
REPLY_TOKENS = 900
HISTORY_CHARS = 12000   # the newest turns that fit the 8192-token window beside the instructions and reply
MESSAGE_CHARS = 4000
STOPPED = "The talk was stopped."


def chat_system_prompt(agent_id: str) -> str:
    node = DEFAULT_NODES[agent_id]
    return (
        f"{node.prompt}\n\n"
        "The owner is talking with you one to one. This is a conversation, not a vote: do not write a VOTE "
        "line or a vote format, and nothing you say becomes a tribunal verdict. Keep your own way of thinking "
        f"({node.mission}). Answer in the owner's language, plainly, in under 200 words unless the owner asks "
        "for more. Say so when you are unsure, and do not invent facts, figures or sources."
    )


def thinking_message(agent_id: str) -> str:
    return f"{agent_id} is thinking… Loading its model can take a few minutes."


def memory_message(agent_id: str, notice: Dict[str, Any]) -> str:
    """What the talk window says while the monolith's model waits for free memory (10.1.2, owner 29 Nov 2026).

    The runtime waits up to ten minutes for room before it tries a smaller same-maker backup or fails. On
    29 Nov a talk with RATIONALIS waited like that (it needed about 18 GB, 12 GB were free) while the window
    only said "thinking", so the owner never learnt why no answer came.
    """
    if not notice.get("waiting"):
        return thinking_message(agent_id)
    needed = round(float(notice.get("needed_gb") or 0))
    free = round(float(notice.get("free_gb") or 0))
    return (f"{agent_id} is waiting for memory: its model needs about {needed} GB free, and only {free} GB is free "
            "now. Close some programs (a web browser or another AI app frees the most) and it starts by itself, "
            "or talk again tonight.")


@dataclass
class ChatTurn:
    speaker: str            # "OWNER" or the monolith's name
    text: str
    model: str = ""
    at: str = field(default_factory=lambda: datetime.now().strftime("%H:%M"))


class MonolithConversation:
    """One conversation with one monolith, kept in memory for the open window."""

    def __init__(self, agent_id: str, runtime_factory: Callable[[], object],
                 lock: Optional[Callable[[str], object]] = None,
                 notice: Optional[Callable[[str], None]] = None) -> None:
        agent = str(agent_id).upper()
        if agent not in CHAT_AGENTS:
            raise ValueError(f"{agent_id} is not a monolith you can talk to")
        if lock is None:
            from core import vote_lock
            lock = vote_lock.hold
        self.agent_id = agent
        self.conversation_id = f"talk-{agent.lower()}-{uuid.uuid4().hex[:8]}"
        self.turns: List[ChatTurn] = []
        self._runtime_factory = runtime_factory
        self._lock = lock
        self._notice = notice   # gets the window's text while the model waits for memory, and when it has room
        self._stop: Optional[threading.Event] = None   # the answer being made now, if any

    def cancel(self) -> bool:
        """Stop the answer being made, if any (10.2.0, Codex review 2026-11-29). Before, closing the window only
        hid it: the answer went on holding the voters, through a memory wait of up to ten minutes, and could be
        read aloud later. The runtime stops at its next check and unloads a model it is loading or answering on;
        a reply that still arrives is dropped. True when an answer was being made."""
        stop = self._stop
        if stop is None:
            return False
        stop.set()
        return True

    def prompt_for(self, message: str) -> str:
        """The newest turns that fit, then the owner's new message."""
        lines: List[str] = []
        used = 0
        for turn in reversed(self.turns):
            line = f"{'Owner' if turn.speaker == 'OWNER' else self.agent_id}: {turn.text}"
            if used + len(line) > HISTORY_CHARS:
                break
            lines.insert(0, line)
            used += len(line)
        earlier = ("Conversation so far:\n" + "\n\n".join(lines) + "\n\n") if lines else ""
        return f"{earlier}Owner: {message}\n\nAnswer as {self.agent_id}, in conversation with the owner."

    def ask(self, message: str, stop: Optional[threading.Event] = None) -> ChatTurn:
        """Send the owner's message and return the monolith's answer. Raises VoteBusy during a vote, and
        SubmissionCancelled when stop is set (by the caller, or by cancel()) before the answer is in."""
        text = str(message or "").strip()
        if not text:
            raise ValueError("Write a message first.")
        text = text[:MESSAGE_CHARS]
        stop = stop or threading.Event()
        self._stop = stop
        try:
            if stop.is_set():  # closed before the answer had started
                raise SubmissionCancelled(STOPPED)
            with self._lock(f"a talk with {self.agent_id}"):
                runtime = self._runtime_factory()
                if self._notice is not None and hasattr(runtime, "memory_notice"):
                    notice = self._notice
                    runtime.memory_notice = lambda wait: notice(memory_message(self.agent_id, wait))
                if hasattr(runtime, "stop_event"):
                    runtime.stop_event = stop
                node = DEFAULT_NODES[self.agent_id]
                try:
                    reply = runtime.send_to_agent(self.agent_id, self.prompt_for(text), context={
                        "require_real_model": True, "conversation": True, "local_only": True,
                        "system_prompt": chat_system_prompt(self.agent_id), "session_id": self.conversation_id,
                        "max_output_tokens": REPLY_TOKENS, "temperature": node.temperature,
                    })
                except Exception:
                    if stop.is_set():  # unloading the model may end the call with an error of its own
                        raise SubmissionCancelled(STOPPED) from None
                    raise
                if stop.is_set():
                    raise SubmissionCancelled(STOPPED)  # a reply that arrived after the window was closed
                model = str((getattr(runtime, "last_execution", {}) or {}).get(self.agent_id, {}).get("model", ""))
        except SubmissionCancelled:
            log_event("monolith_conversation_stopped", {"agent": self.agent_id, "conversation": self.conversation_id})
            raise
        finally:
            if self._stop is stop:
                self._stop = None
        answer = ChatTurn(self.agent_id, str(reply).strip(), model=model)
        self.turns.extend([ChatTurn("OWNER", text), answer])
        log_event("monolith_conversation_turn", {"agent": self.agent_id, "conversation": self.conversation_id,
                                                 "model": model, "turns": len(self.turns)})
        return answer
