"""10.1.2: the talk window says up front when a monolith's model waits for free memory (owner, 29 Nov 2026).

On 29 Nov a talk with RATIONALIS waited for memory (it needed about 18 GB, 12 GB were free) while the window only
said "thinking", so the owner never learnt why no answer came. No model server: the Msty API is faked.
"""
from __future__ import annotations

from contextlib import contextmanager

import pytest

from config.names import AETERNUM, RATIONALIS
from config.runtime import RuntimeConfig
from core import monolith_chat as chat
from integrations.msty import api
from integrations.msty import runtime as runtime_module
from integrations.msty.runtime import MstyRuntime

GB = 2**30
TALK = {"require_real_model": True, "conversation": True, "local_only": True, "session_id": "talk-test"}


@pytest.fixture(autouse=True)
def quiet_logs(monkeypatch):
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    monkeypatch.setattr(runtime_module, "log_error", lambda *a, **kw: None)


def memory_short_runtime(monkeypatch, free, models=("deepseek:33b",), sizes=None):
    """A runtime whose 17 GB model needs 20 GB with headroom; `free` lists the GB free at each check."""
    monkeypatch.setattr(api, "health_check", lambda *a, **kw: {
        "status": "ready", "models": list(models), "base_url": "http://localhost:1", "active_backend": "test"})
    monkeypatch.setattr(api, "real_model_candidates", lambda *a, **kw: list(models))  # the main model, then its backup
    monkeypatch.setattr(api, "loaded_models", lambda base_url: [])
    monkeypatch.setattr(api, "model_file_sizes", lambda base_url: sizes or {"deepseek:33b": 17 * GB})
    monkeypatch.setattr(api, "free_memory_bytes", lambda: (free.pop(0) if len(free) > 1 else free[0]) * GB)
    calls = []
    monkeypatch.setattr(api, "send_prompt", lambda model, *a, **kw: calls.append(model) or "Patience compounds.")
    runtime = MstyRuntime(RuntimeConfig(base_model=models[-1], agent_model_overrides={RATIONALIS: models[0]}))
    runtime._sleep = lambda seconds: None
    notices = []
    runtime.memory_notice = notices.append
    return runtime, calls, notices


def test_the_runtime_says_while_a_model_waits_for_memory_and_when_it_has_room(monkeypatch):
    runtime, calls, notices = memory_short_runtime(monkeypatch, [12, 12, 21])
    runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK))
    assert calls == ["deepseek:33b"]
    assert [notice["waiting"] for notice in notices] == [True, True, False]
    assert notices[0]["needed_gb"] == 20.0 and notices[0]["free_gb"] == 12.0


def test_a_model_that_fits_at_once_says_nothing(monkeypatch):
    runtime, calls, notices = memory_short_runtime(monkeypatch, [30])
    runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK))
    assert calls == ["deepseek:33b"] and notices == []


def test_a_broken_listener_never_stops_the_answer(monkeypatch):
    runtime, calls, _ = memory_short_runtime(monkeypatch, [12, 21])

    def broken(notice):
        raise RuntimeError("window already closed")
    runtime.memory_notice = broken
    assert "Patience" in runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK))


def test_giving_up_on_a_model_ends_its_wait_before_the_smaller_backup_is_tried(monkeypatch):
    runtime, calls, notices = memory_short_runtime(monkeypatch, [12], models=("big:33b", "small:8b"),
                                                   sizes={"big:33b": 17 * GB, "small:8b": 5 * GB})
    clock = iter(range(0, 100_000, 300))
    monkeypatch.setattr(runtime_module.time, "monotonic", lambda: next(clock))
    runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK))
    assert calls == ["small:8b"]
    assert notices[-1] == {"model": "big:33b", "waiting": False}


@contextmanager
def free_lock(source):
    yield


class WaitingRuntime:
    """Stands in for MstyRuntime: its model waits for memory once, then answers."""

    def __init__(self):
        self.memory_notice = None
        self.last_execution = {}

    def send_to_agent(self, agent_id, prompt, context=None):
        self.memory_notice({"model": "deepseek:33b", "waiting": True, "needed_gb": 18.4, "free_gb": 11.9})
        self.memory_notice({"model": "deepseek:33b", "waiting": False})
        return "Here is my view."


def test_the_talk_window_is_told_how_much_memory_is_needed_and_free():
    shown = []
    talk = chat.MonolithConversation(RATIONALIS, WaitingRuntime, lock=free_lock, notice=shown.append)
    assert talk.ask("How are you?").text == "Here is my view."
    assert shown[0].startswith("RATIONALIS is waiting for memory")
    assert "about 18 GB free" in shown[0] and "only 12 GB is free now" in shown[0]
    assert shown[1] == chat.thinking_message(RATIONALIS)


def test_a_talk_without_a_listener_leaves_the_runtime_alone():
    runtime = WaitingRuntime()
    runtime.memory_notice = lambda notice: None
    before = runtime.memory_notice
    chat.MonolithConversation(AETERNUM, lambda: runtime, lock=free_lock).ask("Hello")
    assert runtime.memory_notice is before
