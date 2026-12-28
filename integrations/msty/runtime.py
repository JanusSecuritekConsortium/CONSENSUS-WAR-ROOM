from __future__ import annotations

import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, Iterator, List, Optional

from config.agents import AgentProfile, get_agent_profile
from config.names import AURELIUS
from config.nodes import DEFAULT_NODES, apply_node_overrides, configured_nodes
from config.runtime import RuntimeConfig
from core.llm.backends import MockBackend
from core.llm.generation import GenerationControl, SubmissionCancelled
from core.logging import log_error, log_event


SOURCE_NOT_SUPPLIED = "argument evidence source not supplied"  # core.voting.arguments.validate_argument
FallbackHook = Callable[[str, str, Optional[Dict[str, Any]], Exception], str]
TelemetryHook = Callable[[Dict[str, Any]], None]


def _timed_out(exc: BaseException) -> bool:
    """True when a model call failed by running out of time rather than by answering badly."""
    while exc is not None:
        if isinstance(exc, TimeoutError) or "Timeout" in type(exc).__name__ or "timed out" in str(exc).lower():
            return True
        exc = exc.__cause__
    return False


def correction_request(problems: str) -> str:
    """What a voter is told before its one second chance on the same model, local or online. The problems are
    capped (CORRECTION_PROBLEMS_CHARS) so the message fits the room fit_prompt keeps free for it."""
    from core.prompting.fit import CORRECTION_PROBLEMS_CHARS

    # Proposal 121 (a), owner 26 Dec 2026: "Yes, include them". BELLATOR mistyped an earlier vote's number, was told
    # only that the source was not supplied, put it right, and was then refused for the quote nobody had asked for.
    hint = (" An earlier vote (decision:...) needs its exact id and a short exact quote in a \"quote\" field."
            if SOURCE_NOT_SUPPLIED in problems else "")
    room = CORRECTION_PROBLEMS_CHARS - len(hint)
    if len(problems) > room:
        cut = problems[:room]
        cut = cut[:cut.rfind(", ")] if ", " in cut else cut
        problems = cut.rstrip(" ,") + ", and further problems"
    return ("\n\nYOUR PREVIOUS ANSWER WAS REJECTED for these reasons: " + problems
            + ". Answer again in full, in the required FIELD: value format, fixing exactly these problems." + hint
            + " Every peer in the latest completed round must appear in PEER_RESPONSES, quoting that peer's claim word for word.")


def _check_answer(response: str, node, elapsed: float, backend: str, context: Dict[str, Any], last_chance: bool):
    """Parse a vote answer. On the voter's last chance (its corrected answer), an answer wrong only in its peer
    responses is kept without the faulty ones (owner, 1 Dec 2026). Returns (vote, problems dropped or [])."""
    from core.voting.parser import KEEP_WITHOUT_BAD_PEER_RESPONSES, only_peer_response_problems, parse_vote

    parsed = parse_vote(response, node, elapsed, backend, context)
    if last_chance and only_peer_response_problems(parsed.validation_errors):
        kept = parse_vote(response, node, elapsed, backend, {**context, KEEP_WITHOUT_BAD_PEER_RESPONSES: True})
        if not kept.validation_errors:
            return kept, sorted(set(parsed.validation_errors))
    return parsed, []


def _cut_off(exc: BaseException) -> bool:
    """True when an answer stopped at the output limit; a content filter or any other failure is not one."""
    text = str(exc)
    return ("(stopped: length)" in text or "stopped at the output limit" in text
            or "did not finish its answer (length)" in text)


def cut_off_request() -> str:
    """What a voter is told when its answer was cut off at the output limit (owner, 28 Nov 2026)."""
    return ("\n\nYOUR PREVIOUS ANSWER WAS CUT OFF at the output limit before it was complete, so it was refused."
            " Answer again in full but much more briefly: start directly with VOTE:, use the required FIELD: value"
            " format, keep every field short, and add no introduction, commentary or code block.")


@dataclass
class MstySession:
    session_id: str
    agent_id: str
    profile: AgentProfile
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_used_at: str = field(default_factory=lambda: datetime.now().isoformat())
    turns: int = 0


class SessionRegistry:
    def __init__(self) -> None:
        self._sessions: Dict[str, MstySession] = {}

    def get_or_create(self, agent_id: str) -> MstySession:
        normalized = agent_id.upper()
        if normalized not in self._sessions:
            self._sessions[normalized] = MstySession(
                session_id=uuid.uuid4().hex,
                agent_id=normalized,
                profile=get_agent_profile(normalized),
            )
        session = self._sessions[normalized]
        session.last_used_at = datetime.now().isoformat()
        return session

    def list_sessions(self) -> Dict[str, MstySession]:
        return dict(self._sessions)

    def clear(self, agent_id: Optional[str] = None) -> None:
        if agent_id is None:
            self._sessions.clear()
            return
        self._sessions.pop(agent_id.upper(), None)


OWN_SERVER_WAIT_SECONDS = 600  # Msty's model server restarted within ~6 minutes in test vote 7
OWN_SERVER_POLL_SECONDS = 20
MEMORY_WAIT_SECONDS = 600  # a voter waits this long for memory to free up before it fails openly
# Msty Local AI's address (AURELIUS's assistant and mail-scan models) when it differs from the settings file's;
# set it empty to turn off freeing Local AI during a vote and the time-out note (the tests do) (10.7.0).
LOCAL_AI_ENV = "CONSENSUS_LOCAL_AI_URL"


class MstyRuntime:
    """Session-owning orchestration adapter for Msty-backed agent execution."""

    def __init__(
        self,
        config: Optional[RuntimeConfig] = None,
        fallback_enabled: Optional[bool] = None,
        fallback_hooks: Optional[List[FallbackHook]] = None,
        telemetry_hooks: Optional[List[TelemetryHook]] = None,
        generation_control: GenerationControl | None = None,
    ) -> None:
        self.config = config or RuntimeConfig()
        self.generation_control = generation_control
        self._sleep: Callable[[float], None] = time.sleep
        self.session_registry = SessionRegistry()
        self.fallback_enabled = self.config.mock_fallback_enabled if fallback_enabled is None else fallback_enabled
        self.fallback_hooks = fallback_hooks or []
        self.telemetry_hooks = telemetry_hooks or []
        self.last_execution: Dict[str, Dict[str, Any]] = {}
        self._deliberation_models: Dict[tuple[str, str], tuple[str, str]] = {}
        self._online_tokens: Dict[str, int] = {}
        # Online routes that timed out or could not be reached, for the vote (session id) they failed in (10.20.0,
        # proposal 41): each turn started the route list from the top, so a hung online voter cost a full time-out
        # every round before its local stand-in answered.
        self._unreachable_routes: Dict[str, set] = {}
        # Told while a voter's model waits for free memory, and again once it has room (10.1.2). The talk window
        # uses it to say so up front: before, it only said "thinking" for up to ten minutes and the owner never
        # knew why no answer came.
        self.memory_notice: Optional[Callable[[Dict[str, Any]], None]] = None
        # Set when the owner closes TALK TO A MONOLITH (10.2.0): the talk's turn stops at the next check, and a
        # model it is loading or answering on is unloaded, so the talk no longer holds the voters for minutes.
        # Unlike generation_control it does not switch to the streaming route.
        self.stop_event: Optional[threading.Event] = None

    def send_to_agent(
        self,
        agent_id: str,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        self._check_stop()
        session = self.session_registry.get_or_create(agent_id)
        session.turns += 1
        started = time.perf_counter()
        rendered_prompt = self._render_prompt(session, prompt, context)
        self.last_execution[session.agent_id] = {"status": "pending"}
        provider = self.config.backend
        requested_model = str(
            (context or {}).get("model")
            or self.config.agent_model_overrides.get(session.agent_id)
            or session.profile.model_preference
        )
        execution: Dict[str, Any] = {}
        online_attempts: list[Dict[str, Any]] = []

        if self.config.backend != "mock" and not (context or {}).get("local_only"):
            from core.llm import online

            # The voter's own online model first, then the shared backup, then the local model below.
            vote_id = str((context or {}).get("session_id") or "")
            unreachable = self._routes_unreachable_in(vote_id)
            for route in online.routes_for(session.agent_id):
                if vote_id and route.label in unreachable:
                    online_attempts.append({"model": route.label, "backend": route.backend, "status": "skipped",
                                            "error_type": "OnlineUnreachable",
                                            "error": "timed out or could not be reached earlier in this vote",
                                            "response_time": 0.0})
                    log_event("online_route_skipped", {"agent_id": session.agent_id, "online_model": route.label,
                                                       "session_id": vote_id})
                    continue
                if any(attempt.get("status") in ("failed", "skipped") for attempt in online_attempts):
                    self._report_repair(session.agent_id, "backup", context)
                route_started = time.perf_counter()
                try:
                    response, execution = self._generate_online_response(
                        route, session, rendered_prompt, context or {}, requested_model,
                    )
                    if online_attempts:
                        execution = {**execution, "model_fallback": True, "model_fallback_reason": "online_model_failed",
                                     "model_attempts": online_attempts + execution["model_attempts"]}
                    self.last_execution[session.agent_id] = {"status": "ready", **execution}
                    self._record_telemetry(session, prompt, response, started, route.backend, "ready")
                    return response
                except SubmissionCancelled:
                    self.last_execution[session.agent_id] = {"status": "cancelled", "model": route.label, "backend": route.backend}
                    raise
                except Exception as exc:
                    if vote_id and isinstance(exc, online.OnlineUnreachable):
                        unreachable.add(route.label)
                    online_attempts.append({"model": route.label, "backend": route.backend, "status": "failed",
                                            "error_type": type(exc).__name__, "error": str(exc),
                                            # 10.19.1: the time lost, so tools/vote_timing.py counts it
                                            "response_time": time.perf_counter() - route_started})
                    log_event("online_model_fallback", {"agent_id": session.agent_id, "online_model": route.label,
                                                        "error": str(exc)}, level="WARNING")

        try:
            if self.config.backend == "mock":
                response = self._mock_response(session.agent_id, prompt, context)
                provider = "mock"
            else:
                from integrations.msty import api as api_module

                health = self._provider_health(api_module, configured_nodes(self.config))
                if (context or {}).get("require_real_model"):
                    health = self._await_own_server(api_module, health)
                self._check_stop()
                provider = str(health.get("active_backend") or health.get("backend") or self.config.backend)
                provider_state = str(health.get("status", "offline"))
                if provider_state == "offline":
                    raise RuntimeError(f"Provider offline at {health.get('base_url')}")
                if any(attempt.get("status") in ("failed", "skipped") for attempt in online_attempts):
                    self._report_repair(session.agent_id, "backup", context)
                response, execution = self._generate_real_response(
                    api_module, session, requested_model, rendered_prompt, context or {}, health,
                )
                provider = str(health.get("active_backend") or health.get("backend") or self.config.backend)
            if not response.strip():
                raise RuntimeError("Provider returned an empty response")
            if online_attempts:
                execution = {**execution, "model_fallback": True, "model_fallback_reason": "online_model_failed",
                             "model_attempts": online_attempts + list(execution.get("model_attempts", []))}
            self.last_execution[session.agent_id] = {
                "status": "ready", "model": "mock" if provider == "mock" else requested_model, "backend": provider,
                **execution,
            }
            self._record_telemetry(session, prompt, response, started, provider, "ready")
            return response
        except SubmissionCancelled:
            self.last_execution[session.agent_id] = {"status": "cancelled", "model": requested_model, "backend": provider}
            raise
        except Exception as exc:
            self.last_execution[session.agent_id] = {
                "model": requested_model, "backend": provider,
                **self.last_execution.get(session.agent_id, {}),
                "status": "failed", "error_type": type(exc).__name__,
            }
            if online_attempts:
                # 10.30.0: keep the online routes tried before the local model in the saved turn, online first.
                failed = self.last_execution[session.agent_id]
                failed["model_attempts"] = online_attempts + list(failed.get("model_attempts") or [])
            log_error(
                "msty_runtime_send_error",
                exc,
                {
                    "agent_id": session.agent_id,
                    "session_id": session.session_id,
                    "backend": self.config.backend,
                },
            )
            if (context or {}).get("require_real_model") or self.config.strict_provider_mode or not self.fallback_enabled:
                raise
            log_event(
                "provider_degraded_fallback",
                {
                    "agent_id": session.agent_id,
                    "session_id": session.session_id,
                    "backend": self.config.backend,
                    "fallback": "mock",
                    "error": str(exc),
                },
                level="WARNING",
            )
            response = self._fallback_response(session.agent_id, prompt, context, exc)
            self.last_execution[session.agent_id] = {"status": "degraded", "model": "mock", "backend": "mock-fallback"}
            self._record_telemetry(session, prompt, response, started, "mock-fallback", "degraded")
            return response

    def _routes_unreachable_in(self, vote_id: str) -> set:
        """The online routes that timed out or could not be reached in this vote; only the latest vote is kept."""
        if not vote_id:
            return set()
        if vote_id not in self._unreachable_routes:
            self._unreachable_routes = {vote_id: set()}
        return self._unreachable_routes[vote_id]

    def _generate_online_response(
        self, route, session: MstySession, prompt: str, context: Dict[str, Any], requested_model: str,
    ) -> tuple[str, Dict[str, Any]]:
        from core.llm import online

        deliberation_id = str(context.get("session_id") or "")
        budget = online.token_budget()
        configured_node = configured_nodes(self.config).get(session.agent_id)
        system_prompt = str(context.get("system_prompt") or (configured_node.prompt if configured_node else session.profile.system_prompt))
        execution_line = f"\n\nExecution model: {route.label}. Preserve your assigned monolith instructions and parameters."
        max_tokens = int(context.get("max_output_tokens", configured_node.max_output_tokens if configured_node else 900))
        reserve_usage = route.provider.name in {"codex-cli", "grok-cli", "antigravity-cli"}
        attempts: list[Dict[str, Any]] = []
        correction = ""
        while True:
            used = self._online_tokens.get(deliberation_id, 0)
            if deliberation_id and used >= budget:
                raise online.OnlineModelError(f"Online token budget for this deliberation is used up ({used}/{budget}).")
            call_prompt = prompt + correction + execution_line
            # Use one token per UTF-8 input byte plus the requested output allowance. A call that might not fit is not
            # made, on every online route (proposal 79; before, only on the subscription ones), so the local model
            # answers instead of the vote going over its budget.
            estimated_input = len(system_prompt.encode("utf-8")) + len(call_prompt.encode("utf-8"))
            if route.provider.name == "antigravity-cli":
                estimated_input += online.ANTIGRAVITY_CONTEXT_RESERVE
            estimated_output = max(max_tokens, online.MIN_OUTPUT_TOKENS)
            estimated_total = estimated_input + estimated_output
            if deliberation_id and used + estimated_total > budget:
                raise online.OnlineModelError(
                    f"Estimated {'subscription' if reserve_usage else 'online'} call exceeds the remaining online token budget.")
            if reserve_usage and deliberation_id:
                # Reserve before launch in case usage is missing or the invocation fails.
                self._online_tokens[deliberation_id] = used + estimated_total
            started = time.perf_counter()
            try:
                result = online.complete(
                    route, system_prompt, call_prompt,
                    temperature=float(context.get("temperature", configured_node.temperature if configured_node else 0.2)),
                    max_tokens=max_tokens,
                    control=self.generation_control,
                )
            except online.OnlineModelError as exc:
                # The provider gave no usage for a cut-off answer, so each one, the second too, counts as the whole
                # estimate checked above (28 Dec 2026 review). Before, the output counted as the voter's own limit,
                # below what was really asked for, and a second cut-off was free. Other failures stay uncounted.
                if _cut_off(exc) and deliberation_id and not reserve_usage:
                    self._online_tokens[deliberation_id] = used + estimated_total
                if correction or not context.get("require_real_model") or not _cut_off(exc):
                    raise
                # A cut-off answer gets the one second chance too (owner, 28 Nov 2026).
                attempts.append({"model": route.label, "backend": route.backend, "status": "failed",
                                 "error_type": type(exc).__name__, "error": str(exc),
                                 "response_time": time.perf_counter() - started})
                log_event("online_model_correction", {"agent_id": session.agent_id, "online_model": route.label,
                                                      "problems": "cut off at the output limit"}, level="WARNING")
                correction = cut_off_request()
                self._report_repair(session.agent_id, "correction", context)
                continue
            input_tokens, output_tokens = result.input_tokens, result.output_tokens
            estimate_usage = reserve_usage and input_tokens + output_tokens == 0
            if estimate_usage:
                input_tokens = estimated_input
                output_tokens = max(estimated_output, len(result.text.encode("utf-8")))
            if deliberation_id:
                self._online_tokens[deliberation_id] = used + input_tokens + output_tokens
            attempt = {"model": route.label, "backend": route.backend, "status": "completed",
                       "response_time": time.perf_counter() - started,
                       "input_tokens": input_tokens, "output_tokens": output_tokens,
                       "token_usage_estimated": estimate_usage}
            if correction:
                attempt["correction"] = True
            dropped: list[str] = []
            if context.get("require_real_model") and configured_node:
                parsed, dropped = _check_answer(result.text, configured_node, time.perf_counter() - started, route.backend,
                                                context, bool(correction))
                if dropped:
                    attempt["peer_responses_dropped"] = dropped
                    log_event("peer_responses_dropped", {"agent_id": session.agent_id, "model": route.label,
                                                         "problems": dropped}, level="WARNING")
                if parsed.validation_errors:
                    problems = ", ".join(parsed.validation_errors)
                    if correction:
                        raise ValueError("Invalid deliberation response: " + problems)
                    # One second chance on the same online model, told exactly what was wrong, as local voters get
                    # (owner, 28 Nov 2026). The retry counts against the same online token budget.
                    attempts.append({**attempt, "status": "failed", "error_type": "ValueError",
                                     "error": "Invalid deliberation response: " + problems})
                    log_event("online_model_correction", {"agent_id": session.agent_id, "online_model": route.label,
                                                          "problems": problems}, level="WARNING")
                    correction = correction_request(problems)
                    self._report_repair(session.agent_id, "correction", context)
                    continue
            attempts.append(attempt)
            log_event("online_model_call", {"agent_id": session.agent_id, "local_model": requested_model, **attempt})
            return result.text, {"model": route.label, "backend": route.backend, "model_fallback": False,
                                 "model_fallback_reason": "", "model_attempts": attempts,
                                 **({"peer_responses_dropped": dropped} if dropped else {})}

    def _report_repair(self, agent_id: str, kind: str, context: Optional[Dict[str, Any]]) -> None:
        """10.30.0 (owner, 13 Dec 2026: "now do the repair state"): tell the window that a voter's refused answer is
        being asked again ("correction") or that its backup model is taking over ("backup"). Vote answers only; a
        one-to-one talk shows no repair state. Never fails the answer."""
        context = context or {}
        if not context.get("require_real_model") or context.get("conversation"):
            return
        report = getattr(self.generation_control, "repair", None)
        if report is None:
            return
        try:
            report(agent_id, kind)
        except Exception as exc:  # the window's trouble must not cost the vote an answer
            log_error("repair_report_error", exc, {"agent_id": agent_id, "kind": kind})

    def _generate_real_response(
        self, api_module, session: MstySession, preferred: str, prompt: str,
        context: Dict[str, Any], health: Dict[str, Any],
    ) -> tuple[str, Dict[str, Any]]:
        real_tribunal = bool(context.get("require_real_model"))
        # A one-to-one talk uses the voter's real models, backups and memory rules, but its answer is not a vote.
        vote_answer = real_tribunal and not context.get("conversation")
        models = health.get("models", [])
        matched, _ = api_module.match_model_alias(preferred, models)
        if real_tribunal:
            candidates = api_module.real_model_candidates(session.agent_id, preferred, models, self.config)
        else:
            candidates = [matched] if matched else []
            if not candidates and not self.config.strict_provider_mode and health.get("model_remap_active") and health.get("model_remap_model"):
                candidates = [str(health["model_remap_model"])]
        if not candidates:
            raise RuntimeError(f"Required model unavailable for {session.agent_id}: {preferred}; no real fallback available")
        deliberation_id = str(context.get("session_id") or "")
        key = (deliberation_id, session.agent_id)
        pinned = self._deliberation_models.get(key) if deliberation_id and real_tribunal else None
        if pinned and pinned[0] in candidates:
            candidates.remove(pinned[0])
            candidates.insert(0, pinned[0])
        attempts: list[Dict[str, Any]] = []
        configured_node = configured_nodes(self.config).get(session.agent_id)
        system_prompt = str(context.get("system_prompt") or (configured_node.prompt if configured_node else session.profile.system_prompt))
        last_error: Optional[Exception] = None
        queue: list[tuple[str, str]] = [(model, "") for model in candidates]
        # Each model gets its own one correction (proposal 100 (b), owner 23 Dec 2026: "Backup gets a retry"): in the
        # votes of 22 and 23 Dec BELLATOR's own model had used it, and its backup was refused for one forgotten quote.
        corrected: set[str] = set()
        while queue:
            model, correction = queue.pop(0)
            self._check_stop()
            started = time.perf_counter()
            attempt: Dict[str, Any] = {"model": model, "backend": health.get("active_backend") or health.get("backend") or self.config.backend}
            if correction:
                attempt["correction"] = True
            if correction or attempts:
                self._report_repair(session.agent_id, "correction" if correction else "backup", context)
            try:
                if real_tribunal:
                    # Inside the try: a model that cannot fit in memory moves on to a smaller same-maker backup.
                    self._make_room_for(api_module, health, model)
                call_ended = self._unload_when_stopped(api_module, health.get("base_url"), model)
                try:
                    response = api_module.send_prompt(
                        model, prompt + correction + f"\n\nExecution model: {model}. Preserve your assigned monolith instructions and parameters.",
                        system_prompt=system_prompt, config=self.config, base_url=health.get("base_url"),
                        temperature=float(context.get("temperature", configured_node.temperature if configured_node else 0.2)),
                        max_output_tokens=int(context.get("max_output_tokens", configured_node.max_output_tokens if configured_node else 900)),
                        sampling=dict(context.get("sampling") or (configured_node.sampling() if configured_node else {})),
                        **({"control": self.generation_control} if self.generation_control else {}),
                    )
                finally:
                    call_ended.set()
                self._check_stop()
                if not response.strip():
                    raise RuntimeError("Provider returned an empty response")
                if vote_answer and configured_node:
                    parsed, dropped = _check_answer(response, configured_node, time.perf_counter() - started,
                                                    str(attempt["backend"]), context, bool(correction))
                    if dropped:
                        attempt["peer_responses_dropped"] = dropped
                        log_event("peer_responses_dropped", {"agent_id": session.agent_id, "model": model,
                                                             "problems": dropped}, level="WARNING")
                    if parsed.validation_errors:
                        attempt["raw_response"] = response
                        raise ValueError("Invalid deliberation response: " + ", ".join(parsed.validation_errors))
                attempt.update(status="completed", response_time=time.perf_counter() - started)
                attempts.append(attempt)
                fallback = model != matched
                reason = "preferred_model_unavailable" if not matched else "preferred_model_call_failed"
                if pinned and model == pinned[0]:
                    reason = pinned[1]
                execution = {"model": model, "model_fallback": fallback, "model_fallback_reason": reason if fallback else "", "model_attempts": attempts}
                if attempt.get("peer_responses_dropped"):
                    execution["peer_responses_dropped"] = attempt["peer_responses_dropped"]
                if deliberation_id and real_tribunal:
                    self._deliberation_models[key] = (model, reason)
                if fallback:
                    log_event("real_model_fallback", {"agent_id": session.agent_id, "requested_model": preferred, **execution}, level="WARNING")
                return response, execution
            except SubmissionCancelled:
                raise
            except Exception as exc:
                last_error = exc
                attempt.update(status="failed", error_type=type(exc).__name__, error=str(exc), response_time=time.perf_counter() - started)
                attempts.append(attempt)
                self.last_execution[session.agent_id] = {"status": "failed", "model": model, "backend": attempt["backend"], "model_attempts": list(attempts)}
                self._check_stop()  # a stopped talk tries no backup, also after an error that ends the loop
                # A refused answer's text repeats the cited passage's first words: "The request timed out..." in a
                # passage is no time-out, and "context window" there is no full window (26 Dec review).
                refused = vote_answer and str(exc).startswith("Invalid deliberation response: ")
                if not refused and _timed_out(exc):
                    if real_tribunal and hasattr(api_module, "timeout_note"):
                        last_error = self._note_timeout(api_module, health, exc, attempt, session.agent_id)
                    break  # the provider is busy or still loading; starting another model would only add to the load
                if not refused and "context window" in str(exc):
                    break  # every model on the server shares the same window; a backup would be refused too
                if refused and model not in corrected:
                    # One second chance on the same, already loaded model, told exactly what was wrong.
                    corrected.add(model)
                    problems = str(exc).split(": ", 1)[1]
                    queue.insert(0, (model, correction_request(problems)))
                elif vote_answer and model not in corrected and _cut_off(exc):
                    # A cut-off answer gets the same one second chance, asked to be brief (owner, 28 Nov 2026):
                    # in the 9.23.0 test vote BELLATOR's long first answer stopped the whole vote.
                    corrected.add(model)
                    queue.insert(0, (model, cut_off_request()))
        assert last_error is not None
        raise last_error

    def _note_timeout(self, api_module, health: Dict[str, Any], exc: Exception, attempt: Dict[str, Any],
                      agent_id: str) -> Exception:
        """Add what filled the graphics card to a timed-out voter's record and error (10.7.0). Never fails."""
        if os.environ.get(LOCAL_AI_ENV) == "":
            return exc
        try:
            note = api_module.timeout_note(self._local_ai_url(health.get("base_url")))
        except Exception:
            note = ""
        if not note:
            return exc
        attempt["graphics_at_timeout"] = note
        log_event("voter_timed_out", {"agent_id": agent_id, "model": attempt.get("model"), "note": note},
                  level="WARNING")
        try:
            noted = type(exc)(f"{exc} {note}")
        except Exception:
            return exc
        noted.__cause__ = exc
        return noted

    def _check_stop(self) -> None:
        """Raise SubmissionCancelled when the vote's control was cancelled or the owner stopped the talk."""
        if self.generation_control:
            self.generation_control.check()
        if self.stop_event is not None and self.stop_event.is_set():
            raise SubmissionCancelled("The talk was stopped.")

    def _unload_when_stopped(self, api_module, base_url: Optional[str], model: str) -> threading.Event:
        """While one model call runs, unload that model as soon as the talk is stopped (10.2.0).

        A model loading from the portable drive can take a quarter of an hour, and the call cannot be interrupted
        from here; unloading the model ends it on the server instead. Set the returned event when the call ends.
        """
        ended = threading.Event()
        stop = self.stop_event
        if stop is None or not base_url or not hasattr(api_module, "unload_model"):
            return ended

        def watch() -> None:
            while not ended.is_set():
                if stop.wait(0.5):
                    if not ended.is_set():
                        log_event("talk_model_unloaded_on_stop", {"model": model})
                        api_module.unload_model(base_url, model)
                    return

        threading.Thread(target=watch, name="talk-stop-watch", daemon=True).start()
        return ended

    def _local_ai_url(self, voters_url: Optional[str]) -> str:
        """Msty Local AI's address when it is a different server from the voters' one; "" otherwise."""
        from urllib.parse import urlparse

        configured = os.environ.get(LOCAL_AI_ENV)
        local_ai = str(configured if configured is not None else getattr(self.config, "msty_base_url", "") or "").rstrip("/")
        if not local_ai or not voters_url:
            return ""
        try:
            if urlparse(local_ai).port == urlparse(str(voters_url)).port:
                return ""  # the voters run on Local AI itself: unloading it would unload the voter
        except ValueError:
            return ""
        return local_ai

    def _tell_memory(self, notice: Dict[str, Any]) -> None:
        """Pass a memory-wait notice to the listener, if any. A listener's error never stops the voter."""
        if self.memory_notice is None:
            return
        try:
            self.memory_notice(dict(notice))
        except Exception as error:
            log_error("tribunal_memory_notice_failed", error, {"model": notice.get("model", "")})

    def _make_room_for(self, api_module, health: Dict[str, Any], keep: str) -> None:
        """Unload every other model the router holds, then wait until the voter's model fits beside the rest of the PC.

        Another model left loaded (Aurelius's assistant model, a chat model), or a PC short of RAM, pushes the
        voter's model into swap, where one answer took twenty minutes instead of two (test vote 8). A voter whose
        model still does not fit after MEMORY_WAIT_SECONDS fails openly instead of answering that slowly.
        """
        if not self.config.unload_idle_tribunal_models or not health.get("base_url"):
            return
        base_url = health["base_url"]
        for model in sorted(set(api_module.loaded_models(base_url)) - {keep}):
            if api_module.unload_model(base_url, model):
                log_event("tribunal_model_unloaded", {"model": model, "to_load": keep})
        if not hasattr(api_module, "free_memory_bytes"):
            return
        needed = api_module.model_file_sizes(base_url).get(keep)
        if not needed:
            return
        needed += api_module.MEMORY_HEADROOM_BYTES
        deadline = time.monotonic() + MEMORY_WAIT_SECONDS
        waited = False
        local_ai = self._local_ai_url(base_url) if hasattr(api_module, "unload_ollama_models") else ""
        while True:
            resident = needed - api_module.MEMORY_HEADROOM_BYTES if keep in api_module.loaded_models(base_url) else 0
            free = api_module.free_memory_bytes() + resident
            if free >= needed:
                if waited:
                    self._tell_memory({"model": keep, "waiting": False})
                return
            if local_ai:
                # Msty Local AI is a separate server the voters' router cannot unload. Its models (AURELIUS's
                # assistant, the mail scan's) are freed once when the voter's model does not fit, as background votes
                # do at their start; each reloads on its next use. On 1 Dec 2026 this was done by hand (10.7.0).
                freed = api_module.unload_ollama_models(local_ai)
                local_ai = ""
                if freed:
                    log_event("local_ai_models_unloaded", {"models": freed, "to_load": keep})
                    continue
            gb = lambda value: f"{value / 2**30:.0f} GB"
            if time.monotonic() >= deadline:
                if waited:
                    self._tell_memory({"model": keep, "waiting": False})
                raise RuntimeError(f"Not enough free memory for {keep}: it needs about {gb(needed)} of RAM and graphics "
                                   f"memory, but only about {gb(free)} is free. Close other programs and run the vote again.")
            wait = {"model": keep, "needed_gb": round(needed / 2**30, 1), "free_gb": round(free / 2**30, 1)}
            if not waited:
                waited = True
                log_event("tribunal_waits_for_memory", wait)
            self._tell_memory({**wait, "waiting": True})
            self._sleep(OWN_SERVER_POLL_SECONDS)
            self._check_stop()

    def stream_to_agent(
        self,
        agent_id: str,
        prompt: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Iterator[str]:
        response = self.send_to_agent(agent_id, prompt, context)
        for chunk in self._chunk_response(response):
            yield chunk

    def health_check(self) -> Dict[str, Any]:
        from integrations.msty import api as api_module

        from config.nodes import DEFAULT_NODES

        status = self._provider_health(api_module, configured_nodes(self.config))
        runtime_status = "ready" if status.get("status") == "ready" else "degraded"
        payload = {
            "status": runtime_status,
            "provider": status,
            "fallback_enabled": self.fallback_enabled,
            "strict_provider_mode": self.config.strict_provider_mode,
            "fallback_policy": self.fallback_policy(status),
            "sessions": {
                agent_id: {
                    "session_id": session.session_id,
                    "turns": session.turns,
                    "last_used_at": session.last_used_at,
                }
                for agent_id, session in self.session_registry.list_sessions().items()
            },
        }
        log_event("msty_runtime_health", payload, level="INFO" if runtime_status == "ready" else "WARNING")
        return payload

    def fallback_policy(self, provider_status: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        status = provider_status or self.health_check().get("provider", {})
        provider_state = str(status.get("status", "offline"))
        missing = status.get("missing_required_models", {})
        if self.config.strict_provider_mode:
            mode = "strict"
            action = "fail_if_provider_or_required_model_unavailable"
        elif self.config.real_model_fallback_enabled and missing and status.get("models"):
            mode = "real_model_fallback"
            action = "use_role_fallback_then_base_then_available_real_model"
        elif status.get("model_remap_active"):
            mode = "degraded_model_remap"
            action = f"use_available_model:{status.get('model_remap_model')}"
        elif provider_state == "ready":
            mode = "real"
            action = "use_provider"
        elif provider_state == "degraded":
            mode = "degraded"
            action = "use_available_models_and_mock_missing" if self.fallback_enabled else "fail_missing_models"
        else:
            mode = "offline"
            action = "mock_all_monoliths" if self.fallback_enabled else "fail_provider_offline"
        return {
            "mode": mode,
            "action": action,
            "fallback_enabled": self.fallback_enabled,
            "strict_provider_mode": self.config.strict_provider_mode,
            "missing_required_models": missing,
        }

    def register_fallback_hook(self, hook: FallbackHook) -> None:
        self.fallback_hooks.append(hook)

    def register_telemetry_hook(self, hook: TelemetryHook) -> None:
        self.telemetry_hooks.append(hook)

    def _await_own_server(self, api_module, health: Dict[str, Any]) -> Dict[str, Any]:
        """A tribunal voter runs only on the configured model server (Msty's llama.cpp).

        When that server is down the provider check falls over to another server, such as a separate
        Ollama, and its same-maker model (test vote 7, 17 Nov 2026: a small "mistral:latest" stood in for
        Mistral Small 3.2 and broke the answer format). Instead the voter waits for its own server, which
        Msty restarts by itself within minutes, and fails openly if it stays down."""
        requested = str(health.get("requested_backend") or "")
        deadline = time.monotonic() + OWN_SERVER_WAIT_SECONDS
        waited = False
        while requested and (health.get("active_backend") != requested or health.get("status") == "offline"):
            if time.monotonic() >= deadline:
                raise RuntimeError(f"The {requested} model server is not answering; a tribunal voter does not "
                                   f"switch to {health.get('active_backend') or 'another server'}'s models.")
            if not waited:
                log_event("tribunal_waits_for_model_server", {"requested_backend": requested,
                                                              "active_backend": health.get("active_backend")},
                          level="WARNING")
                waited = True
            self._sleep(OWN_SERVER_POLL_SECONDS)
            self._check_stop()
            if hasattr(api_module, "clear_model_cache"):
                api_module.clear_model_cache()
            health = self._provider_health(api_module, configured_nodes(self.config))
        return health

    def _provider_health(self, api_module, nodes: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        try:
            return api_module.health_check(self.config, nodes)
        except TypeError:
            return api_module.health_check(self.config)

    def _fallback_response(
        self,
        agent_id: str,
        prompt: str,
        context: Optional[Dict[str, Any]],
        error: Exception,
    ) -> str:
        for hook in self.fallback_hooks:
            response = hook(agent_id, prompt, context, error)
            if response:
                return response
        return self._mock_response(agent_id, prompt, context)

    def _mock_response(self, agent_id: str, prompt: str, context: Optional[Dict[str, Any]]) -> str:
        if agent_id in DEFAULT_NODES:
            return MockBackend().complete(DEFAULT_NODES[agent_id], prompt, context or {})
        if agent_id == AURELIUS:
            return (
                "AURELIUS STATUS: degraded mock runtime active.\n"
                "SUMMARY: Msty provider is unavailable or mock mode is selected.\n"
                "NEXT_ACTION: Continue local operation and submit proposals through ARBITER when ready."
            )
        return (
            "VOTE: ABSTAIN\n"
            "CONFIDENCE: 0.50\n"
            f"REASONING: Mock fallback for {agent_id} has no specialized runtime profile.\n"
            "RISKS: provider unavailable\n"
            "CONDITIONS: verify Msty provider health\n"
        )

    def _render_prompt(
        self,
        session: MstySession,
        prompt: str,
        context: Optional[Dict[str, Any]],
    ) -> str:
        if context and context.get("conversation"):
            return prompt  # a one-to-one talk (core.monolith_chat) carries only the conversation itself
        # Monolith prompts already contain the complete machine context. Repeating
        # peer rounds here can exceed the local model's context window.
        context_block = f"\n\nContext:\n{context}" if context and "Shared machine context:" not in prompt else ""
        return (
            f"Agent: {session.agent_id}\n"
            f"Session: {session.session_id}\n"
            f"Memory scope: {session.profile.memory_scope}\n"
            f"{context_block}\n\n"
            f"Prompt:\n{prompt}"
        )

    def _record_telemetry(
        self,
        session: MstySession,
        prompt: str,
        response: str,
        started: float,
        provider: str,
        status: str,
    ) -> None:
        elapsed = time.perf_counter() - started
        telemetry = {
            "agent_id": session.agent_id,
            "session_id": session.session_id,
            "provider": provider,
            "status": status,
            "latency_seconds": round(elapsed, 6),
            "prompt_tokens_estimate": self._estimate_tokens(prompt),
            "response_tokens_estimate": self._estimate_tokens(response),
            "turns": session.turns,
        }
        log_event("msty_runtime_telemetry", telemetry, level="INFO" if status == "ready" else "WARNING")
        for hook in self.telemetry_hooks:
            hook(telemetry)

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        return max(1, len(text.split()))

    @staticmethod
    def _chunk_response(response: str, chunk_size: int = 240) -> Iterator[str]:
        for index in range(0, len(response), chunk_size):
            yield response[index : index + chunk_size]


__all__ = ["MstyRuntime", "MstySession", "SessionRegistry"]
