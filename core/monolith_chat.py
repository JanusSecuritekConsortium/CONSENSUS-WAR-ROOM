"""Talk to one monolith alone (10.0.0, owner 2026-11-29).

The owner can hold a separate conversation with BELLATOR, AETERNUM or RATIONALIS. It is not a vote:
nothing said here becomes a tribunal verdict, enters the decision history or the decision log, or is
added to AURELIUS's memory. The monolith keeps its own instructions and way of thinking, its own model
and its same-maker backups, exactly as in a vote.

The conversation stays on this PC: only the local model is used, even for a voter that votes online, and
no personal brief is sent. Each answer takes the voters' lock while it is made, so a talk never runs
beside a vote: during a vote the talk says so and waits for the owner to try again. The conversation is
kept only while the window is open; the system log records that a turn happened, never its words.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, List, Optional

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.logging import log_event

CHAT_AGENTS = (BELLATOR, AETERNUM, RATIONALIS)
REPLY_TOKENS = 900
HISTORY_CHARS = 12000   # the newest turns that fit the 8192-token window beside the instructions and reply
MESSAGE_CHARS = 4000


def chat_system_prompt(agent_id: str) -> str:
    node = DEFAULT_NODES[agent_id]
    return (
        f"{node.prompt}\n\n"
        "The owner is talking with you one to one. This is a conversation, not a vote: do not write a VOTE "
        "line or a vote format, and nothing you say becomes a tribunal verdict. Keep your own way of thinking "
        f"({node.mission}). Answer in the owner's language, plainly, in under 200 words unless the owner asks "
        "for more. Say so when you are unsure, and do not invent facts, figures or sources."
    )


@dataclass
class ChatTurn:
    speaker: str            # "OWNER" or the monolith's name
    text: str
    model: str = ""
    at: str = field(default_factory=lambda: datetime.now().strftime("%H:%M"))


class MonolithConversation:
    """One conversation with one monolith, kept in memory for the open window."""

    def __init__(self, agent_id: str, runtime_factory: Callable[[], object],
                 lock: Optional[Callable[[str], object]] = None) -> None:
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

    def ask(self, message: str) -> ChatTurn:
        """Send the owner's message and return the monolith's answer. Raises VoteBusy during a vote."""
        text = str(message or "").strip()
        if not text:
            raise ValueError("Write a message first.")
        text = text[:MESSAGE_CHARS]
        with self._lock(f"a talk with {self.agent_id}"):
            runtime = self._runtime_factory()
            node = DEFAULT_NODES[self.agent_id]
            reply = runtime.send_to_agent(self.agent_id, self.prompt_for(text), context={
                "require_real_model": True, "conversation": True, "local_only": True,
                "system_prompt": chat_system_prompt(self.agent_id), "session_id": self.conversation_id,
                "max_output_tokens": REPLY_TOKENS, "temperature": node.temperature,
            })
            model = str((getattr(runtime, "last_execution", {}) or {}).get(self.agent_id, {}).get("model", ""))
        answer = ChatTurn(self.agent_id, str(reply).strip(), model=model)
        self.turns.extend([ChatTurn("OWNER", text), answer])
        log_event("monolith_conversation_turn", {"agent": self.agent_id, "conversation": self.conversation_id,
                                                 "model": model, "turns": len(self.turns)})
        return answer
