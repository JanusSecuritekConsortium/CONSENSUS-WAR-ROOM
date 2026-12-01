"""10.7.0: votes keep the graphics card, and DeepSeek's settings test (owner, 1 Dec 2026: "What else can be
improved? Proceed with it without asking").

The 1 Dec daytime test vote failed because AURELIUS's mail scan loaded its model 13 minutes into a command-line
vote: the scan waited only for background votes. A vote now also frees Msty Local AI's idle models when a voter's
model does not fit, and a voter that runs out of time says how full the graphics card was. DeepSeek V4 Pro thinks
before it answers, so the settings test's 16-token limit made a working model look broken. Example data only.
"""
from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace
from unittest import mock

import pytest

from config.names import BELLATOR, RATIONALIS
from config.runtime import RuntimeConfig
from core import vote_lock
from core.llm import online
from integrations.mcp import tribunal_job as job
from integrations.msty import api
from integrations.msty.runtime import MstyRuntime
from tests.test_real_model_fallback_deliberation import provider, valid_response

GB = 2**30
LOCAL_AI = "http://127.0.0.1:11964"


# ---- the mail scan waits for every vote ------------------------------------------------------------------------

def _ticket(jobs, status):
    job._write(jobs / "abc123def456.json", {"ticket": "abc123def456", "status": status,
                                             "requested_at": job._now().isoformat(timespec="seconds")})


def test_the_voters_are_busy_during_any_vote_but_not_while_a_ticket_waits(tmp_path):
    assert job.voters_busy(tmp_path) is False
    with vote_lock.hold("the command line"):
        assert job.voters_busy(tmp_path) is True  # a desktop or command-line vote has no ticket
        assert job.deliberation_running(tmp_path) is False  # what the scan checked before 10.7.0
    _ticket(tmp_path, "running")
    assert job.voters_busy(tmp_path) is True
    _ticket(tmp_path, "awaiting_answers")
    with vote_lock.hold("the phone"):  # the paused ticket's worker keeps the lock, but the models are idle
        assert job.voters_busy(tmp_path) is False


def test_the_scheduled_and_the_asked_for_scan_wait_for_a_command_line_vote(monkeypatch):
    from integrations.attention import backup, tools
    monkeypatch.setattr(backup.scan, "run", lambda: pytest.fail("scanned during a vote"))
    monkeypatch.setattr(tools.scan, "run", lambda: pytest.fail("scanned during a vote"))
    logged = []
    monkeypatch.setattr(backup, "log", logged.append)
    with vote_lock.hold("the command line"):
        assert backup.main(["scan"]) == 0
        assert tools._scan({})["status"] == "deferred"
    assert logged == ["scan deferred: tribunal deliberating"]


# ---- a vote frees Msty Local AI when a voter's model does not fit --------------------------------------------

def _short_of_memory(monkeypatch, free, base_url="http://localhost:11454"):
    provider(monkeypatch, ["deepseek:33b"])
    monkeypatch.setattr(api, "health_check", lambda *a, **kw: {
        "status": "ready", "models": ["deepseek:33b"], "base_url": base_url, "active_backend": "msty-llama-cpp"})
    monkeypatch.setattr(api, "loaded_models", lambda base_url: [])
    monkeypatch.setattr(api, "model_file_sizes", lambda base_url: {"deepseek:33b": 17 * GB})
    monkeypatch.setattr(api, "free_memory_bytes", lambda: (free.pop(0) if len(free) > 1 else free[0]) * GB)
    unloaded = []
    monkeypatch.setattr(api, "unload_ollama_models", lambda url: unloaded.append(url) or ["aurelius-example:9b"])
    calls = []
    monkeypatch.setattr(api, "send_prompt", lambda model, *a, **kw: calls.append(model) or valid_response("Fits"))
    runtime = MstyRuntime(RuntimeConfig(base_model="deepseek:33b", agent_model_overrides={RATIONALIS: "deepseek:33b"}))
    slept = []
    runtime._sleep = slept.append
    return runtime, unloaded, calls, slept


def test_a_voter_short_of_memory_frees_local_ai_once_instead_of_waiting(monkeypatch):
    monkeypatch.setenv("CONSENSUS_LOCAL_AI_URL", LOCAL_AI)
    runtime, unloaded, calls, slept = _short_of_memory(monkeypatch, [12, 21])  # 17 GB + 3 GB headroom
    runtime.send_to_agent(RATIONALIS, "assessment", {"model": "deepseek:33b", "session_id": "a", "require_real_model": True})
    assert unloaded == [LOCAL_AI] and calls == ["deepseek:33b"] and slept == []


def test_local_ai_is_left_alone_when_the_voter_fits_or_runs_on_it(monkeypatch):
    monkeypatch.setenv("CONSENSUS_LOCAL_AI_URL", LOCAL_AI)
    runtime, unloaded, calls, _ = _short_of_memory(monkeypatch, [21])
    runtime.send_to_agent(RATIONALIS, "assessment", {"model": "deepseek:33b", "session_id": "b", "require_real_model": True})
    assert unloaded == [] and calls == ["deepseek:33b"]
    runtime, unloaded, calls, slept = _short_of_memory(monkeypatch, [12, 12, 21], base_url="http://localhost:11964")
    runtime.send_to_agent(RATIONALIS, "assessment", {"model": "deepseek:33b", "session_id": "c", "require_real_model": True})
    assert unloaded == [] and len(slept) == 2  # the voters' own server: unloading it would unload the voter


# ---- a voter that runs out of time says what filled the graphics card ----------------------------------------

def test_the_time_out_note_names_the_graphics_memory_and_local_ai_models(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout="11468, 12282\n"))
    assert api.gpu_memory_gb() == pytest.approx((11.2, 12.0), abs=0.05)
    monkeypatch.setattr(api, "ollama_loaded_models", lambda url: ["aurelius-example:9b"])
    assert api.timeout_note(LOCAL_AI) == ("When it ran out of time, the graphics card had 11.2 of 12.0 GB in use; "
                                          "Msty Local AI (AURELIUS and its mail scan) held aurelius-example:9b.")
    monkeypatch.setattr(api, "gpu_memory_gb", lambda: None)
    monkeypatch.setattr(api, "ollama_loaded_models", lambda url: [])
    assert api.timeout_note(LOCAL_AI) == ""


def _timing_out(monkeypatch):
    from core.llm.backends import ProviderRequestError
    runtime, _, _, _ = _short_of_memory(monkeypatch, [40])

    def slow(*a, **kw):
        raise ProviderRequestError("Provider generation unavailable at http://localhost:11454: Read timed out. "
                                   "(read timeout=1500)")
    monkeypatch.setattr(api, "send_prompt", slow)
    monkeypatch.setattr(api, "timeout_note", lambda url: f"When it ran out of time, the card was full ({url}).")
    return runtime


def test_a_timed_out_voter_records_how_full_the_graphics_card_was(monkeypatch):
    monkeypatch.setenv("CONSENSUS_LOCAL_AI_URL", LOCAL_AI)
    runtime = _timing_out(monkeypatch)
    with pytest.raises(Exception, match=r"Read timed out.*the card was full \(http://127.0.0.1:11964\)"):
        runtime.send_to_agent(RATIONALIS, "assessment", {"model": "deepseek:33b", "session_id": "d", "require_real_model": True})
    attempt = runtime.last_execution[RATIONALIS]["model_attempts"][-1]
    assert attempt["graphics_at_timeout"].startswith("When it ran out of time")


def test_the_tests_switch_turns_the_note_off(monkeypatch):
    monkeypatch.setenv("CONSENSUS_LOCAL_AI_URL", "")
    runtime = _timing_out(monkeypatch)
    with pytest.raises(Exception) as raised:
        runtime.send_to_agent(RATIONALIS, "assessment", {"model": "deepseek:33b", "session_id": "e", "require_real_model": True})
    assert "card was full" not in str(raised.value)
    assert "graphics_at_timeout" not in runtime.last_execution[RATIONALIS]["model_attempts"][-1]


# ---- DeepSeek's settings test and its old model name ---------------------------------------------------------

@pytest.fixture
def deepseek(monkeypatch):
    for name in ("CONSENSUS_ONLINE_MODELS", "DEEPSEEK_API_KEY", online.ENV_PREFIX + BELLATOR):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CONSENSUS_ONLINE_ENV_FILE", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-not-a-real-key")


def test_a_thinking_model_passes_the_settings_test(monkeypatch, deepseek):
    seen = []

    def thinking(route, system, prompt, **kw):
        seen.append(kw["max_tokens"])
        raise online.OnlineModelError("deepseek:deepseek-v4-pro did not finish its answer (length).")
    monkeypatch.setattr(online, "complete", thinking)
    worked, detail = online.test_setting(BELLATOR, "deepseek:deepseek-v4-pro")
    assert worked and detail.endswith("(it thinks before answering).")
    assert seen == [online.TEST_OUTPUT_TOKENS] and 16 < online.TEST_OUTPUT_TOKENS < online.MIN_OUTPUT_TOKENS

    def refused(*a, **kw):
        raise online.OnlineModelError("DeepSeek rejected the API key (DEEPSEEK_API_KEY).")
    monkeypatch.setattr(online, "complete", refused)
    assert online.test_setting(BELLATOR, "deepseek:deepseek-v4-pro")[0] is False


def test_the_old_deepseek_name_is_shown_for_what_it_is():
    assert online.choice_label("deepseek:deepseek-chat") == (
        "DeepSeek Flash - paid API (saved under its old name deepseek-chat)")
    assert online.choice_label("deepseek:deepseek-flash") == "DeepSeek Flash - paid API"
    assert online.choice_label("openai:gpt-example") == "openai:gpt-example"
