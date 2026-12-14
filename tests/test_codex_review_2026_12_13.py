"""The three minor fixes of the 13 Dec 2026 Codex review, released in 10.30.0. Example data only; no model is called
and no window opens."""
from __future__ import annotations

import json

import httpx
import pytest

from config.names import BELLATOR
from config.runtime import RuntimeConfig
from core.llm import generation, online
from core.llm.backends import ProviderRequestError
from integrations.msty import api
from integrations.msty.runtime import MstyRuntime
from tests.argument_fixture import argument_fields
from tests.test_repair_state_10_30_0 import GOOD, Reports, local_runtime, quiet_runtime, vote_context  # noqa: F401


# ---- 1. a streamed answer cut off at the output limit is refused -------------------------------------------------

def _stream(last: dict):
    lines = [{"response": "VOTE: APPROVE\nCONFIDENCE: 0.9\n", "done": False}, last]
    body = "".join(json.dumps(line) + "\n" for line in lines)

    def handler(request):
        if request.url.path == "/api/generate":
            return httpx.Response(200, text=body, headers={"content-type": "application/x-ndjson"})
        return httpx.Response(404)
    return handler


def _generate(monkeypatch, handler):
    real = httpx.AsyncClient
    monkeypatch.setattr(generation.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return generation.generate_response("http://fixture", {"model": "m", "prompt": "p", "options": {}},
                                        generation.GenerationControl(timeout=10))


@pytest.mark.parametrize("reason", ["length", "content_filter"])
def test_a_streamed_answer_cut_off_at_the_limit_is_refused(monkeypatch, reason):
    with pytest.raises(ProviderRequestError, match=f"stopped: {reason}"):
        _generate(monkeypatch, _stream({"response": "", "done": True, "done_reason": reason}))


def test_a_streamed_answer_that_stopped_normally_still_passes(monkeypatch):
    text = _generate(monkeypatch, _stream({"response": "", "done": True, "done_reason": "stop"}))
    assert text.startswith("VOTE: APPROVE")


# ---- 2. when every route fails, the online attempts stay in the saved turn --------------------------------------

def test_failed_online_and_local_attempts_are_both_kept_online_first(monkeypatch):
    def send(model, prompt, *a, **kw):
        raise RuntimeError("model crashed")
    runtime = local_runtime(monkeypatch, send)
    route = online.parse_route(BELLATOR, "deepseek:deepseek-chat")
    monkeypatch.setattr(online, "routes_for", lambda agent: [route])

    def down(*a, **kw):
        raise online.OnlineModelError("route down")
    monkeypatch.setattr(online, "complete", down)
    with pytest.raises(Exception):
        runtime.send_to_agent(BELLATOR, "Review prototype", vote_context())
    attempts = runtime.last_execution[BELLATOR]["model_attempts"]
    assert attempts[0]["model"] == route.label and attempts[0]["status"] == "failed"
    assert len(attempts) >= 2
    assert any(attempt.get("model") == "preferred" for attempt in attempts[1:])


# ---- 3. a backup after a skipped (unreachable) route shows the repair state -------------------------------------

def test_a_backup_after_a_route_skipped_as_unreachable_reports_backup(monkeypatch):
    runtime = MstyRuntime(RuntimeConfig(base_model="base"))
    runtime.generation_control = Reports()
    runtime._record_telemetry = lambda *a, **kw: None
    first, second = (online.parse_route(BELLATOR, "deepseek:deepseek-chat"),
                     online.parse_route(BELLATOR, "deepseek:deepseek-reasoner"))
    asked = []

    def complete(route, *a, **kw):
        asked.append((route.label, list(runtime.generation_control.seen)))
        return online.OnlineResult(GOOD + argument_fields("Reviewed", BELLATOR), 10, 5)
    monkeypatch.setattr(online, "complete", complete)
    monkeypatch.setattr(online, "routes_for", lambda agent: [first, second])
    runtime._routes_unreachable_in("repair-skip").add(first.label)
    runtime.send_to_agent(BELLATOR, "Synthetic prompt", {"session_id": "repair-skip", "require_real_model": True})
    assert runtime.generation_control.seen == [(BELLATOR, "backup")]
    assert asked == [(second.label, [(BELLATOR, "backup")])]
