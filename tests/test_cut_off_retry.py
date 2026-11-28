"""9.23.2: an answer cut off at the output limit gets one brief retry on the same model (owner, 28 Nov 2026).

No model server: a stub stands in for Msty's API and for the online provider.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from config.names import BELLATOR
from config.runtime import RuntimeConfig
from core.llm.backends import ProviderRequestError
from integrations.msty import runtime as runtime_module

GOOD = ("VOTE: APPROVE\nCONFIDENCE: 0.90\nEVIDENCE_QUALITY: 0.80\nCRITICAL_RISK: false\n"
        "RATIONALE: Reviewed.\nRISKS: none\nCONDITIONS: none")
CUT = "Provider did not complete the requested response (stopped: length)"
MAIN, BACKUP = "mistral-small", "ministral"


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    runtime = runtime_module.MstyRuntime(RuntimeConfig(base_model="base"))
    session = runtime.session_registry.get_or_create(BELLATOR)
    calls = []

    def api(answers):
        def send_prompt(model, prompt, **kwargs):
            calls.append((model, prompt))
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        return SimpleNamespace(match_model_alias=lambda preferred, models: (preferred, None),
                               real_model_candidates=lambda agent, preferred, models, config: [MAIN, BACKUP],
                               send_prompt=send_prompt, loaded_models=lambda url: [])

    def run(answers):
        return runtime._generate_real_response(api(answers), session, MAIN, "Synthetic prompt",
                                               {"session_id": "cut-off-test", "require_real_model": True},
                                               {"models": [MAIN, BACKUP], "backend": "test"})
    return run, calls


def test_a_cut_off_answer_is_retried_briefly_on_the_same_model(local):
    run, calls = local
    text, execution = run([ProviderRequestError(CUT), GOOD])
    assert text == GOOD
    assert [model for model, _ in calls] == [MAIN, MAIN]
    assert "CUT OFF at the output limit" in calls[1][1] and "much more briefly" in calls[1][1]
    assert [attempt["status"] for attempt in execution["model_attempts"]] == ["failed", "completed"]
    assert execution["model_attempts"][1]["correction"] is True


def test_a_second_cut_off_moves_on_to_the_backup(local):
    run, calls = local
    text, _ = run([ProviderRequestError(CUT), ProviderRequestError(CUT), GOOD])
    assert text == GOOD
    assert [model for model, _ in calls] == [MAIN, MAIN, BACKUP]


def test_one_second_chance_in_total_per_answer(local):
    run, calls = local
    text, _ = run(["no format at all", ProviderRequestError(CUT), GOOD])
    assert text == GOOD
    assert [model for model, _ in calls] == [MAIN, MAIN, BACKUP]  # format correction used, the cut-off is not retried


def test_a_content_filter_stop_is_not_retried(local):
    run, calls = local
    text, _ = run([ProviderRequestError("Provider did not complete the requested response (stopped: content_filter)"), GOOD])
    assert text == GOOD
    assert [model for model, _ in calls] == [MAIN, BACKUP]


def test_only_a_cut_off_counts_as_one():
    assert runtime_module._cut_off(ProviderRequestError(CUT))
    assert runtime_module._cut_off(RuntimeError("deepseek:deepseek-chat did not finish its answer (length)."))
    assert runtime_module._cut_off(RuntimeError("claude:sonnet stopped at the output limit before finishing."))
    assert not runtime_module._cut_off(RuntimeError("did not finish its answer (content_filter)."))
    assert not runtime_module._cut_off(TimeoutError("timed out"))


def test_the_streaming_path_names_why_it_stopped():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "core" / "llm" / "generation.py").read_text(encoding="utf-8")
    assert "did not complete the requested response (stopped: {stopped})" in source
    assert '"Provider did not complete the requested response")' not in source


def test_a_cut_off_online_answer_is_retried_on_the_same_online_model(monkeypatch):
    from core.llm import online
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    monkeypatch.delenv("CONSENSUS_ONLINE_TOKEN_BUDGET", raising=False)
    runtime = runtime_module.MstyRuntime(RuntimeConfig(base_model="base"))
    route = online.parse_route(BELLATOR, "deepseek:deepseek-chat")
    session = runtime.session_registry.get_or_create(BELLATOR)
    prompts = []

    def complete(route, system, prompt, **kwargs):
        prompts.append(prompt)
        if len(prompts) == 1:
            raise online.OnlineModelError(f"{route.label} did not finish its answer (length).")
        return online.OnlineResult(GOOD, 100, 20)
    monkeypatch.setattr(online, "complete", complete)
    context = {"session_id": "online-cut-off", "require_real_model": True, "system_prompt": "S", "max_output_tokens": 50}
    text, execution = runtime._generate_online_response(route, session, "Synthetic prompt", context, "base")
    assert text == GOOD and len(prompts) == 2 and "CUT OFF" in prompts[1]
    assert [attempt["status"] for attempt in execution["model_attempts"]] == ["failed", "completed"]
    assert runtime._online_tokens["online-cut-off"] > 120  # the cut-off call is counted as well

    prompts.clear()
    monkeypatch.setattr(online, "complete", lambda *a, **kw: prompts.append(1) or (_ for _ in ()).throw(
        online.OnlineModelError("deepseek:deepseek-chat did not finish its answer (length).")))
    with pytest.raises(online.OnlineModelError):
        runtime._generate_online_response(route, session, "Synthetic prompt", {**context, "session_id": "again"}, "base")
    assert len(prompts) == 2
