"""10.0.0: the owner can talk to one monolith alone; it is never a vote (owner, 29 Nov 2026).

No model server: a stub runtime and a stub Msty API stand in.
"""
from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from config.runtime import RuntimeConfig
from core import monolith_chat as chat
from core.vote_lock import VoteBusy
from integrations.msty import runtime as runtime_module


@contextmanager
def free_lock(source):
    free_lock.sources.append(source)
    yield


class StubRuntime:
    def __init__(self, reply="Compounding favours patience."):
        self.reply, self.calls, self.last_execution = reply, [], {}

    def send_to_agent(self, agent_id, prompt, context=None):
        self.calls.append((agent_id, prompt, context))
        self.last_execution[agent_id] = {"model": "gemma-4-26b"}
        return self.reply


def conversation(agent=AETERNUM, runtime=None):
    free_lock.sources = []
    runtime = runtime or StubRuntime()
    return chat.MonolithConversation(agent, lambda: runtime, lock=free_lock), runtime


def test_only_the_three_voters_can_be_talked_to():
    assert chat.CHAT_AGENTS == (BELLATOR, AETERNUM, RATIONALIS)
    with pytest.raises(ValueError):
        chat.MonolithConversation(ARBITER, lambda: None, lock=free_lock)


def test_a_talk_uses_the_real_local_model_and_is_marked_as_not_a_vote():
    talk, runtime = conversation()
    answer = talk.ask("Should I keep the old car another year?")
    agent, prompt, context = runtime.calls[0]
    assert agent == AETERNUM and answer.text == "Compounding favours patience." and answer.model == "gemma-4-26b"
    assert context["require_real_model"] and context["conversation"] and context["local_only"]
    assert "not a vote" in context["system_prompt"] and "AETERNUM" in context["system_prompt"]
    assert context["session_id"].startswith("talk-aeternum-")
    assert "Owner: Should I keep the old car another year?" in prompt
    assert free_lock.sources == ["a talk with AETERNUM"]


def test_the_conversation_remembers_earlier_turns():
    talk, runtime = conversation()
    talk.ask("First question.")
    talk.ask("And the second?")
    prompt = runtime.calls[1][1]
    assert "Conversation so far:" in prompt and "Owner: First question." in prompt
    assert "AETERNUM: Compounding favours patience." in prompt
    assert [turn.speaker for turn in talk.turns] == ["OWNER", AETERNUM, "OWNER", AETERNUM]


def test_old_turns_are_dropped_first_when_the_talk_grows_long():
    talk, runtime = conversation(runtime=StubRuntime(reply="x" * 3000))
    for index in range(8):
        talk.ask(f"question {index}")
    prompt = runtime.calls[-1][1]
    assert "question 0" not in prompt and "question 6" in prompt
    assert len(prompt) < chat.HISTORY_CHARS + 500


def test_a_talk_never_runs_beside_a_vote():
    @contextmanager
    def busy(source):
        raise VoteBusy("A vote is already running")
        yield

    runtime = StubRuntime()
    talk = chat.MonolithConversation(BELLATOR, lambda: runtime, lock=busy)
    with pytest.raises(VoteBusy):
        talk.ask("Hello")
    assert runtime.calls == [] and talk.turns == []


def test_an_empty_message_is_not_sent():
    talk, runtime = conversation()
    with pytest.raises(ValueError):
        talk.ask("   ")
    assert runtime.calls == []


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    runtime = runtime_module.MstyRuntime(RuntimeConfig(base_model="base"))
    session = runtime.session_registry.get_or_create(AETERNUM)
    calls = []

    def run(answers, context):
        def send_prompt(model, prompt, **kwargs):
            calls.append((model, prompt, kwargs))
            return answers.pop(0)
        api = SimpleNamespace(match_model_alias=lambda preferred, models: (preferred, None),
                              real_model_candidates=lambda agent, preferred, models, config: ["gemma", "gemma-small"],
                              send_prompt=send_prompt, loaded_models=lambda url: [])
        return runtime._generate_real_response(api, session, "gemma", "Owner: hello", context,
                                               {"models": ["gemma", "gemma-small"], "backend": "test"})
    return run, calls, runtime


def test_a_conversation_answer_is_not_checked_as_a_vote(local):
    run, calls, _ = local
    text, execution = run(["Hello. Patience pays."], {"require_real_model": True, "conversation": True,
                                                      "system_prompt": "You are AETERNUM.", "session_id": "talk-1"})
    assert text == "Hello. Patience pays." and execution["model"] == "gemma"
    assert calls[0][2]["system_prompt"] == "You are AETERNUM."


def test_a_vote_answer_is_still_checked(local):
    run, calls, _ = local
    good = ("VOTE: APPROVE\nCONFIDENCE: 0.90\nEVIDENCE_QUALITY: 0.80\nCRITICAL_RISK: false\n"
            "RATIONALE: Reviewed.\nRISKS: none\nCONDITIONS: none")
    text, _ = run(["Hello. Patience pays.", good], {"require_real_model": True, "session_id": "vote-1"})
    assert text == good and len(calls) == 2  # the chat-style answer was refused and corrected


def test_a_conversation_prompt_is_sent_as_written(local):
    _, _, runtime = local
    session = runtime.session_registry.get_or_create(AETERNUM)
    assert runtime._render_prompt(session, "Owner: hello", {"conversation": True}) == "Owner: hello"
    assert runtime._render_prompt(session, "Owner: hello", {}).startswith("Agent: AETERNUM")
