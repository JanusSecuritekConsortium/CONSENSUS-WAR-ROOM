from __future__ import annotations

import asyncio
import json
import re
import os
import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from pydantic import BaseModel, Field

from config.agents import AGENT_PROFILES
from config.names import ARBITER
from config.runtime import RuntimeConfig
from config.version import SYSTEM_VERSION
from core.analytics.decision_metrics import build_decision_summary, summary_to_csv
from core.history import migrate_legacy_history, result_to_dict
from core.llm.backends import OllamaBackend, ProviderRequestError, chat_sampling
from core.logging import log_event
from core.models import NodeIdentity, TribunalResult
from core.paths import ARBITER_DIR, HISTORY_PATH, SYSTEM_ROOT
from core.themes import THEMES, resolve_theme_key
from core.tribunal import Tribunal
from core.voting.rules import ConsensusRules
from integrations.msty.runtime import MstyRuntime


MSTY_CLAW_SERVICE = "http://127.0.0.1:11964"
# By number, not "localhost": Windows tries localhost over IPv6 first and loses about 2 seconds a request
# before the llama.cpp server, which listens on IPv4, answers (10.21.1).
MSTY_LLAMA_CPP_SERVICE = "http://127.0.0.1:11454"
OLLAMA_DIRECT = "http://127.0.0.1:11434"
DEFAULT_MSTY_BASE_URL = MSTY_CLAW_SERVICE
DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
BACKEND_FALLBACK_ORDER = ("msty-llama-cpp", "ollama-direct")
MODEL_CACHE_PATH = ARBITER_DIR / "provider_model_cache.json"
DEFAULT_MODEL_CACHE_TTL_SECONDS = 120
READINESS_RETRY_BACKENDS = {"msty-llama-cpp"}
DEFAULT_READINESS_RETRY_ATTEMPTS = 3
DEFAULT_READINESS_RETRY_DELAY_SECONDS = 2.0


# The longest one live listener may take to receive an event (30 Dec review).
EVENT_SEND_SECONDS = 5.0


class TribunalEventHub:
    """Small in-process broadcaster for bounded public tribunal lifecycle events."""

    def __init__(self) -> None:
        self._connections: list[Any] = []

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: Any) -> None:
        await websocket.accept()
        if websocket not in self._connections:
            self._connections.append(websocket)

    def disconnect(self, websocket: Any) -> None:
        self._connections = [item for item in self._connections if item is not websocket]

    async def broadcast(self, event: Dict[str, Any]) -> None:
        """Send the event to every listener at once. One that fails or takes too long is disconnected, so it cannot
        hold up the answer that waits for this (30 Dec review)."""
        async def send(websocket: Any) -> None:
            try:
                await asyncio.wait_for(websocket.send_json(event), timeout=EVENT_SEND_SECONDS)
            except Exception:
                self.disconnect(websocket)

        await asyncio.gather(*(send(websocket) for websocket in list(self._connections)))


def _api_event(event_type: str, **payload: Any) -> Dict[str, Any]:
    return {
        "type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **payload,
    }


class ConsensusRequest(BaseModel):
    query: str = Field(..., min_length=1)
    theme: Optional[str] = None
    backend: Optional[str] = None
    sequential: Optional[bool] = None
    minimum_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    proposal_only: bool = False  # 10.16.0: a real vote's voters read only the query


class OwnerAnswerRequest(BaseModel):
    answer: str = ""
    stop: bool = False
    question_set: Optional[str] = None  # the id shown with the questions; an answer to an earlier set is refused


class MstyLiveContextRequest(BaseModel):
    query: str = Field(..., min_length=1)
    theme: Optional[str] = None
    backend: Optional[str] = None
    sequential: Optional[bool] = None


def _canonical_backend(backend: str) -> str:
    if backend in {"ollama", "ollama-direct"}:
        return "ollama-direct"
    if backend == "msty-local":
        return "msty-llama-cpp"
    return backend


def _endpoint_source_from_source(source: object) -> str:
    value = str(source or "").lower()
    if value.startswith("env_"):
        return "env"
    if value.startswith("config_"):
        return "config"
    if value.startswith("default_"):
        return "default"
    return "default"


def _model_cache_ttl(config: RuntimeConfig) -> int:
    raw = os.getenv("CONSENSUS_MODEL_CACHE_TTL")
    if raw:
        try:
            return max(0, int(raw))
        except ValueError:
            pass
    return max(0, int(getattr(config, "model_cache_ttl_seconds", DEFAULT_MODEL_CACHE_TTL_SECONDS)))


def _readiness_retry_policy(candidate: Dict[str, str]) -> Dict[str, Any]:
    enabled = candidate.get("backend") in READINESS_RETRY_BACKENDS
    attempts = DEFAULT_READINESS_RETRY_ATTEMPTS
    delay_seconds = DEFAULT_READINESS_RETRY_DELAY_SECONDS
    raw_attempts = os.getenv("CONSENSUS_READINESS_RETRY_ATTEMPTS")
    raw_delay = os.getenv("CONSENSUS_READINESS_RETRY_DELAY_SECONDS")
    if raw_attempts:
        try:
            attempts = max(1, int(raw_attempts))
        except ValueError:
            pass
    if raw_delay:
        try:
            delay_seconds = max(0.0, float(raw_delay))
        except ValueError:
            pass
    return {"enabled": enabled, "attempts": attempts, "delay_seconds": delay_seconds}


def _readiness_meta(
    candidate: Dict[str, str],
    result: str = "NOT_NEEDED",
    warmup_retries: int = 0,
    last_error: str = "",
) -> Dict[str, Any]:
    policy = _readiness_retry_policy(candidate)
    return {
        "enabled": bool(policy["enabled"]),
        "attempts": int(policy["attempts"]),
        "delay_seconds": float(policy["delay_seconds"]),
        "result": result if policy["enabled"] else "NOT_NEEDED",
        "warmup_retries": warmup_retries,
        "last_error": last_error,
    }


def _fallback_reason_from_probe_chain(probe_chain: Iterable[Dict[str, Any]]) -> str:
    for probe in probe_chain:
        retry = probe.get("readiness_retry", {}) if isinstance(probe, dict) else {}
        if isinstance(retry, dict) and retry.get("result") == "FAILED_AFTER_RETRY":
            return "endpoint unreachable after readiness retry"
    return "endpoint unreachable"


def _readiness_summary_from_probe_chain(
    probe_chain: Iterable[Dict[str, Any]],
    default: Dict[str, Any],
) -> Dict[str, Any]:
    selected: Dict[str, Any] | None = None
    for probe in probe_chain:
        retry = probe.get("readiness_retry", {}) if isinstance(probe, dict) else {}
        if isinstance(retry, dict) and retry.get("enabled"):
            selected = retry
            if retry.get("result") in {"READY_AFTER_RETRY", "FAILED_AFTER_RETRY"}:
                return retry
    return selected or default


def _load_model_cache() -> Dict[str, Any]:
    if not MODEL_CACHE_PATH.exists():
        return {"version": 1, "entries": {}}
    try:
        payload = json.loads(MODEL_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and isinstance(payload.get("entries"), dict):
            return payload
        log_event("model_cache_unreadable", {"path": str(MODEL_CACHE_PATH), "error": "unexpected shape"}, level="WARN")
    except Exception as exc:  # start from an empty cache, but say that the saved one was dropped
        log_event("model_cache_unreadable", {"path": str(MODEL_CACHE_PATH), "error": type(exc).__name__}, level="WARN")
    return {"version": 1, "entries": {}}


def _save_model_cache(cache: Dict[str, Any]) -> None:
    MODEL_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    # A random part too (10.19.0): on Windows two saves a moment apart can read the same time_ns.
    tmp_path = MODEL_CACHE_PATH.with_name(f"{MODEL_CACHE_PATH.name}.{os.getpid()}.{time.time_ns()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        tmp_path.replace(MODEL_CACHE_PATH)
    finally:
        # After a successful replace the temporary file is gone; after a failure it must not be left behind.
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _cache_key(backend: str, endpoint: str, api_shape: str) -> str:
    return f"{backend}|{endpoint.rstrip('/')}|{api_shape or 'unknown'}"


def clear_model_cache() -> None:
    if MODEL_CACHE_PATH.exists():
        MODEL_CACHE_PATH.unlink()


def _endpoint_reachable(base_url: str, timeout: float = 1.25) -> tuple[bool, str]:
    from core.llm import backends

    if backends.requests is None:
        return True, "requests_unavailable"
    normalized = base_url.rstrip("/")
    for path in ("/health", "/v1/models", "/api/tags", "/models", "/props", "/slots", "/"):
        try:
            response = backends.requests.get(f"{normalized}{path}", timeout=timeout)
            if 200 <= response.status_code < 500 and response.status_code != 404:
                return True, f"{path}:{response.status_code}"
            last_error = f"{path}:{response.status_code}"
        except _provider_exceptions() as exc:
            last_error = str(exc)
    return False, last_error if "last_error" in locals() else "endpoint unreachable"


def validate_health_endpoint(base_url: str, timeout: float = 0.35) -> Dict[str, Any]:
    reachable, reason = _endpoint_reachable(base_url, timeout=timeout)
    return {
        "valid": reachable,
        "reason": reason,
        "checked_paths": ["/health", "/v1/models", "/api/tags", "/models", "/props", "/slots", "/"],
    }


def _retry_endpoint_reachability(candidate: Dict[str, str]) -> tuple[bool, str, Dict[str, Any]]:
    policy = _readiness_retry_policy(candidate)
    if not policy["enabled"]:
        return False, "readiness retry not enabled", _readiness_meta(candidate)
    last_reason = "endpoint unreachable"
    for attempt in range(1, int(policy["attempts"]) + 1):
        if attempt > 1 and float(policy["delay_seconds"]) > 0:
            time.sleep(float(policy["delay_seconds"]))
        reachable, reason = _endpoint_reachable(candidate["base_url"])
        last_reason = reason
        if reachable:
            return True, reason, _readiness_meta(candidate, "READY_AFTER_RETRY", attempt, reason)
    return False, last_reason, _readiness_meta(candidate, "FAILED_AFTER_RETRY", int(policy["attempts"]), last_reason)


def _enumerate_candidate_models(candidate: Dict[str, str]) -> tuple[str, list[str], str, Dict[str, Any] | None]:
    backend = OllamaBackend(base_url=candidate["base_url"])
    models = normalize_model_names(backend.list_models())
    api_shape = "ollama_compatible"
    probe_shape: Dict[str, Any] | None = None
    if not models:
        probe_shape = _probe_api_shape(candidate["base_url"])
        if probe_shape.get("reachable"):
            api_shape = ", ".join(probe_shape.get("api_shapes", []) or ["reachable_unknown"])
            models = normalize_model_names(probe_shape.get("models", []) or [])
    return backend.base_url, models, api_shape, probe_shape


def _retry_model_enumeration(candidate: Dict[str, str]) -> tuple[bool, str, list[str], str, Dict[str, Any] | None, Dict[str, Any]]:
    policy = _readiness_retry_policy(candidate)
    if not policy["enabled"]:
        return False, candidate["base_url"], [], "unknown", None, _readiness_meta(candidate)
    last_error = ""
    for attempt in range(1, int(policy["attempts"]) + 1):
        if attempt > 1 and float(policy["delay_seconds"]) > 0:
            time.sleep(float(policy["delay_seconds"]))
        try:
            base_url, models, api_shape, probe_shape = _enumerate_candidate_models(candidate)
            return True, base_url, models, api_shape, probe_shape, _readiness_meta(
                candidate,
                "READY_AFTER_RETRY",
                attempt,
                last_error,
            )
        except _provider_exceptions() as exc:
            last_error = str(exc)
    return False, candidate["base_url"], [], "unknown", None, _readiness_meta(
        candidate,
        "FAILED_AFTER_RETRY",
        int(policy["attempts"]),
        last_error,
    )


def _find_cached_model_payload(candidate: Dict[str, str], ttl_seconds: int) -> tuple[Dict[str, Any] | None, Dict[str, Any]]:
    now = time.time()
    cache = _load_model_cache()
    newest_valid: Dict[str, Any] | None = None
    stale_match: Dict[str, Any] | None = None
    for key, entry in (cache.get("entries") or {}).items():
        if entry.get("backend") != candidate["backend"] or entry.get("endpoint") != candidate["base_url"]:
            continue
        age = now - float(entry.get("timestamp", 0))
        entry = dict(entry)
        entry["cache_key"] = key
        entry["cache_age_seconds"] = round(age, 2)
        entry["ttl_seconds"] = ttl_seconds
        if age <= ttl_seconds:
            if newest_valid is None or float(entry.get("timestamp", 0)) > float(newest_valid.get("timestamp", 0)):
                newest_valid = entry
        elif stale_match is None or float(entry.get("timestamp", 0)) > float(stale_match.get("timestamp", 0)):
            stale_match = entry
    if newest_valid:
        return newest_valid, {
            "cache_status": "hit",
            "cache_age_seconds": newest_valid.get("cache_age_seconds"),
            "stale_cache": None,
        }
    return None, {
        "cache_status": "miss",
        "cache_reason": "expired" if stale_match else "absent",
        "stale_cache": stale_match,
    }


def _write_model_payload_cache(
    candidate: Dict[str, str],
    api_shape: str,
    models: list[str],
    latency_ms: float,
    ttl_seconds: int,
) -> Dict[str, Any]:
    now = time.time()
    cache = _load_model_cache()
    entries = {
        key: value
        for key, value in dict(cache.get("entries") or {}).items()
        if not (value.get("backend") == candidate["backend"] and value.get("endpoint") == candidate["base_url"])
    }
    key = _cache_key(candidate["backend"], candidate["base_url"], api_shape)
    entry = {
        "backend": candidate["backend"],
        "endpoint": candidate["base_url"],
        "api_shape": api_shape,
        "model_source": candidate["backend"],
        "models": models,
        "alias_matches": {},
        "timestamp": now,
        "ttl_seconds": ttl_seconds,
        "latency_ms_original": latency_ms,
        "from_cache": False,
    }
    entries[key] = entry
    _save_model_cache({"version": 1, "entries": entries})
    return entry


def _update_model_cache_alias_matches(backend: str, endpoint: str, api_shape: str, alias_matches: Dict[str, Any]) -> None:
    if not alias_matches:
        return
    cache = _load_model_cache()
    entries = dict(cache.get("entries") or {})
    key = _cache_key(backend, endpoint, api_shape)
    if key not in entries:
        for candidate_key, entry in entries.items():
            if entry.get("backend") == backend and entry.get("endpoint") == endpoint:
                key = candidate_key
                break
    if key in entries:
        entry = dict(entries[key])
        entry["alias_matches"] = alias_matches
        entries[key] = entry
        _save_model_cache({"version": 1, "entries": entries})


def _provider_exceptions() -> tuple[type[BaseException], ...]:
    from core.llm import backends

    if backends.requests is None:
        return (ProviderRequestError, RuntimeError)
    return (
        ProviderRequestError,
        RuntimeError,
        backends.requests.ConnectionError,
        backends.requests.Timeout,
        backends.requests.RequestException,
    )


def _provider_candidates(config: Optional[RuntimeConfig] = None) -> list[Dict[str, str]]:
    runtime_config = config or RuntimeConfig()
    candidates: list[Dict[str, str]] = []

    def add(source: str, backend: str, base_url: Optional[str], endpoint_source: str) -> None:
        if not base_url:
            return
        candidate = {
            "source": source,
            "endpoint_source": endpoint_source,
            "backend": backend,
            "base_url": base_url.rstrip("/"),
        }
        if not any(
            item["backend"] == candidate["backend"] and item["base_url"] == candidate["base_url"]
            for item in candidates
        ):
            candidates.append(candidate)

    if runtime_config.backend == "mock":
        return [{"source": "config_backend", "endpoint_source": "config", "backend": "mock", "base_url": ""}]

    def add_backend(backend: str) -> None:
        if backend == "msty-claw":
            add("env_consensus_msty_base_url", "msty-claw", os.getenv("CONSENSUS_MSTY_BASE_URL"), "env")
            add("env_msty_base_url", "msty-claw", os.getenv("MSTY_BASE_URL"), "env")
            add("config_msty_claw", "msty-claw", runtime_config.msty_base_url, "config")
            add("default_msty_claw_service", "msty-claw", MSTY_CLAW_SERVICE, "default")
        elif backend == "msty-llama-cpp":
            add("env_consensus_msty_base_url", "msty-llama-cpp", os.getenv("CONSENSUS_MSTY_BASE_URL"), "env")
            add("env_msty_base_url", "msty-llama-cpp", os.getenv("MSTY_BASE_URL"), "env")
            add("config_msty_llama_cpp", "msty-llama-cpp", runtime_config.msty_llama_cpp_base_url, "config")
            add("env_msty_llama_cpp", "msty-llama-cpp", os.getenv("MSTY_LLAMA_CPP_BASE_URL"), "env")
            add("default_msty_llama_cpp", "msty-llama-cpp", MSTY_LLAMA_CPP_SERVICE, "default")
        elif backend == "ollama-direct":
            add("config_ollama", "ollama-direct", runtime_config.ollama_base_url, "config")
            add("env_ollama", "ollama-direct", os.getenv("OLLAMA_BASE_URL"), "env")
            add("default_ollama_direct", "ollama-direct", OLLAMA_DIRECT, "default")

    requested_backend = _canonical_backend(runtime_config.backend)
    backend_order = [requested_backend]
    backend_order.extend(backend for backend in BACKEND_FALLBACK_ORDER if backend != requested_backend)
    for backend in backend_order:
        add_backend(backend)
    return candidates


def resolve_provider(config: Optional[RuntimeConfig] = None) -> Dict[str, Any]:
    runtime_config = config or RuntimeConfig()
    candidates = _provider_candidates(runtime_config)
    concrete_candidates = [candidate for candidate in candidates if candidate.get("base_url")]
    requested_backend = _canonical_backend(runtime_config.backend)
    requested_endpoint = concrete_candidates[0]["base_url"] if concrete_candidates else DEFAULT_MSTY_BASE_URL
    return {
        "provider": "msty",
        "requested_backend": requested_backend,
        "requested_endpoint": requested_endpoint,
        "requested_endpoint_source": concrete_candidates[0].get("endpoint_source") if concrete_candidates else "default",
        "candidate_priority": candidates,
        "default_backend": _canonical_backend(RuntimeConfig().backend),
        "mock_selected": runtime_config.backend == "mock",
    }


def resolve_provider_base_url(config: Optional[RuntimeConfig] = None) -> str:
    resolution = resolve_provider(config)
    return str(resolution.get("requested_endpoint") or DEFAULT_MSTY_BASE_URL)


def required_model_map(
    nodes: Optional[Dict[str, NodeIdentity]] = None,
    config: Optional[RuntimeConfig] = None,
) -> Dict[str, str]:
    overrides = (config.agent_model_overrides if config else {}) or {}
    required = {ARBITER: overrides.get(ARBITER, AGENT_PROFILES[ARBITER].model_preference)}
    if nodes:
        from config.nodes import voter_model  # the vote's own rule (proposal 55)
        required.update({agent_id: voter_model(config, agent_id, node.model) for agent_id, node in nodes.items()})
    return required


def normalize_model_names(models: Iterable[Any]) -> list[str]:
    names: list[str] = []
    for model in models:
        candidate = ""
        if isinstance(model, str) and model:
            candidate = model
        elif isinstance(model, dict) and model.get("name"):
            candidate = str(model["name"])
        elif isinstance(model, dict) and model.get("id"):
            candidate = str(model["id"])
        elif isinstance(model, dict) and model.get("model"):
            candidate = str(model["model"])
        if candidate and candidate.strip().lower() not in {"none", "null", "unknown"}:
            names.append(candidate)
    return names


def _models_from_payload(payload: Any) -> tuple[list[str], str]:
    if isinstance(payload, list):
        return normalize_model_names(payload), "list"
    if not isinstance(payload, dict):
        return [], "unknown"
    for key, schema in (
        ("models", "ollama_models"),
        ("data", "openai_models"),
        ("slots", "llama_cpp_slots"),
        ("model_path", "llama_cpp_props"),
        ("model_alias", "llama_cpp_props"),
        ("model_name", "llama_cpp_props"),
        ("model", "single_model"),
        ("name", "single_name"),
        ("id", "single_id"),
    ):
        if key not in payload:
            continue
        value = payload[key]
        if isinstance(value, list):
            return normalize_model_names(value), schema
        if isinstance(value, str):
            return [value], schema
    nested = payload.get("result") or payload.get("response")
    if isinstance(nested, (dict, list)):
        return _models_from_payload(nested)
    return [], "json_no_models"


def normalize_model_alias(model_name: str) -> str:
    normalized = model_name.lower().strip()
    for suffix in (":latest", ".gguf", "-gguf", "_gguf", ".q4_k_s", "-q4_k_s", "_q4_k_s", ".q4", "-q4", "_q4"):
        normalized = normalized.replace(suffix, "")
    return "".join(character for character in normalized if character.isalnum())


def match_model_alias(required_model: str, available_models: Iterable[str]) -> tuple[Optional[str], str]:
    available = list(available_models)
    if required_model in available:
        return required_model, "exact"
    required_key = normalize_model_alias(required_model)
    for model in available:
        if normalize_model_alias(model) == required_key:
            return model, "normalized"
    for model in available:
        model_key = normalize_model_alias(model)
        if len(required_key) >= 4 and len(model_key) >= 4 and (
            required_key.startswith(model_key)
            or model_key.startswith(required_key)
            or required_key in model_key
            or model_key in required_key
        ):
            return model, "alias"
    return None, "missing"


def resolve_required_model_aliases(
    required: Dict[str, str],
    available_models: Iterable[str],
) -> tuple[Dict[str, str], Dict[str, str], Dict[str, Dict[str, str]]]:
    models = list(available_models)
    missing: Dict[str, str] = {}
    resolved: Dict[str, str] = {}
    alias_matches: Dict[str, Dict[str, str]] = {}
    for agent_id, configured_model in required.items():
        matched_model, match_type = match_model_alias(configured_model, models)
        if matched_model:
            resolved[agent_id] = matched_model
            if matched_model != configured_model or match_type != "exact":
                alias_matches[agent_id] = {
                    "configured": configured_model,
                    "resolved": matched_model,
                    "match_type": match_type,
                }
        else:
            missing[agent_id] = configured_model
    return missing, resolved, alias_matches


def is_assistant_model(model: str) -> bool:
    """True for the personal assistant's models (AURELIUS, Ajax), judged from the name."""
    return any(name in model.lower() for name in ("aurelius", "ajax"))


def real_model_candidates(
    agent_id: str, preferred: str, models: Iterable[str], config: RuntimeConfig,
) -> list[str]:
    """Resolve real provider models in preferred, role fallback, base, available order."""
    available = list(dict.fromkeys(
        model for model in normalize_model_names(models)
        if model.strip().lower() not in {"mock", "mock-fallback"}
        # AURELIUS's own models never stand in for a voter (owner, 2027-01-01).
        and (not is_assistant_model(model) or is_assistant_model(preferred or ""))
    ))
    candidates: list[str] = []
    configured = [preferred]
    same_maker = getattr(config, "backups_same_maker_only", False)
    if config.real_model_fallback_enabled and not config.strict_provider_mode:
        configured.extend(config.agent_model_fallbacks.get(agent_id, []))
        configured.append(config.base_model)
    # When the voter's own model is not installed, its maker still rules out other known labs' models
    # (Codex review 2026-11-24). Models of unknown maker stay allowed then: they are the owner's own
    # local models, which also stand in when an online voter fails.
    anchor = model_maker(preferred or "")

    def allowed(model: str) -> bool:
        if not same_maker:
            return True
        if candidates:
            return same_model_maker(candidates[0], model)
        maker = model_maker(model)
        return not anchor or not maker or maker == anchor

    for model in configured:
        if model:
            matched, _ = match_model_alias(model, available)
            if matched and matched not in candidates and allowed(matched):
                candidates.append(matched)
    if config.real_model_fallback_enabled and not config.strict_provider_mode:
        # Prefer conversational models over specialized encoders or routers.
        ordered = sorted(available, key=lambda model: any(
            token in model.lower() for token in ("embed", "rerank", "router", "ui-tars")
        ))
        # Never sweep into giant models: loading one fills RAM and jams the PC (maxim 13).
        candidates.extend(
            model for model in ordered
            if model not in candidates and not is_giant_model(model) and allowed(model)
        )
    return candidates


# Checked in order: fine-tunes name their builder before the base family (Hermes on Llama is Nous).
MODEL_MAKERS = (
    ("Nous Research", ("hermes", "nous")),
    ("NVIDIA", ("nemotron",)),
    ("Mistral AI", ("mistral", "mixtral", "codestral", "devstral", "magistral", "ministral", "pixtral")),
    ("Google", ("gemma", "gemini")),
    ("Alibaba", ("qwen", "qwq")),
    ("DeepSeek", ("deepseek",)),
    ("Meta", ("llama",)),
    ("Microsoft", ("phi-", "phi3", "phi4")),
    ("01.AI", ("yi-", "yi:")),
    ("IBM", ("granite",)),
    ("Cohere", ("command-r", "aya")),
    ("OpenAI", ("gpt-oss",)),
    ("Zhipu AI", ("glm",)),
    ("Ai2", ("olmo",)),
)


def model_maker(model: str) -> str:
    """The lab that made a model, judged from its name; '' when unknown."""
    name = model.lower().rsplit("/", 1)[-1] if "/" in model else model.lower()
    for text in (name, model.lower()):
        for maker, keys in MODEL_MAKERS:
            if any(key in text for key in keys):
                return maker
    return ""


def same_model_maker(first: str, second: str) -> bool:
    """True only when both models come from the same known maker."""
    maker = model_maker(first)
    return bool(maker) and maker == model_maker(second)


GIANT_MODEL_BILLIONS = 40


def is_giant_model(model: str) -> bool:
    """True for models of 40B parameters or more, judged from the name (e.g. 'Llama-3.3-70B')."""
    sizes = [float(size) for size in re.findall(r"(?<![\dx.])(\d+(?:\.\d+)?)b(?![a-z])", model.lower())]
    return bool(sizes) and max(sizes) >= GIANT_MODEL_BILLIONS


def model_availability_report(
    required: Dict[str, str],
    available_models: Iterable[str],
    resolved_required: Optional[Dict[str, str]] = None,
    remapped_model: Optional[str] = None,
) -> list[Dict[str, Any]]:
    models = list(available_models)
    resolved = dict(resolved_required or {})
    report: list[Dict[str, Any]] = []
    for agent_id, configured_model in required.items():
        resolved_model = resolved.get(agent_id)
        if resolved_model:
            status = "remapped" if remapped_model and resolved_model == remapped_model and configured_model != remapped_model else "ready"
            match_type = "resolved"
        else:
            matched_model, match_type = match_model_alias(configured_model, models)
            resolved_model = matched_model
            status = "ready" if matched_model else "missing"
        report.append(
            {
                "agent_id": agent_id,
                "required_model": configured_model,
                "resolved_model": resolved_model,
                "status": status,
                "match_type": match_type,
            }
        )
    return report


def list_models(config: Optional[RuntimeConfig] = None) -> Dict[str, Any]:
    runtime_config = config or RuntimeConfig()
    requested_backend = _canonical_backend(runtime_config.backend)
    ttl_seconds = _model_cache_ttl(runtime_config)
    if runtime_config.backend == "mock":
        return {
            "backend": "mock",
            "active_backend": "mock",
            "selected_backend": "mock",
            "requested_backend": "mock",
            "requested_endpoint": None,
            "requested_backend_status": "ready",
            "endpoint_source": "config",
            "fallback_active": False,
            "fallback_reason": None,
            "probe_chain": [],
            "status": "ready",
            "base_url": None,
            "selected_endpoint": None,
            "models": ["mock"],
            "model_count": 1,
            "latency_ms": 0,
            "model_cache": {"status": "bypass", "reason": "mock_backend", "ttl_seconds": ttl_seconds},
            "readiness_retry": {"enabled": False, "attempts": 0, "delay_seconds": 0.0, "result": "NOT_NEEDED", "warmup_retries": 0},
            "from_cache": False,
        }

    resolution = resolve_provider(runtime_config)
    candidates = [candidate for candidate in resolution["candidate_priority"] if candidate.get("base_url")]
    first_endpoint = str(resolution["requested_endpoint"])
    last_error = ""
    probe_chain: list[Dict[str, Any]] = []
    requested_probe: Dict[str, Any] | None = None
    for candidate in candidates:
        started = time.perf_counter()
        if not runtime_config.refresh_model_cache and ttl_seconds > 0:
            readiness_meta = _readiness_meta(candidate)
            cached, cache_meta = _find_cached_model_payload(candidate, ttl_seconds)
            if cached:
                reachable, reachability_reason = _endpoint_reachable(candidate["base_url"])
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                if not reachable and _readiness_retry_policy(candidate)["enabled"]:
                    retry_reachable, retry_reason, readiness_meta = _retry_endpoint_reachability(candidate)
                    if retry_reachable:
                        reachable = True
                        reachability_reason = retry_reason
                        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                if reachable:
                    probe_entry = {
                        "backend": candidate["backend"],
                        "base_url": candidate["base_url"],
                        "source": candidate["source"],
                        "status": "ready",
                        "latency_ms": elapsed_ms,
                        "model_count": len(cached.get("models", []) or []),
                        "error": None,
                        "health_endpoint": {"valid": True, "reason": reachability_reason},
                        "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                    }
                    probe_chain.append(probe_entry)
                    if requested_probe is None and candidate["backend"] == requested_backend:
                        requested_probe = probe_entry
                    fallback_active = candidate["backend"] != requested_backend or candidate["base_url"] != first_endpoint
                    return {
                        "backend": candidate["backend"],
                        "active_backend": candidate["backend"],
                        "requested_backend": requested_backend,
                        "requested_endpoint": first_endpoint,
                        "requested_backend_status": (requested_probe or probe_entry)["status"],
                        "source": candidate["source"],
                        "status": "ready",
                        "base_url": candidate["base_url"],
                        "models": list(cached.get("models", []) or []),
                        "model_count": len(cached.get("models", []) or []),
                        "latency_ms": elapsed_ms,
                        "fallback_active": fallback_active,
                        "fallback_reason": _fallback_reason_from_probe_chain(probe_chain) if fallback_active else None,
                        "probe_chain": probe_chain,
                        "api_shape": str(cached.get("api_shape") or "cached"),
                        "model_source": str(cached.get("model_source") or candidate["backend"]),
                        "raw_routes": [],
                        "model_cache": {
                            "status": "hit",
                            "age_seconds": cache_meta.get("cache_age_seconds"),
                            "ttl_seconds": ttl_seconds,
                            "latency_ms_original": cached.get("latency_ms_original"),
                            "current_check_latency_ms": elapsed_ms,
                            "reason": reachability_reason,
                        },
                        "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                        "from_cache": True,
                    }
                probe_chain.append(
                    {
                        "backend": candidate["backend"],
                        "base_url": candidate["base_url"],
                        "source": candidate["source"],
                        "status": "offline",
                        "latency_ms": elapsed_ms,
                        "model_count": 0,
                        "error": reachability_reason,
                        "stale_cache_available": True,
                        "stale_cache_age_seconds": cache_meta.get("cache_age_seconds"),
                        "readiness_retry": readiness_meta,
                    }
                )
                last_error = reachability_reason
                continue
        try:
            readiness_meta = _readiness_meta(candidate)
            base_url, models, api_shape, probe_shape = _enumerate_candidate_models(candidate)
            health_endpoint = (
                {
                    "valid": True,
                    "reason": f"{api_shape}:models_enumerated",
                    "checked_paths": ["/v1/models", "/api/tags", "/models", "/props", "/slots"],
                }
                if models
                else validate_health_endpoint(base_url)
            )
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            if not models and probe_shape and probe_shape.get("reachable"):
                probe_entry = {
                    "backend": candidate["backend"],
                    "base_url": base_url,
                    "source": candidate["source"],
                    "status": "degraded",
                    "latency_ms": elapsed_ms,
                    "model_count": 0,
                    "error": "models_not_enumerated",
                    "health_endpoint": health_endpoint,
                    "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                }
                probe_chain.append(probe_entry)
                if requested_probe is None and candidate["backend"] == requested_backend:
                    requested_probe = probe_entry
                fallback_active = candidate["backend"] != requested_backend or base_url != first_endpoint
                return {
                    "backend": candidate["backend"],
                    "active_backend": candidate["backend"],
                    "requested_backend": requested_backend,
                    "requested_endpoint": first_endpoint,
                    "requested_backend_status": (requested_probe or probe_entry)["status"],
                    "source": candidate["source"],
                    "status": "degraded",
                    "base_url": base_url,
                    "models": [],
                    "model_count": 0,
                    "latency_ms": elapsed_ms,
                    "fallback_active": fallback_active,
                    "fallback_reason": _fallback_reason_from_probe_chain(probe_chain) if fallback_active else None,
                    "probe_chain": probe_chain,
                    "api_shape": api_shape,
                    "model_source": candidate["backend"],
                    "degraded_reason": "models_not_enumerated",
                    "raw_routes": probe_shape.get("raw_routes", []),
                    "health_endpoint": health_endpoint,
                    "model_cache": {
                        "status": "miss",
                        "reason": "forced_refresh" if runtime_config.refresh_model_cache else "models_not_enumerated",
                        "ttl_seconds": ttl_seconds,
                    },
                    "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                    "from_cache": False,
                }
            probe_entry = {
                "backend": candidate["backend"],
                "base_url": base_url,
                "source": candidate["source"],
                "status": "ready",
                "latency_ms": elapsed_ms,
                "model_count": len(models),
                "error": None,
                "health_endpoint": health_endpoint,
                "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
            }
            probe_chain.append(probe_entry)
            if requested_probe is None and candidate["backend"] == requested_backend:
                requested_probe = probe_entry
            fallback_active = candidate["backend"] != requested_backend or base_url != first_endpoint
            if fallback_active:
                log_event(
                    "provider_runtime_switch",
                    {
                        "requested_backend": requested_backend,
                        "active_backend": candidate["backend"],
                        "base_url": candidate["base_url"],
                        "source": candidate["source"],
                        "fallback_reason": _fallback_reason_from_probe_chain(probe_chain),
                    },
                    level="INFO",
                )
            cache_entry = _write_model_payload_cache(candidate, api_shape, models, elapsed_ms, ttl_seconds)
            return {
                "backend": candidate["backend"],
                "active_backend": candidate["backend"],
                "requested_backend": requested_backend,
                "requested_endpoint": first_endpoint,
                "requested_backend_status": (requested_probe or probe_entry)["status"],
                "source": candidate["source"],
                "status": "ready",
                "base_url": base_url,
                "models": models,
                "model_count": len(models),
                "latency_ms": elapsed_ms,
                "fallback_active": fallback_active,
                "fallback_reason": _fallback_reason_from_probe_chain(probe_chain) if fallback_active else None,
                "probe_chain": probe_chain,
                "api_shape": api_shape,
                "model_source": candidate["backend"],
                "raw_routes": probe_shape.get("raw_routes", []) if probe_shape else [],
                "health_endpoint": health_endpoint,
                "model_cache": {
                    "status": "refresh" if runtime_config.refresh_model_cache else "miss",
                    "reason": "forced_refresh" if runtime_config.refresh_model_cache else "absent_or_expired",
                    "ttl_seconds": ttl_seconds,
                    "latency_ms_original": cache_entry.get("latency_ms_original"),
                    "current_check_latency_ms": elapsed_ms,
                },
                "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                "from_cache": False,
            }
        except _provider_exceptions() as exc:
            last_error = str(exc)
            readiness_meta = _readiness_meta(candidate, "WARMING_UP", 0, last_error)
            if _readiness_retry_policy(candidate)["enabled"]:
                probe_chain.append(
                    {
                        "backend": candidate["backend"],
                        "base_url": candidate["base_url"],
                        "source": candidate["source"],
                        "status": "warming_up",
                        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                        "model_count": 0,
                        "error": str(exc),
                        "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                    }
                )
                retry_ready, retry_base_url, retry_models, retry_api_shape, retry_probe_shape, readiness_meta = _retry_model_enumeration(candidate)
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                if retry_ready:
                    retry_health_endpoint = (
                        {
                            "valid": True,
                            "reason": f"{retry_api_shape}:models_enumerated",
                            "checked_paths": ["/v1/models", "/api/tags", "/models", "/props", "/slots"],
                        }
                        if retry_models
                        else validate_health_endpoint(retry_base_url)
                    )
                    if not retry_models and retry_probe_shape and retry_probe_shape.get("reachable"):
                        probe_entry = {
                            "backend": candidate["backend"],
                            "base_url": retry_base_url,
                            "source": candidate["source"],
                            "status": "degraded",
                            "latency_ms": elapsed_ms,
                            "model_count": 0,
                            "error": "models_not_enumerated",
                            "health_endpoint": retry_health_endpoint,
                            "readiness_retry": readiness_meta,
                        }
                        probe_chain.append(probe_entry)
                        if requested_probe is None and candidate["backend"] == requested_backend:
                            requested_probe = probe_entry
                        fallback_active = candidate["backend"] != requested_backend or retry_base_url != first_endpoint
                        return {
                            "backend": candidate["backend"],
                            "active_backend": candidate["backend"],
                            "requested_backend": requested_backend,
                            "requested_endpoint": first_endpoint,
                            "requested_backend_status": (requested_probe or probe_entry)["status"],
                            "source": candidate["source"],
                            "status": "degraded",
                            "base_url": retry_base_url,
                            "models": [],
                            "model_count": 0,
                            "latency_ms": elapsed_ms,
                            "fallback_active": fallback_active,
                            "fallback_reason": _fallback_reason_from_probe_chain(probe_chain) if fallback_active else None,
                            "probe_chain": probe_chain,
                            "api_shape": retry_api_shape,
                            "model_source": candidate["backend"],
                            "degraded_reason": "models_not_enumerated",
                            "raw_routes": retry_probe_shape.get("raw_routes", []),
                            "health_endpoint": retry_health_endpoint,
                            "model_cache": {
                                "status": "miss",
                                "reason": "forced_refresh" if runtime_config.refresh_model_cache else "models_not_enumerated",
                                "ttl_seconds": ttl_seconds,
                            },
                            "readiness_retry": readiness_meta,
                            "from_cache": False,
                        }
                    probe_entry = {
                        "backend": candidate["backend"],
                        "base_url": retry_base_url,
                        "source": candidate["source"],
                        "status": "ready",
                        "latency_ms": elapsed_ms,
                        "model_count": len(retry_models),
                        "error": None,
                        "health_endpoint": retry_health_endpoint,
                        "readiness_retry": _readiness_summary_from_probe_chain(probe_chain, readiness_meta),
                    }
                    probe_chain.append(probe_entry)
                    if requested_probe is None and candidate["backend"] == requested_backend:
                        requested_probe = probe_entry
                    fallback_active = candidate["backend"] != requested_backend or retry_base_url != first_endpoint
                    cache_entry = _write_model_payload_cache(candidate, retry_api_shape, retry_models, elapsed_ms, ttl_seconds)
                    return {
                        "backend": candidate["backend"],
                        "active_backend": candidate["backend"],
                        "requested_backend": requested_backend,
                        "requested_endpoint": first_endpoint,
                        "requested_backend_status": (requested_probe or probe_entry)["status"],
                        "source": candidate["source"],
                        "status": "ready",
                        "base_url": retry_base_url,
                        "models": retry_models,
                        "model_count": len(retry_models),
                        "latency_ms": elapsed_ms,
                        "fallback_active": fallback_active,
                        "fallback_reason": _fallback_reason_from_probe_chain(probe_chain) if fallback_active else None,
                        "probe_chain": probe_chain,
                        "api_shape": retry_api_shape,
                        "model_source": candidate["backend"],
                        "raw_routes": retry_probe_shape.get("raw_routes", []) if retry_probe_shape else [],
                        "health_endpoint": retry_health_endpoint,
                        "model_cache": {
                            "status": "refresh" if runtime_config.refresh_model_cache else "miss",
                            "reason": "forced_refresh" if runtime_config.refresh_model_cache else "absent_or_expired",
                            "ttl_seconds": ttl_seconds,
                            "latency_ms_original": cache_entry.get("latency_ms_original"),
                            "current_check_latency_ms": elapsed_ms,
                        },
                        "readiness_retry": readiness_meta,
                        "from_cache": False,
                    }
                last_error = readiness_meta.get("last_error") or last_error
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            probe_entry = {
                "backend": candidate["backend"],
                "base_url": candidate["base_url"],
                "source": candidate["source"],
                "status": "offline",
                "latency_ms": elapsed_ms,
                "model_count": 0,
                "error": last_error or str(exc),
                "readiness_retry": readiness_meta,
            }
            probe_chain.append(probe_entry)
            if requested_probe is None and candidate["backend"] == requested_backend:
                requested_probe = probe_entry
            log_event(
                "provider_probe_unreachable",
                {
                    "requested_backend": requested_backend,
                    "candidate_backend": candidate["backend"],
                    "base_url": candidate["base_url"],
                    "source": candidate["source"],
                    "error": last_error or str(exc),
                },
                level="WARN",
            )

    if last_error:
        log_event(
            "provider_model_list_offline",
            {"backend": runtime_config.backend, "base_url": first_endpoint, "error": last_error},
            level="WARN",
        )
    return {
        "backend": requested_backend,
        "active_backend": requested_backend,
        "requested_backend": requested_backend,
        "requested_endpoint": first_endpoint,
        "requested_backend_status": (requested_probe or {}).get("status", "offline"),
        "endpoint_source": resolution.get("requested_endpoint_source", "default"),
        "status": "offline",
        "base_url": first_endpoint,
        "models": [],
        "model_count": 0,
        "latency_ms": None,
        "error": last_error or "provider offline",
        "fallback_active": False,
        "fallback_reason": None,
        "probe_chain": probe_chain,
        "api_shape": "unknown",
        "model_source": None,
        "model_cache": {
            "status": "miss",
            "reason": "backend_unreachable",
            "ttl_seconds": ttl_seconds,
        },
        "readiness_retry": (requested_probe or {}).get("readiness_retry", {}),
        "from_cache": False,
    }


def _probe_api_shape(base_url: str) -> Dict[str, Any]:
    from core.llm import backends

    normalized = base_url.rstrip("/")
    result: Dict[str, Any] = {
        "base_url": normalized,
        "reachable": False,
        "api_shapes": [],
        "models": [],
        "model_count": 0,
        "errors": {},
        "raw_routes": [],
    }
    if backends.requests is None:
        result["errors"]["requests"] = "requests package unavailable"
        return result

    probes = {
        "/": "root",
        "/v1/models": "openai_models",
        "/v1/chat/completions": "openai_chat",
        "/v1/completions": "openai_completions",
        "/models": "models",
        "/api/tags": "ollama_tags",
        "/api/models": "api_models",
        "/api/generate": "ollama_generate",
        "/props": "llama_cpp_props",
        "/slots": "llama_cpp_slots",
        "/health": "health",
        "/docs": "docs",
        "/openapi.json": "openapi",
    }
    for path, shape in probes.items():
        route: Dict[str, Any] = {
            "path": path,
            "status_code": None,
            "content_type": "",
            "detected_schema": "none",
            "models": [],
            "rejection_reason": "",
        }
        try:
            response = backends.requests.get(f"{normalized}{path}", timeout=3)
            route["status_code"] = response.status_code
            route["content_type"] = response.headers.get("content-type", "")
            response.raise_for_status()
            result["reachable"] = True
            if "json" in str(route["content_type"]).lower():
                payload = response.json()
                models, schema = _models_from_payload(payload)
                route["detected_schema"] = schema
            else:
                body = response.text.strip()
                models = [body] if path not in {"/", "/health"} and 0 < len(body) <= 160 else []
                route["detected_schema"] = shape if path in {"/docs"} else "non_json"
                route["rejection_reason"] = "" if models else "non_json_response"
            if models:
                result["api_shapes"].append(shape)
            result["models"].extend(model for model in models if model not in result["models"])
            route["models"] = models
        except _provider_exceptions() as exc:
            result["errors"][path] = str(exc)
            route["rejection_reason"] = str(exc)
        except ValueError as exc:
            result["errors"][path] = f"invalid json: {exc}"
            route["rejection_reason"] = f"invalid json: {exc}"
        finally:
            result["raw_routes"].append(route)
    result["model_count"] = len(result["models"])
    return result


def provider_diagnostics(config: Optional[RuntimeConfig] = None) -> Dict[str, Any]:
    runtime_config = config or RuntimeConfig()
    endpoints: list[Dict[str, str]] = [
        {
            "name": "MSTY_CLAW_SERVICE",
            "backend": "msty-claw",
            "base_url": MSTY_CLAW_SERVICE,
            "role": "Msty Claw / tool orchestration bridge",
        },
        {
            "name": "MSTY_LLAMA_CPP_SERVICE",
            "backend": "msty-llama-cpp",
            "base_url": MSTY_LLAMA_CPP_SERVICE,
            "role": "local model inference runtime",
        },
        {
            "name": "OLLAMA_DIRECT",
            "backend": "ollama-direct",
            "base_url": OLLAMA_DIRECT,
            "role": "lowest-priority Ollama direct fallback runtime",
        },
    ]

    def add(name: str, backend: str, base_url: Optional[str], role: str) -> None:
        if not base_url:
            return
        normalized = base_url.rstrip("/")
        if any(item["base_url"] == normalized and item["name"] == name for item in endpoints):
            return
        endpoints.append({"name": name, "backend": backend, "base_url": normalized, "role": role})

    add("EXPLICIT_MSTY_CLAW_BASE_URL", "msty-claw", os.getenv("MSTY_BASE_URL"), "explicit Msty Claw override")
    add("CONFIGURED_MSTY_CLAW_BASE_URL", "msty-claw", runtime_config.msty_base_url, "configured Msty Claw endpoint")
    add("EXPLICIT_OLLAMA_BASE_URL", "ollama-direct", os.getenv("OLLAMA_BASE_URL"), "explicit Ollama override")
    add("CONFIGURED_OLLAMA_BASE_URL", "ollama-direct", runtime_config.ollama_base_url, "configured Ollama endpoint")
    add(
        "EXPLICIT_MSTY_LLAMA_CPP_BASE_URL",
        "msty-llama-cpp",
        os.getenv("MSTY_LLAMA_CPP_BASE_URL"),
        "explicit LLaMA.cpp override",
    )
    add(
        "CONFIGURED_MSTY_LLAMA_CPP_BASE_URL",
        "msty-llama-cpp",
        runtime_config.msty_llama_cpp_base_url,
        "configured LLaMA.cpp endpoint",
    )

    diagnostics = []
    seen_urls: set[str] = set()
    for endpoint in endpoints:
        key = f"{endpoint['name']}|{endpoint['base_url']}"
        if key in seen_urls:
            continue
        seen_urls.add(key)
        shape = _probe_api_shape(endpoint["base_url"])
        classification = _classify_service(endpoint["backend"], shape)
        diagnostics.append({**endpoint, **shape, **classification})
    return {"endpoints": diagnostics, "candidate_priority": resolve_provider(runtime_config)["candidate_priority"]}


def _classify_service(backend: str, shape: Dict[str, Any]) -> Dict[str, str]:
    if not shape.get("reachable"):
        return {"service_classification": "unknown", "model_inference": "offline"}
    inference_shapes = {
        "openai_models",
        "ollama_tags",
        "models",
        "api_models",
        "llama_cpp_props",
        "llama_cpp_slots",
        "single_model",
    }
    inference_capable = bool(set(shape.get("api_shapes", [])) & inference_shapes) and bool(shape.get("models"))
    if backend == "msty-claw":
        return {
            "service_classification": "inference_capable" if inference_capable else "tool_bridge",
            "model_inference": "compatible" if inference_capable else "optional / not assumed",
        }
    if backend == "msty-llama-cpp":
        return {
            "service_classification": "inference_runtime" if inference_capable else "unknown",
            "model_inference": "expected" if inference_capable else "expected but not enumerated",
        }
    if backend == "ollama-direct":
        return {
            "service_classification": "inference_runtime" if inference_capable else "unknown",
            "model_inference": "expected" if inference_capable else "expected but not enumerated",
        }
    return {"service_classification": "unknown", "model_inference": "unknown"}


def loaded_models(base_url: str) -> list[str]:
    """Models a llama.cpp router reports as loaded or loading; empty for providers without per-model status."""
    from core.llm import backends

    try:
        response = backends.requests.get(f"{base_url.rstrip('/')}/v1/models", timeout=5)
        response.raise_for_status()
        entries = response.json().get("data", [])
    except Exception:
        return []
    return [str(entry.get("id")) for entry in entries
            if isinstance(entry, dict) and str((entry.get("status") or {}).get("value")) in {"loaded", "loading"}]


MEMORY_HEADROOM_BYTES = 3 * 2**30  # the model's working memory and the rest of the PC need this beside the file
API_TICKET_POLL_SECONDS = 5  # how often a web API call looks at its background vote
# 10.1.0: a real vote's request returns its ticket after at most this long instead of staying open for the whole
# vote (an hour or more on local models), so a caller with a time limit can still follow and answer it with
# GET /consensus/<ticket> (Codex review 2026-11-28, proposal 4).
API_TICKET_WAIT_SECONDS = 30


def free_gpu_bytes() -> int:
    """Free graphics memory reported by nvidia-smi; 0 when it cannot be read."""
    import subprocess

    try:
        completed = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                                   capture_output=True, text=True, timeout=10,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return sum(int(line) for line in completed.stdout.split() if line.strip().isdigit()) * 2**20
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def gpu_memory_gb() -> Optional[tuple[float, float]]:
    """(used, total) graphics memory in GB from nvidia-smi; None when it cannot be read."""
    import subprocess

    try:
        completed = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                                   capture_output=True, text=True, timeout=10,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        rows = [[float(part) for part in line.split(",")] for line in completed.stdout.splitlines() if line.strip()]
        if not rows:
            return None
        return sum(row[0] for row in rows) / 1024, sum(row[1] for row in rows) / 1024
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def timeout_note(local_ai_url: str = "") -> str:
    """For a voter that ran out of time: how full the graphics card was and what Msty Local AI held (10.7.0).

    On 1 Dec 2026 BELLATOR timed out because the mail scan loaded a model beside it; the record only said
    "Read timed out", and the cause had to be found by hand. "" when nothing can be read.
    """
    parts = []
    gpu = gpu_memory_gb()
    if gpu:
        parts.append(f"the graphics card had {gpu[0]:.1f} of {gpu[1]:.1f} GB in use")
    held = ollama_loaded_models(local_ai_url) if local_ai_url else []
    if held:
        parts.append("Msty Local AI (AURELIUS and its mail scan) held " + ", ".join(held))
    return ("When it ran out of time, " + "; ".join(parts) + ".") if parts else ""


def free_memory_bytes() -> int:
    """Free RAM plus free graphics memory: what a model loaded now can use without pushing the PC into swap."""
    import psutil

    return psutil.virtual_memory().available + free_gpu_bytes()


def model_file_sizes(base_url: str) -> Dict[str, int]:
    """Bytes of each model file a llama.cpp router would load; empty for providers that do not say."""
    from core.llm import backends

    try:
        response = backends.requests.get(f"{base_url.rstrip('/')}/v1/models", timeout=5)
        response.raise_for_status()
        entries = response.json().get("data", [])
    except Exception:
        return {}
    sizes: Dict[str, int] = {}
    for entry in entries:
        args = list(((entry or {}).get("status") or {}).get("args") or []) if isinstance(entry, dict) else []
        if "--model" in args[:-1]:
            try:
                sizes[str(entry.get("id"))] = Path(args[args.index("--model") + 1]).stat().st_size
            except OSError:
                continue
    return sizes


def ollama_loaded_models(base_url: str) -> list[str]:
    """The models an Ollama-compatible server (Msty Local AI) holds now; empty when it cannot tell."""
    from core.llm import backends

    try:
        response = backends.requests.get(f"{base_url.rstrip('/')}/api/ps", timeout=5)
        response.raise_for_status()
        return [str(item.get("name")) for item in response.json().get("models", []) if item.get("name")]
    except Exception:
        return []


def unload_ollama_models(base_url: str) -> list[str]:
    """Unload every model an Ollama-compatible server holds; each reloads on its next use. Returns the names."""
    from core.llm import backends

    base = base_url.rstrip("/")
    names = ollama_loaded_models(base)
    freed = []
    for name in names:
        try:
            if backends.requests.post(f"{base}/api/generate", json={"model": name, "keep_alive": 0}, timeout=30).ok:
                freed.append(name)
        except Exception:
            continue
    return freed


def unload_model(base_url: str, model: str) -> bool:
    """Ask a llama.cpp router to unload a model; it reloads on its next use. False when that is not possible."""
    from core.llm import backends

    try:
        response = backends.requests.post(f"{base_url.rstrip('/')}/models/unload", json={"model": model}, timeout=30)
        return response.ok
    except Exception:
        return False


def send_prompt(
    model: str,
    prompt: str,
    system_prompt: Optional[str] = None,
    config: Optional[RuntimeConfig] = None,
    base_url: Optional[str] = None,
    temperature: float = 0.2,
    max_output_tokens: int = 900,
    control=None,
    sampling: Optional[Dict[str, float]] = None,
) -> str:
    runtime_config = config or RuntimeConfig()
    backend = OllamaBackend(base_url=base_url or resolve_provider_base_url(runtime_config),
                            timeout=runtime_config.generation_timeout_seconds)
    full_prompt = f"{system_prompt.strip()}\n\n{prompt}" if system_prompt else prompt
    payload = {
        "model": model,
        "prompt": full_prompt,
        "stream": False,
        "options": {"temperature": temperature, "num_predict": max_output_tokens, **(sampling or {})},
    }
    if control is not None:
        from core.llm.generation import generate_response
        return generate_response(backend.base_url, payload, control)
    response = backend_requests_post(backend, payload)
    return response.get("response", "")


def health_check(
    config: Optional[RuntimeConfig] = None,
    nodes: Optional[Dict[str, NodeIdentity]] = None,
) -> Dict[str, Any]:
    runtime_config = config or RuntimeConfig()
    required = required_model_map(nodes, runtime_config)
    if runtime_config.backend == "mock":
        return {
            "backend": "mock",
            "active_backend": "mock",
            "requested_backend": "mock",
            "requested_endpoint": None,
            "requested_backend_status": "ready",
            "endpoint_source": "config",
            "status": "ready",
            "base_url": None,
            "models": ["mock"],
            "latency_ms": 0,
            "model_count": 1,
            "required_models": required,
            "missing_required_models": {},
            "model_status": {agent_id: "mock" for agent_id in required},
            "model_availability_report": model_availability_report(required, ["mock"], required),
            "mode": "READY",
            "degraded_reason": None,
            "model_remap_active": False,
            "model_remap_model": None,
            "resolved_required_models": required,
            "model_alias_matches": {},
            "fallback_active": False,
            "fallback_reason": None,
            "probe_chain": [],
            "api_shape": "mock",
            "model_source": "mock",
            "model_cache": {"status": "bypass", "reason": "mock_backend", "ttl_seconds": _model_cache_ttl(runtime_config)},
            "readiness_retry": {"enabled": False, "attempts": 0, "delay_seconds": 0.0, "result": "NOT_NEEDED", "warmup_retries": 0},
            "from_cache": False,
            "mock_fallback_enabled": runtime_config.mock_fallback_enabled,
            "strict_provider_mode": runtime_config.strict_provider_mode,
        }
    try:
        model_payload = list_models(runtime_config)
        if model_payload.get("status") == "offline":
            return {
                "backend": model_payload.get("active_backend", runtime_config.backend),
                "active_backend": model_payload.get("active_backend", runtime_config.backend),
                "selected_backend": model_payload.get("active_backend", runtime_config.backend),
                "requested_backend": model_payload.get("requested_backend", _canonical_backend(runtime_config.backend)),
                "requested_endpoint": model_payload.get("requested_endpoint"),
                "requested_backend_status": model_payload.get("requested_backend_status", "offline"),
                "source": model_payload.get("source"),
                "endpoint_source": model_payload.get("endpoint_source")
                or _endpoint_source_from_source(model_payload.get("source")),
                "status": "offline",
                "base_url": model_payload["base_url"],
                "selected_endpoint": model_payload["base_url"],
                "models": [],
                "latency_ms": model_payload["latency_ms"],
                "model_count": 0,
                "required_models": required,
                "missing_required_models": required,
                "model_status": {agent_id: "offline" for agent_id in required},
                "model_availability_report": model_availability_report(required, []),
                "mode": "OFFLINE",
                "degraded_reason": model_payload.get("degraded_reason"),
                "model_remap_active": False,
                "model_remap_model": None,
                "resolved_required_models": {},
                "model_alias_matches": {},
                "fallback_active": runtime_config.mock_fallback_enabled,
                "fallback_reason": model_payload.get("fallback_reason") or "endpoint unreachable",
                "probe_chain": model_payload.get("probe_chain", []),
                "api_shape": model_payload.get("api_shape", "unknown"),
                "model_source": model_payload.get("model_source"),
                "health_endpoint": model_payload.get("health_endpoint", {}),
                "model_cache": model_payload.get("model_cache", {}),
                "readiness_retry": model_payload.get("readiness_retry", {}),
                "from_cache": bool(model_payload.get("from_cache")),
                "mock_fallback_enabled": runtime_config.mock_fallback_enabled,
                "strict_provider_mode": runtime_config.strict_provider_mode,
                "error": model_payload.get("error", "provider offline"),
            }
        models = normalize_model_names(model_payload["models"])
        missing, resolved_required, alias_matches = resolve_required_model_aliases(required, models)
        remap_model = models[0] if models and missing and runtime_config.use_available_model_fallback else None
        effective_required_models = dict(resolved_required)
        if remap_model:
            for agent_id in missing:
                effective_required_models[agent_id] = remap_model
        availability_report = model_availability_report(
            required,
            models,
            effective_required_models,
            remapped_model=remap_model,
        )
        _update_model_cache_alias_matches(
            str(model_payload.get("active_backend") or model_payload.get("backend")),
            str(model_payload.get("base_url") or ""),
            str(model_payload.get("api_shape") or "unknown"),
            alias_matches,
        )
        status = "ready" if not missing else "degraded"
        mode = "READY" if not missing else ("DEGRADED_MODEL_REMAP" if remap_model else "DEGRADED")
        if remap_model:
            log_event(
                "model_remap_active",
                {
                    "model": remap_model,
                    "active_backend": model_payload.get("active_backend", model_payload.get("backend")),
                    "missing_required_models": missing,
                },
                level="WARN",
            )
        return {
            "backend": model_payload.get("active_backend", model_payload["backend"]),
            "active_backend": model_payload.get("active_backend", model_payload["backend"]),
            "selected_backend": model_payload.get("active_backend", model_payload["backend"]),
            "requested_backend": model_payload.get("requested_backend", _canonical_backend(runtime_config.backend)),
            "requested_endpoint": model_payload.get("requested_endpoint"),
            "requested_backend_status": model_payload.get("requested_backend_status"),
            "source": model_payload.get("source"),
            "endpoint_source": model_payload.get("endpoint_source")
            or _endpoint_source_from_source(model_payload.get("source")),
            "status": status,
            "base_url": model_payload["base_url"],
            "selected_endpoint": model_payload["base_url"],
            "models": models,
            "real_model_fallback_candidates": {
                agent_id: real_model_candidates(agent_id, model, models, runtime_config)
                for agent_id, model in required.items()
            },
            "latency_ms": model_payload["latency_ms"],
            "model_count": len(models),
            "required_models": required,
            "missing_required_models": missing,
            "resolved_required_models": effective_required_models,
            "model_alias_matches": alias_matches,
            "model_status": {
                agent_id: "remapped" if remap_model and agent_id in missing else ("missing" if agent_id in missing else "ready")
                for agent_id in required
            },
            "model_availability_report": availability_report,
            "mode": mode,
            "degraded_reason": model_payload.get("degraded_reason") or ("models_missing" if missing else None),
            "model_remap_active": bool(remap_model),
            "model_remap_model": remap_model,
            "fallback_active": bool(model_payload.get("fallback_active")),
            "fallback_reason": model_payload.get("fallback_reason"),
            "probe_chain": model_payload.get("probe_chain", []),
            "api_shape": model_payload.get("api_shape", "ollama_compatible"),
            "model_source": model_payload.get("model_source") or model_payload.get("active_backend"),
            "health_endpoint": model_payload.get("health_endpoint", {}),
            "raw_routes": model_payload.get("raw_routes", []),
            "model_cache": model_payload.get("model_cache", {}),
            "readiness_retry": model_payload.get("readiness_retry", {}),
            "from_cache": bool(model_payload.get("from_cache")),
            "mock_fallback_enabled": runtime_config.mock_fallback_enabled,
            "strict_provider_mode": runtime_config.strict_provider_mode,
        }
    except Exception as exc:
        log_event(
            "provider_health_offline",
            {"backend": runtime_config.backend, "base_url": resolve_provider_base_url(runtime_config), "error": str(exc)},
            level="WARN",
        )
        return {
            "backend": runtime_config.backend,
            "active_backend": runtime_config.backend,
            "selected_backend": runtime_config.backend,
            "requested_backend": _canonical_backend(runtime_config.backend),
            "requested_endpoint": resolve_provider_base_url(runtime_config),
            "requested_backend_status": "offline",
            "endpoint_source": _endpoint_source_from_source(None),
            "status": "offline",
            "base_url": resolve_provider_base_url(runtime_config),
            "selected_endpoint": resolve_provider_base_url(runtime_config),
            "models": [],
            "latency_ms": None,
            "model_count": 0,
            "required_models": required,
            "missing_required_models": required,
            "model_status": {agent_id: "offline" for agent_id in required},
            "model_availability_report": model_availability_report(required, []),
            "mode": "OFFLINE",
            "degraded_reason": "provider_exception",
            "model_remap_active": False,
            "model_remap_model": None,
            "resolved_required_models": {},
            "model_alias_matches": {},
            "fallback_active": runtime_config.mock_fallback_enabled,
            "fallback_reason": "endpoint unreachable",
            "probe_chain": [],
            "api_shape": "unknown",
            "model_source": None,
            "health_endpoint": {"valid": False, "reason": "provider_exception"},
            "model_cache": {"status": "miss", "reason": "provider_exception", "ttl_seconds": _model_cache_ttl(runtime_config)},
            "readiness_retry": {"enabled": False, "attempts": 0, "delay_seconds": 0.0, "result": "NOT_NEEDED", "warmup_retries": 0},
            "from_cache": False,
            "mock_fallback_enabled": runtime_config.mock_fallback_enabled,
            "strict_provider_mode": runtime_config.strict_provider_mode,
            "error": str(exc),
        }


def _refuse_cut_off(reason: Any) -> None:
    """An answer the server stopped at the output limit (or filtered) is not a full answer, even when
    every field is already there (Codex review 2026-11-24); the streaming path refuses it the same way."""
    if reason in ("length", "content_filter"):
        raise ProviderRequestError(f"Provider did not complete the requested response (stopped: {reason})")


def backend_requests_post(backend: OllamaBackend, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not hasattr(backend, "base_url"):
        raise RuntimeError("Unsupported Msty backend adapter.")
    if not hasattr(backend, "timeout"):
        raise RuntimeError("Msty backend adapter is missing timeout configuration.")
    from core.llm import backends

    if backends.requests is None:
        raise RuntimeError("The requests package is required for Msty prompt calls.")
    try:
        response = backends.requests.post(
            f"{backend.base_url}/api/generate",
            json=payload,
            timeout=backend.timeout,
        )
        # Msty's llama.cpp service exposes the OpenAI chat API. A route rejection
        # occurs before generation, so translating this request cannot duplicate it.
        if response.status_code in {404, 405}:
            options = payload.get("options", {})
            response = backends.requests.post(
                f"{backend.base_url}/v1/chat/completions",
                json={
                    "model": payload["model"],
                    "messages": [{"role": "user", "content": payload["prompt"]}],
                    "stream": False,
                    "temperature": options.get("temperature", 0.2),
                    "max_tokens": options.get("num_predict", 900),
                    **chat_sampling(options),
                },
                timeout=backend.timeout,
            )
            if response.status_code == 400 and "exceed_context_size" in (response.text or ""):
                # Every model on this server has the same window: another model cannot help.
                raise ProviderRequestError(f"Prompt too long for the model's context window at {backend.base_url}: "
                                           f"{response.text[:300]}")
            response.raise_for_status()
            body = response.json()
            choices = body.get("choices", [])
            if not choices:
                raise ProviderRequestError("Provider chat response contained no choices")
            _refuse_cut_off(choices[0].get("finish_reason"))
            return {"response": choices[0].get("message", {}).get("content", "")}
        response.raise_for_status()
        body = response.json()
        _refuse_cut_off(body.get("done_reason") if isinstance(body, dict) else None)
        return body
    except (
        backends.requests.ConnectionError,
        backends.requests.Timeout,
        backends.requests.RequestException,
    ) as exc:
        raise ProviderRequestError(f"Provider generation unavailable at {backend.base_url}: {exc}") from exc


def create_api_app(config: RuntimeConfig, nodes: Dict[str, NodeIdentity]):
    try:
        from fastapi import FastAPI, HTTPException, Response, WebSocket, WebSocketDisconnect
        from starlette.concurrency import run_in_threadpool
    except ImportError as exc:  # pragma: no cover - optional runtime dependency
        raise RuntimeError("FastAPI API mode requires fastapi and uvicorn.") from exc

    app = FastAPI(
        title="CONSENSUS War Room Genesis",
        version=SYSTEM_VERSION,
        description="Three-monolith tribunal API for Logic, Finance, and Security consensus.",
    )
    event_hub = TribunalEventHub()
    app.state.tribunal_event_hub = event_hub

    def run_consensus_from_payload(
        query: str,
        theme: Optional[str],
        backend_name: Optional[str],
        sequential: Optional[bool],
        minimum_confidence: Optional[float],
    ) -> TribunalResult:
        theme_key = resolve_theme_key(theme or config.theme)
        if theme_key not in THEMES:
            raise HTTPException(status_code=400, detail=f"Unknown theme: {theme_key}")

        selected_backend = backend_name or config.backend
        runtime_config = RuntimeConfig(**{**config.__dict__, "backend": selected_backend})

        rules = ConsensusRules(
            minimum_confidence=(
                minimum_confidence
                if minimum_confidence is not None
                else config.minimum_confidence
            ),
            quorum=config.quorum,
            majority=config.majority,
            high_risk_review=config.high_risk_review,
            evidence_threshold=config.evidence_threshold,
            classification_confidence_threshold=config.classification_confidence_threshold,
            tie_break_priority=config.tie_break_priority,
            proposal_taxonomy=config.proposal_taxonomy,
            monolith_domain_map=config.monolith_domain_map,
        )
        tribunal = Tribunal(nodes, MstyRuntime(runtime_config), rules=rules, theme_key=theme_key)
        return tribunal.deliberate(
            query,
            sequential=config.sequential if sequential is None else sequential,
        )

    async def run_consensus_with_events(
        query: str,
        theme: Optional[str],
        backend_name: Optional[str],
        sequential: Optional[bool],
        minimum_confidence: Optional[float],
        source: str,
    ) -> TribunalResult:
        await event_hub.broadcast(
            _api_event(
                "consensus_started",
                source=source,
                query_preview=query[:240],
                query_length=len(query),
            )
        )
        try:
            result = await run_in_threadpool(
                run_consensus_from_payload,
                query,
                theme,
                backend_name,
                sequential,
                minimum_confidence,
            )
        except Exception as exc:
            await event_hub.broadcast(
                _api_event(
                    "consensus_failed",
                    source=source,
                    error_type=type(exc).__name__,
                )
            )
            raise
        await event_hub.broadcast(
            _api_event(
                "consensus_complete",
                source=source,
                session_id=result.session_id,
                verdict=result.verdict.value,
                confidence=result.confidence,
                terminal_branch=result.terminal_branch,
            )
        )
        return result

    # Real votes from the web API run as background tickets (Codex review 2026-11-24): the voters'
    # questions then reach the owner before each rerun, and the one-vote lock covers them like any other.
    from fastapi.responses import JSONResponse
    from integrations.mcp import tribunal_job

    def ticket_reply(record: Dict[str, Any]):
        ticket, status = record.get("ticket"), record.get("status")
        if status == "finished":
            return {"status": "finished", "ticket": ticket, **(record.get("result") or {})}
        if status == "failed":
            raise HTTPException(status_code=502, detail={"status": "failed", "ticket": ticket,
                                                         "error": record.get("error", "The vote failed.")})
        if status == "cancelled":
            return {"status": "cancelled", "ticket": ticket,
                    "detail": record.get("detail") or "Cancelled by the owner. Nothing was saved as a verdict."}
        body = {"status": status, "ticket": ticket, "detail": record.get("detail") or
                f"The vote runs in the background; follow it with GET /consensus/{ticket} "
                f"(cancel it with POST /consensus/{ticket}/cancel)."}
        if status == "awaiting_answers":
            body.update(questions=record.get("questions", []), question_set=record.get("question_set"),
                        detail=f"The voters are waiting for the owner's answers. Send them with POST "
                               f"/consensus/{ticket}/answer, then follow the vote with GET /consensus/{ticket}.")
        for key in ("elapsed_minutes", "progress"):
            if key in record:
                body[key] = record[key]
        return JSONResponse(status_code=202, content=body)

    def wait_for_ticket(ticket: str, limit: float = None) -> Dict[str, Any]:
        """The ticket once it finished, failed, was cancelled or asks the owner, or as it stands after `limit` seconds."""
        deadline = time.monotonic() + (API_TICKET_WAIT_SECONDS if limit is None else limit)
        while True:
            record = tribunal_job.status(ticket)
            if record.get("status") in ("finished", "failed", "awaiting_answers", "cancelled"):
                return record
            if time.monotonic() >= deadline:
                return record
            time.sleep(API_TICKET_POLL_SECONDS)

    async def run_real_vote(query: str, theme: Optional[str], sequential: Optional[bool],
                            minimum_confidence: Optional[float], source: str,
                            backend_name: Optional[str] = None, proposal_only: bool = False) -> Dict[str, Any]:
        theme_key = resolve_theme_key(theme or config.theme)
        if theme_key not in THEMES:
            raise HTTPException(status_code=400, detail=f"Unknown theme: {theme_key}")
        # The API's own effective settings (its settings file, command-line options, the request's backend), so the
        # background vote runs by the API's rules instead of the default settings file (10.1.0).
        settings = {**asdict(config), "backend": backend_name or config.backend}
        options = {"theme": theme_key, "sequential": sequential, "minimum_confidence": minimum_confidence,
                   "source": "the web API", "settings": settings, **({"proposal_only": True} if proposal_only else {})}
        try:
            started = await run_in_threadpool(tribunal_job.start, query, options=options)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if started.get("status") != "queued":
            raise HTTPException(status_code=409 if started.get("status") == "busy" else 503, detail=started)
        await event_hub.broadcast(_api_event("consensus_started", source=source, ticket=started["ticket"],
                                             query_preview=query[:240], query_length=len(query)))
        record = await run_in_threadpool(wait_for_ticket, started["ticket"])
        await event_hub.broadcast(_api_event(
            "consensus_complete" if record.get("status") == "finished" else f"consensus_{record.get('status')}",
            source=source, ticket=started["ticket"], verdict=(record.get("result") or {}).get("verdict")))
        return record

    def real_vote(backend_name: Optional[str]) -> bool:
        return (backend_name or config.backend) != "mock"

    @app.get("/consensus/{ticket}")
    def consensus_ticket(ticket: str):
        try:
            return ticket_reply(tribunal_job.status(ticket))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/consensus/{ticket}/answer")
    def consensus_answer(ticket: str, request: OwnerAnswerRequest) -> Dict[str, Any]:
        try:
            return tribunal_job.answer(ticket, request.answer, stop=request.stop, question_set=request.question_set)
        except ValueError as exc:
            raise HTTPException(status_code=404 if str(exc) == "Unknown ticket" else 400, detail=str(exc)) from exc

    @app.post("/consensus/{ticket}/cancel")
    def consensus_cancel(ticket: str) -> Dict[str, Any]:
        """Stop a running background vote (10.1.0); it ends within seconds, with no verdict."""
        try:
            return tribunal_job.cancel(ticket)
        except ValueError as exc:
            raise HTTPException(status_code=404 if str(exc) == "Unknown ticket" else 409, detail=str(exc)) from exc

    @app.get("/health")
    def health() -> Dict[str, Any]:
        return {
            "status": "ready",
            "version": SYSTEM_VERSION,
            "themes": sorted(THEMES),
            "history_path": str(HISTORY_PATH),
            "websocket_clients": event_hub.connection_count,
        }

    @app.get("/provider/status")
    def provider_status() -> Dict[str, Any]:
        status = health_check(config, nodes)
        status["configured_node_models"] = {key: node.model for key, node in nodes.items()}
        return status

    @app.get("/themes")
    def themes() -> Dict[str, Any]:
        return {
            key: {
                "display_name": theme.display_name,
                "aliases": theme.aliases,
                "boot_profile_id": theme.boot_profile_id,
                "loading_animation_type": theme.loading_animation_type,
                "colors": theme.palette,
                "monolith_labels": theme.monolith_labels,
                "interface_labels": theme.interface_labels,
            }
            for key, theme in THEMES.items()
        }

    @app.get("/nodes")
    def node_roster() -> Dict[str, Any]:
        return {key: asdict(node) for key, node in nodes.items()}

    @app.post("/consensus")
    async def consensus(request: ConsensusRequest):
        if real_vote(request.backend):
            return ticket_reply(await run_real_vote(request.query, request.theme, request.sequential,
                                                    request.minimum_confidence, "api", request.backend,
                                                    proposal_only=request.proposal_only))
        result = await run_consensus_with_events(
            request.query,
            request.theme,
            request.backend,
            request.sequential,
            request.minimum_confidence,
            "api",
        )
        return result_to_dict(result)

    @app.post("/msty/live-context")
    async def msty_live_context(request: MstyLiveContextRequest):
        if real_vote(request.backend):
            record = await run_real_vote(request.query, request.theme or config.msty_live_context_default_theme,
                                         request.sequential, None, "msty_live_context", request.backend)
            if record.get("status") != "finished":
                return ticket_reply(record)
            summary = record.get("result") or {}
            return {
                "tool": "CONSENSUS War Room Genesis",
                "verdict": summary.get("verdict"),
                "confidence": summary.get("confidence"),
                "summary": f"Tribunal verdict: {summary.get('verdict')} at {float(summary.get('confidence') or 0):.0%}. "
                           f"{summary.get('reason', '')}",
                "votes": [f"{key}: {vote.get('vote')} confidence={float(vote.get('confidence') or 0):.0%}"
                          for key, vote in (summary.get("votes") or {}).items()],
                "review_triggers": summary.get("review_triggers", []),
                # 10.19.1: the decision lists and the "left out" line, as on the phone and MCP (Codex review 2026-12-04)
                "next_steps": summary.get("next_steps", []),
                "decision_points": summary.get("decision_points", {}),
                **({"left_out": summary["left_out"]} if summary.get("left_out") else {}),
                "session_id": summary.get("session_id"),
                "ticket": record.get("ticket"),
                "audit_path": str(HISTORY_PATH),
            }
        result = await run_consensus_with_events(
            request.query,
            request.theme or config.msty_live_context_default_theme,
            request.backend,
            request.sequential,
            None,
            "msty_live_context",
        )
        vote_lines = [
            f"{key}: {vote.vote.value} confidence={vote.confidence:.0%} evidence={vote.evidence_quality:.0%} critical_risk={vote.critical_risk}"
            for key, vote in result.votes.items()
        ]
        return {
            "tool": "CONSENSUS War Room Genesis",
            "verdict": result.verdict.value,
            "confidence": result.confidence,
            "summary": (
                f"Tribunal verdict: {result.verdict.value} at {result.confidence:.0%}. "
                f"{result.reason}"
            ),
            "votes": vote_lines,
            "review_triggers": result.review_triggers,
            "session_id": result.session_id,
            "audit_path": str(HISTORY_PATH),
            "raw": result_to_dict(result),
        }

    @app.get("/analytics/summary")
    def analytics_summary() -> Dict[str, Any]:
        return build_decision_summary(HISTORY_PATH)

    @app.get("/analytics/summary.csv")
    def analytics_summary_csv() -> Response:
        csv_text = summary_to_csv(build_decision_summary(HISTORY_PATH))
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        return Response(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="consensus_summary_{stamp}.csv"'},
        )

    async def tribunal_websocket(websocket: Any) -> None:
        await event_hub.connect(websocket)
        try:
            await websocket.send_json(
                _api_event(
                    "connected",
                    version=SYSTEM_VERSION,
                    channel="tribunal",
                )
            )
            while True:
                message = await websocket.receive_json()
                message_type = str(message.get("type", "")) if isinstance(message, dict) else ""
                if message_type == "ping":
                    await websocket.send_json(
                        _api_event(
                            "pong",
                            websocket_clients=event_hub.connection_count,
                        )
                    )
                else:
                    await websocket.send_json(
                        _api_event(
                            "unsupported_message",
                            supported=["ping"],
                        )
                    )
        except WebSocketDisconnect:
            pass
        finally:
            event_hub.disconnect(websocket)

    tribunal_websocket.__annotations__["websocket"] = WebSocket
    app.websocket("/ws/tribunal")(tribunal_websocket)

    @app.get("/msty/system-prompt")
    def msty_system_prompt() -> Dict[str, str]:
        return {
            "name": "CONSENSUS War Room Tribunal",
            "prompt": (
                "Use the CONSENSUS War Room Live Context when the user asks for a "
                "proposal review, go/no-go decision, risk assessment, budget/security "
                "tradeoff, or tribunal vote. Send the user's proposal as query. Treat "
                "the returned verdict as an advisory decision: APPROVE, DENY, ABSTAIN, "
                "NO_CONSENSUS, CAUTION, or ESCALATE. "
                "Report each monolith vote: RATIONALIS for Logic, AETERNUM for Finance, "
                "and BELLATOR for Security."
            ),
        }

    @app.get("/msty/claw-brief")
    def msty_claw_brief() -> Dict[str, Any]:
        return {
            "name": "CONSENSUS War Room Genesis Claw Brief",
            "workspace": str(SYSTEM_ROOT),
            "goal": (
                "Operate this workspace as a local tribunal service. Use the API for "
                "proposal review, keep changes auditable, and report files changed, "
                "tests run, risks found, and follow-up actions."
            ),
            "safe_commands": [
                "python consensus_war_room_genesis.py --no-boot --backend mock \"<proposal>\"",
                "python consensus_war_room_genesis.py --api",
                "python -m py_compile consensus_war_room_genesis.py",
            ],
            "api": {
                "health": f"http://{config.api_host}:{config.api_port}/health",
                "live_context": f"http://{config.api_host}:{config.api_port}/msty/live-context",
                "consensus": f"http://{config.api_host}:{config.api_port}/consensus",
                "analytics": f"http://{config.api_host}:{config.api_port}/analytics/summary",
                "analytics_csv": f"http://{config.api_host}:{config.api_port}/analytics/summary.csv",
                "websocket": f"ws://{config.api_host}:{config.api_port}/ws/tribunal",
            },
        }

    @app.post("/migrate-history")
    def migrate_history() -> Dict[str, Any]:
        try:
            migrated = migrate_legacy_history()
        except RuntimeError as exc:  # a damaged history is left as it is (10.49.1)
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"migrated": migrated, "history_path": str(HISTORY_PATH)}

    return app


def run_api(config: RuntimeConfig, nodes: Dict[str, NodeIdentity]) -> None:
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover - optional runtime dependency
        raise RuntimeError("API mode requires uvicorn.") from exc

    app = create_api_app(config, nodes)
    uvicorn.run(app, host=config.api_host, port=config.api_port)
