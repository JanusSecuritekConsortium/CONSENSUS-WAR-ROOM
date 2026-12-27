"""Online models for tribunal voters: Anthropic (Claude), OpenAI (GPT/Codex) and DeepSeek.

A voter goes online only when the operator names a model for it, for example in the
gitignored `.env` file beside the code:

    CONSENSUS_ONLINE_MODEL_RATIONALIS=claude-cli:sonnet      # Claude subscription via Claude Code
    CONSENSUS_ONLINE_MODEL_AETERNUM=codex-cli:default        # ChatGPT subscription via Codex CLI
    CONSENSUS_ONLINE_MODEL_BELLATOR=deepseek:deepseek-flash  # paid API
    DEEPSEEK_API_KEY=...

API providers need their key; subscription providers (`*-cli`) need their command-line tool
installed and signed in. Otherwise the voter stays on its local model. A failed online call is
logged and the voter falls back to its local model. API keys are read here and sent only in
the provider's own request header; they never appear in logs, errors or results.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait as wait_for
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import httpx

from config.names import TRIBUNAL_AGENT_IDS
from core.llm.backends import ProviderRequestError

ENV_PREFIX = "CONSENSUS_ONLINE_MODEL_"
DEFAULT_TOKEN_BUDGET = 250_000
# Reasoning models spend output tokens before they answer; the local 900-token limit is too small online.
MIN_OUTPUT_TOKENS = 4000
# A settings test or --ping asks for one word, but a thinking model (DeepSeek V4 Pro) thinks first: with 16 tokens
# it stopped before answering and the test said it failed, although the model worked (1 Dec 2026). Still small.
TEST_OUTPUT_TOKENS = 300
DEFAULT_TIMEOUT_SECONDS = 180.0


@dataclass(frozen=True)
class Provider:
    name: str
    label: str
    base_url: str
    key_env: str
    api: str  # "anthropic", "openai" or "cli"
    command: str = ""  # the command-line tool for subscription providers
    # API keys removed from the tool's environment, so it signs in with the subscription instead.
    strip_env: tuple = ()

    @property
    def subscription(self) -> bool:
        return self.api == "cli"


PROVIDERS: Dict[str, Provider] = {
    "anthropic": Provider("anthropic", "Claude (Anthropic)", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", "anthropic"),
    "openai": Provider("openai", "OpenAI (GPT / Codex)", "https://api.openai.com/v1", "OPENAI_API_KEY", "openai"),
    "deepseek": Provider("deepseek", "DeepSeek", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "openai"),
    "xai": Provider("xai", "Grok (xAI)", "https://api.x.ai/v1", "XAI_API_KEY", "openai"),
    "claude-cli": Provider("claude-cli", "Claude subscription (Claude Code)", "", "", "cli", "claude",
                           ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE")),
    "codex-cli": Provider("codex-cli", "ChatGPT subscription (Codex CLI)", "", "", "cli", "codex",
                          ("OPENAI_API_KEY", "CODEX_API_KEY")),
    "antigravity-cli": Provider("antigravity-cli", "Gemini (Antigravity CLI)", "", "", "cli", "agy",
                                ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS",
                                 "GOOGLE_CLOUD_PROJECT", "AGY_ADC_AUTH", "GOOGLE_GENAI_USE_VERTEXAI")),
    "grok-cli": Provider("grok-cli", "Grok subscription (Grok CLI)", "", "", "cli", "grok", ("XAI_API_KEY",)),
}


@dataclass(frozen=True)
class OnlineRoute:
    agent_id: str
    provider: Provider
    model: str

    @property
    def label(self) -> str:
        return f"{self.provider.name}:{self.model}"

    @property
    def backend(self) -> str:
        return f"online:{self.provider.name}"


@dataclass(frozen=True)
class OnlineResult:
    text: str
    input_tokens: int
    output_tokens: int


class OnlineModelError(ProviderRequestError):
    """An online call failed. The message never contains the API key."""


class OnlineUnreachable(OnlineModelError):
    """The online route timed out or could not be reached (10.20.0): the runtime skips it for the rest of the vote
    (proposal 41 of the 4 Dec review). A refused, cut-off or badly formatted answer is not this."""


# ---- settings ---------------------------------------------------------------------------------

_env_file_cache: Dict[str, Any] = {"path": None, "mtime": None, "values": {}}


def _env_file() -> Optional[Path]:
    configured = os.environ.get("CONSENSUS_ONLINE_ENV_FILE")
    if configured is not None:
        return Path(configured) if configured.strip() else None
    from core.paths import SYSTEM_ROOT, is_frozen_runtime
    # The packaged CONSENSUS.exe runs from dist\; its settings live in the source folder above it.
    if is_frozen_runtime() and not (SYSTEM_ROOT / ".env").is_file():
        return SYSTEM_ROOT.parent / ".env"
    return SYSTEM_ROOT / ".env"


def _file_values(*, fresh: bool = False) -> Dict[str, str]:
    path = _env_file()
    if path is None or not path.is_file():
        return {}
    mtime = path.stat().st_mtime
    if fresh or _env_file_cache["path"] != path or _env_file_cache["mtime"] != mtime:
        try:
            from dotenv import dotenv_values
            values = {key: value for key, value in dotenv_values(path).items() if value is not None}
        except Exception:
            values = {}
        if fresh:
            return values
        _env_file_cache.update(path=path, mtime=mtime, values=values)
    return _env_file_cache["values"]


def setting(name: str, default: str = "", *, fresh: bool = False) -> str:
    """The process environment wins over the .env file, so one run can override a stored choice."""
    value = os.environ.get(name)
    if value is None:
        value = _file_values(fresh=fresh).get(name)
    return default if value is None else str(value).strip()


def _flag(name: str, default: bool) -> bool:
    value = setting(name)
    if not value:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def online_enabled() -> bool:
    return _flag("CONSENSUS_ONLINE_MODELS", True)


def share_personal_context() -> bool:
    """Personal vault context stays local unless the operator explicitly allows it."""
    return _flag("CONSENSUS_ONLINE_SHARE_PERSONAL", False)


def token_budget() -> int:
    try:
        return max(0, int(setting("CONSENSUS_ONLINE_TOKEN_BUDGET", str(DEFAULT_TOKEN_BUDGET))))
    except ValueError:
        return DEFAULT_TOKEN_BUDGET


def _api_key(provider: Provider) -> str:
    return setting(provider.key_env) if provider.key_env else ""


_which_cache: Dict[str, tuple[float, Optional[str]]] = {}


def _cli_path(provider: Provider) -> Optional[str]:
    """The tool's path; looked up at most once a minute, because the GUI asks on every refresh."""
    import shutil

    if not provider.command:
        return None
    now = time.monotonic()
    cached = _which_cache.get(provider.command)
    if cached is None or now - cached[0] > 60:
        path = shutil.which(provider.command)
        if path is None and provider.name == "antigravity-cli" and os.name == "nt":
            local = os.environ.get("LOCALAPPDATA")
            if local:
                candidate = Path(local) / "agy" / "bin" / "agy.exe"
                if candidate.is_file():
                    path = str(candidate)
        cached = (now, path)
        _which_cache[provider.command] = cached
    return cached[1]


SHORT_NAMES = {"anthropic": "Claude", "openai": "OpenAI", "deepseek": "DeepSeek", "xai": "Grok",
               "claude-cli": "Claude", "codex-cli": "ChatGPT", "grok-cli": "Grok", "antigravity-cli": "Gemini"}


def display_name(route: OnlineRoute) -> str:
    """A short card label, e.g. "Claude sonnet · subscription" or "DeepSeek deepseek-flash · API"."""
    model = "" if route.model.lower() == "default" else f" {route.model}"
    kind = "subscription" if route.provider.subscription else "API"
    return f"{SHORT_NAMES.get(route.provider.name, route.provider.name)}{model} · {kind}"


def _usable(provider: Provider) -> bool:
    return bool(_cli_path(provider)) if provider.subscription else bool(_api_key(provider))


def parse_route(agent_id: str, value: str) -> Optional[OnlineRoute]:
    provider_name, _, model = value.partition(":")
    provider = PROVIDERS.get(provider_name.strip().lower())
    model = model.strip()
    if provider is None or not model:
        return None
    return OnlineRoute(agent_id, provider, model)


def configured_route(agent_id: str) -> Optional[OnlineRoute]:
    """The online model named for this voter, whether or not its key is present."""
    agent_id = agent_id.upper()
    if agent_id not in TRIBUNAL_AGENT_IDS or not online_enabled():
        return None
    value = setting(ENV_PREFIX + agent_id)
    return parse_route(agent_id, value) if value else None


def route_for(agent_id: str) -> Optional[OnlineRoute]:
    """The online model this voter will try first, or None when it stays local."""
    route = configured_route(agent_id)
    if route is None or not _usable(route.provider):
        return None
    return route


def backup_route(agent_id: str) -> Optional[OnlineRoute]:
    """The shared backup model (CONSENSUS_ONLINE_FALLBACK), or None when unset or unusable."""
    value = setting("CONSENSUS_ONLINE_FALLBACK")
    route = parse_route(agent_id.upper(), value) if value and online_enabled() else None
    return route if route is not None and _usable(route.provider) else None


def routes_for(agent_id: str) -> list[OnlineRoute]:
    """The online models a voter tries in order: its own, then the shared backup.

    Only voters given an online model use the backup; the others stay local.
    """
    if configured_route(agent_id) is None:
        return []
    routes = [route for route in (route_for(agent_id), backup_route(agent_id)) if route is not None]
    return [route for index, route in enumerate(routes) if route.label not in {r.label for r in routes[:index]}]


def setting_state(agent_id: str, raw: str) -> tuple[Optional[bool], str]:
    """(ready, plain words) for one stored setting: True ready, False needs attention, None stays local."""
    if not raw:
        return None, "local"
    if not online_enabled():
        return None, "disabled"
    route = parse_route(agent_id, raw)
    if route is None:
        return False, "invalid setting"
    if route.provider.subscription and not _cli_path(route.provider):
        return False, f"'{route.provider.command}' not installed"
    if not route.provider.subscription and not _api_key(route.provider):
        return False, f"no key ({route.provider.key_env})"
    return True, "online" if agent_id in TRIBUNAL_AGENT_IDS else "ready"


def status_report() -> list[Dict[str, Any]]:
    """Per voter: the configured online model and whether its key is present. Never the key itself."""
    rows = []
    for agent_id in TRIBUNAL_AGENT_IDS:
        raw = setting(ENV_PREFIX + agent_id)
        route = configured_route(agent_id)
        rows.append({"agent_id": agent_id, "setting": raw, "model": route.label if route else "",
                     "state": setting_state(agent_id, raw)[1]})
    return rows


# ---- the Online voters screen ------------------------------------------------------------------

BACKUP_ENV = "CONSENSUS_ONLINE_FALLBACK"
# The choices offered on the Online voters screen; any other stored value is kept and shown as is.
CHOICES: list[tuple[str, str]] = [
    ("", "Local model (Msty)"),
    ("claude-cli:sonnet", "Claude Sonnet - subscription"),
    ("claude-cli:opus", "Claude Opus - subscription"),
    ("codex-cli:default", "ChatGPT - subscription"),
    ("grok-cli:default", "Grok - subscription"),
    ("antigravity-cli:gemini-4-hydrogen-medium", "Gemini 4 Hydrogen - Google sign-in"),
    ("deepseek:deepseek-flash", "DeepSeek Flash - paid API"),
    ("deepseek:deepseek-v4-pro", "DeepSeek V4 Pro - paid API"),
    ("anthropic:claude-sonnet-5-5", "Claude Sonnet - paid API"),
]


# Names DeepSeek no longer lists but still answers under its current model (checked 1 Dec 2026: a request for
# deepseek-chat comes back from deepseek-flash). A saved old name keeps working and is shown for what it is.
OLD_NAMES = {"deepseek:deepseek-chat": "deepseek:deepseek-flash"}


def choice_label(value: str) -> str:
    if value in OLD_NAMES:
        current = OLD_NAMES[value]
        label = next((label for key, label in CHOICES if key == current), current)
        return f"{label} (saved under its old name {value.split(':', 1)[1]})"
    return next((label for key, label in CHOICES if key == value), value)


def voter_overview() -> list[Dict[str, Any]]:
    """One row per voter plus the shared backup, for the Online voters screen. Never contains a key."""
    rows = []
    for agent_id, env in [*((a, ENV_PREFIX + a) for a in TRIBUNAL_AGENT_IDS), ("BACKUP", BACKUP_ENV)]:
        raw = setting(env)
        ready, state = setting_state(agent_id, raw)
        rows.append({"key": agent_id, "env": env, "value": raw, "label": choice_label(raw), "ready": ready,
                     "state": state, "overridden": os.environ.get(env) is not None})
    return rows


def _env_line_key(line: str) -> str:
    text = line.strip()
    if not text or text.startswith("#") or "=" not in text:
        return ""
    name = text.split("=", 1)[0].strip()
    return name[len("export "):].strip() if name.startswith("export ") else name


def _env_line_prefix(line: str) -> str:
    """"export " when the .env line uses that shell form, so a rewrite keeps it."""
    return "export " if line.strip().startswith("export ") else ""


def save_settings(updates: Dict[str, str], *, prefix: str = "CONSENSUS_ONLINE_") -> Path:
    """Write CONSENSUS settings into the .env file, keeping every other line as it is.

    Only names starting with `prefix` (online-voter settings by default; the guest door passes
    CONSENSUS_GUEST_) are accepted, so this can never write or move a provider API key.
    """
    if not prefix.startswith("CONSENSUS_"):
        raise ValueError("Only CONSENSUS settings can be saved here.")
    for name, value in updates.items():
        if not name.startswith(prefix) or any(c in str(value) for c in "\r\n"):
            raise ValueError(f"Not a {prefix}* setting: {name}")
    path = _env_file()
    if path is None:
        raise ValueError("No settings file is configured (CONSENSUS_ONLINE_ENV_FILE is empty).")
    original = path.read_bytes().decode("utf-8") if path.is_file() else ""
    lines = original.splitlines()
    newline = "\r\n" if "\r\n" in original else "\n"
    pending = dict(updates)
    for index, line in enumerate(lines):
        name = _env_line_key(line)
        if name in pending:
            lines[index] = f"{_env_line_prefix(line)}{name}={pending.pop(name)}"
    lines.extend(f"{name}={value}" for name, value in pending.items())
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes((newline.join(lines) + newline).encode("utf-8"))  # keeps the file's line endings
    temporary.replace(path)
    _env_file_cache.update(path=None, mtime=None, values={})
    return path


def _still_thinking(exc: Exception) -> bool:
    """True when a tiny test request was cut off at its small output limit: the model did answer."""
    text = str(exc)
    return "did not finish its answer (length)" in text or "stopped at the output limit" in text


def test_setting(agent_id: str, raw: str, timeout: float = 120.0) -> tuple[bool, str]:
    """Send one tiny question to the model a setting names; (worked, plain words)."""
    ready, state = setting_state(agent_id, raw)
    if not ready:
        return False, "Nothing to test: local model." if ready is None else f"Not ready: {state}."
    route = parse_route(agent_id if agent_id in TRIBUNAL_AGENT_IDS else TRIBUNAL_AGENT_IDS[0], raw)
    started = time.monotonic()
    try:
        complete(route, "", "Reply with the single word READY.", temperature=None, max_tokens=TEST_OUTPUT_TOKENS,
                 timeout=timeout, small=True)
    except OnlineModelError as exc:
        if _still_thinking(exc):
            # The model answered and was still thinking when the test's small limit ran out: the setting works.
            return True, f"Answered in {time.monotonic() - started:.0f} s (it thinks before answering)."
        return False, str(exc)[:300]
    return True, f"Answered in {time.monotonic() - started:.0f} s."


EARLIER_VOTES_WITHHELD = "Earlier votes are not shared with online models."


def without_earlier_votes(memory: Dict[str, Any]) -> Dict[str, Any]:
    """A copy of a vote's memory without the earlier votes: their questions, verdicts, summaries and track record."""
    kept = {key: value for key, value in memory.items() if key != "track_record"}
    return {**kept, "items": [], "prior_decisions_used": 0, "summary": EARLIER_VOTES_WITHHELD}


def strip_personal_context(context: Dict[str, Any]) -> bool:
    """Remove the owner's vault brief and earlier votes from a voter context before it is sent online.

    The earlier votes since 10.40.0 (proposal 90 of the 19 Dec review, option b, owner 23 Dec 2026): a private
    question could reach an online model in a later, unrelated vote."""
    memory = context.get("memory_context")
    if not isinstance(memory, dict):
        return False
    stripped = False
    if "second_brain" in memory:
        memory.pop("second_brain", None)
        memory["second_brain_withheld"] = "Personal context is not shared with online models."
        stripped = True
    if memory.get("items") or memory.get("track_record"):  # the record alone counts too (27 Dec 2026 review)
        context["memory_context"] = without_earlier_votes(memory)
        stripped = True
    return stripped


# ---- requests ---------------------------------------------------------------------------------

Poster = Callable[[str, Dict[str, str], Dict[str, Any], float], httpx.Response]


def _too_slow(timeout: float, request: Optional[httpx.Request] = None) -> httpx.ReadTimeout:
    return httpx.ReadTimeout(f"No complete answer within {timeout:.0f} seconds.", request=request)


def _post(url: str, headers: Dict[str, str], body: Dict[str, Any], timeout: float) -> httpx.Response:
    """Use the same full-request deadline for calls with and without cancellation.

    A deadline checked only after body chunks cannot stop trickling response headers.
    The asynchronous sender closes its connection when the whole request times out.
    """
    return _CancellablePost()(url, headers, body, timeout)


CANCEL_CLEANUP_SECONDS = 5.0  # how long a cancel waits for the stopped request to close its connection


async def _prepare_http_client(timeout: float, transport) -> httpx.AsyncClient:
    """Cold TLS setup may block. Do only construction off-loop, never the request.

    A cancelled setup is allowed to finish preparing its unused client, then closes it;
    it cannot send anything. Its executor is separate from asyncio's shutdown-waited
    default executor, so cold imports/certificate loading cannot defeat the deadline.
    """
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="online-setup")
    future = pool.submit(httpx.AsyncClient, timeout=timeout, transport=transport)
    try:
        return await asyncio.wrap_future(future)
    except BaseException:
        def discard(done):
            if done.cancelled() or done.exception() is not None:
                return
            client = done.result()
            # A callback may run in the event-loop thread if construction just ended.
            threading.Thread(target=lambda: asyncio.run(client.aclose()),
                             name="online-unused-client", daemon=True).start()
        future.add_done_callback(discard)
        raise
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


class _CancellablePost:
    """The request of one cancellable online call (proposal 69 of the 13 Dec review, owner 14 Dec 2026: "proceed with
    the proposals"). Before, a cancelled request kept running in the background, so CANCEL then RETRY paid for two.

    Called in the worker thread like `_post`, but the request runs as an asyncio task that `cancel()` (from the
    waiting thread) stops, which closes its connection. After a cancel no new request starts, so the retry without
    a temperature in `_call` cannot slip through either."""

    def __init__(self, transport: Optional[httpx.AsyncBaseTransport] = None) -> None:
        self.transport = transport  # tests only
        self._lock = threading.Lock()
        self._cancelled = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._task: Optional[asyncio.Task] = None

    def __call__(self, url: str, headers: Dict[str, str], body: Dict[str, Any], timeout: float) -> httpx.Response:
        def send():
            return asyncio.run(self._send(url, headers, body, timeout))
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return send()
        # A synchronous caller may itself run inside an async host. Preserve that
        # supported calling context without nesting asyncio.run in its event loop.
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="online-request") as pool:
            return pool.submit(send).result()

    async def _send(self, url: str, headers: Dict[str, str], body: Dict[str, Any], timeout: float) -> httpx.Response:
        with self._lock:
            if self._cancelled:
                raise asyncio.CancelledError("cancelled before the request was sent")
            self._loop, self._task = asyncio.get_running_loop(), asyncio.current_task()
        try:
            async def request():
                client = await _prepare_http_client(timeout, self.transport)
                async with client:
                    with self._lock:
                        if self._cancelled:
                            raise asyncio.CancelledError("cancelled while preparing the request")
                    return await client.post(url, headers=headers, json=body)
            try:
                # Includes cold TLS/client setup, connection, headers and the full body.
                return await asyncio.wait_for(request(), timeout)
            except asyncio.TimeoutError:
                raise _too_slow(timeout) from None
        finally:
            with self._lock:
                self._loop = self._task = None

    def cancel(self) -> None:
        with self._lock:
            self._cancelled = True
            loop, task = self._loop, self._task
        if loop is not None and task is not None:
            try:
                loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:  # the request ended and its loop closed meanwhile
                pass


def _error_detail(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return ""
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return str(error.get("message") or error.get("type") or "")[:200]
    return str(error or "")[:200]


def _check(response: httpx.Response, provider: Provider) -> Dict[str, Any]:
    status = response.status_code
    if status in {401, 403}:
        raise OnlineModelError(f"{provider.label} rejected the API key ({provider.key_env}).")
    if status == 429:
        raise OnlineModelError(f"{provider.label} rate limit or credit limit reached.")
    if status >= 400:
        detail = _error_detail(response)
        raise OnlineModelError(f"{provider.label} returned HTTP {status}" + (f": {detail}" if detail else ""))
    try:
        return response.json()
    except ValueError as exc:
        raise OnlineModelError(f"{provider.label} returned an unreadable response.") from exc


def _anthropic(route: OnlineRoute, key: str, system: str, prompt: str, temperature: Optional[float],
               max_tokens: int, timeout: float, post: Poster) -> OnlineResult:
    body: Dict[str, Any] = {"model": route.model, "max_tokens": max_tokens,
                            "messages": [{"role": "user", "content": prompt}]}
    if system:
        body["system"] = system
    if temperature is not None:
        body["temperature"] = temperature
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    data = _check(post(f"{route.provider.base_url}/messages", headers, body, timeout), route.provider)
    if data.get("stop_reason") == "max_tokens":
        raise OnlineModelError(f"{route.label} stopped at the output limit before finishing.")
    text = "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")
    usage = data.get("usage") or {}
    return OnlineResult(text, int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0))


def _openai(route: OnlineRoute, key: str, system: str, prompt: str, temperature: Optional[float],
            max_tokens: int, timeout: float, post: Poster) -> OnlineResult:
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    body: Dict[str, Any] = {"model": route.model, "messages": messages}
    # OpenAI's current models take max_completion_tokens; DeepSeek still uses max_tokens.
    body["max_completion_tokens" if route.provider.name == "openai" else "max_tokens"] = max_tokens
    if temperature is not None:
        body["temperature"] = temperature
    headers = {"authorization": f"Bearer {key}", "content-type": "application/json"}
    data = _check(post(f"{route.provider.base_url}/chat/completions", headers, body, timeout), route.provider)
    choices = data.get("choices") or []
    if not choices:
        raise OnlineModelError(f"{route.label} returned no answer.")
    if choices[0].get("finish_reason") in {"length", "content_filter"}:
        raise OnlineModelError(f"{route.label} did not finish its answer ({choices[0]['finish_reason']}).")
    text = (choices[0].get("message") or {}).get("content") or ""
    usage = data.get("usage") or {}
    return OnlineResult(text, int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0))


CLI_TIMEOUT_SECONDS = 900.0
ANTIGRAVITY_CONTEXT_RESERVE = 12000
ANTIGRAVITY_DEFAULT_MODEL = "gemini-4-hydrogen-medium"
ANTIGRAVITY_PERMISSIONS = {
    "permissions": {
        "allow": [], "ask": [],
        "deny": ["read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)",
                 "download_url(*)", "command(*)", "mcp(*)"],
    }
}


# The Codex voter (10.49.1, Codex's deep review of 27 Dec 2026). "--sandbox read-only" limits what a command may do; it
# does not take the tools away. Checked with codex-cli 0.163.0 against a stand-in server: with only the sandbox, the model
# could read a file anywhere on this PC through its image viewer, and no event in the output showed it. With these
# settings every such call is refused ("code-mode host is disabled"), and the project's AGENTS.md, the list of installed
# skills and the folder names are no longer sent along with each vote. --strict-config, and Codex refusing a feature
# name it does not know, make the voter fail when a later version renames one of them, instead of running with tools.
# tests/test_codex_voter_isolation.py repeats the check with the installed tool.
CODEX_FEATURES_OFF = (
    "code_mode_host", "shell_tool", "unified_exec", "view_image", "multi_agent", "apps", "plugins", "hooks", "goals",
    "browser_use", "browser_use_external", "in_app_browser", "computer_use", "image_generation", "sleep_tool",
    "skill_search", "tool_suggest")
CODEX_SETTINGS = ("web_search=disabled", "agents.enabled=false", "project_doc_max_bytes=0",
                  "skills.include_instructions=false", "include_environment_context=false")
# The only things a tribunal answer consists of; anything else in the output is a tool at work.
CODEX_ANSWER_ITEMS = frozenset({"agent_message", "reasoning", "error"})


def _codex_home() -> Path:
    """The Codex voter's own profile folder. Codex always sends the AGENTS.md of its profile and has no setting to leave
    it out, so the voter never uses the owner's profile, whose instructions are personal. It needs its own sign-in."""
    from core.paths import SYSTEM_ROOT

    folder = SYSTEM_ROOT / ".local" / "voter-codex"
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.glob("AGENTS*.md")):
        raise OnlineModelError(f"The Codex voter's profile must not hold an AGENTS.md file ({folder}).")
    return folder


def _cli_workdir() -> Path:
    """An empty folder: the tools run here so they never see or touch CONSENSUS files."""
    from core.paths import SYSTEM_ROOT

    folder = SYSTEM_ROOT / ".local" / "voter-cli"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def cli_command(route: OnlineRoute, system_text: str, prompt_file: Path, system_file: Path,
                output_file: Path) -> list[str]:
    """The tool's single-answer mode with its tools, web search and plugins switched off."""
    exe = _cli_path(route.provider) or route.provider.command
    model = [] if route.model.lower() == "default" else ["--model", route.model]
    name = route.provider.name
    if name == "claude-cli":
        return [exe, "-p", "--output-format", "json", "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                "--no-session-persistence", "--system-prompt-file", str(system_file), *model]
    if name == "antigravity-cli":
        selected = route.model if model else ANTIGRAVITY_DEFAULT_MODEL
        if not selected.lower().startswith("gemini-"):
            raise OnlineModelError("Antigravity voters must select a Gemini model.")
        return [exe, "--sandbox", "--disable-slash-commands", "--settings", str(system_file),
                "--model", selected, "--input-format", "stream-json", "--output-format", "stream-json"]
    if name == "codex-cli":
        closed = [part for feature in CODEX_FEATURES_OFF for part in ("--disable", feature)]
        closed += [part for value in CODEX_SETTINGS for part in ("-c", value)]
        return [exe, "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral", "--ignore-user-config",
                "--ignore-rules", "--strict-config", *closed, "--color", "never", "--json", "-o", str(output_file),
                *model, "-"]
    return [exe, "--prompt-file", str(prompt_file), "--system-prompt-override", system_text,
            "--output-format", "plain", "--disable-web-search", "--no-subagents", "--max-turns", "1",
            "--permission-mode", "dontAsk", *model]


def _cli_env(provider: Provider) -> Dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key not in provider.strip_env}
    env["NO_COLOR"] = "1"
    if provider.name == "codex-cli":
        env["CODEX_HOME"] = str(_codex_home())
    return env


def _cli_result(route: OnlineRoute, stdout: str, output_file: Path) -> OnlineResult:
    if route.provider.name == "antigravity-cli":
        final = None
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            step = event.get("step_update") or {}
            if isinstance(step, dict) and (step.get("tool_info") or step.get("subagent_info")):
                raise OnlineModelError("Gemini attempted to use a tool; its answer was discarded.")
            if event.get("event") == "result":
                if final is not None:
                    raise OnlineModelError("Gemini returned more than one result.")
                final = event.get("result")
        if not isinstance(final, dict) or final.get("status") != "SUCCESS" or final.get("num_turns") != 1:
            raise OnlineModelError("Gemini did not return one successful answer.")
        usage = final.get("usage") or {}
        def tokens(key: str) -> int:
            value = usage.get(key)
            return value if type(value) is int and value >= 0 else 0
        total, input_tokens = tokens("total_tokens"), tokens("input_tokens")
        output_tokens = max(total - input_tokens, tokens("output_tokens"))
        return OnlineResult(str(final.get("response") or ""), input_tokens, output_tokens)
    if route.provider.name == "claude-cli":
        try:
            data = json.loads(stdout.strip().splitlines()[-1])
        except (ValueError, IndexError) as exc:
            raise OnlineModelError(f"{route.label} returned an unreadable answer.") from exc
        if data.get("is_error"):
            raise OnlineModelError(f"{route.label} failed: {str(data.get('result') or data.get('subtype'))[:200]}")
        usage = data.get("usage") or {}
        tokens_in = sum(int(usage.get(key) or 0) for key in
                        ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        return OnlineResult(str(data.get("result") or ""), tokens_in, int(usage.get("output_tokens") or 0))
    if route.provider.name == "codex-cli":
        text = output_file.read_text(encoding="utf-8") if output_file.is_file() else ""
        events = []
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                events.append(event)
        for event in events:
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") not in CODEX_ANSWER_ITEMS:
                raise OnlineModelError("ChatGPT attempted to use a tool; its answer was discarded.")
        for event in reversed(events):
            if event.get("type") != "turn.completed":
                continue
            usage = event.get("usage")
            if isinstance(usage, dict):
                input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
                if type(input_tokens) is int and type(output_tokens) is int and min(input_tokens, output_tokens) >= 0:
                    return OnlineResult(text, input_tokens, output_tokens)
            break
        return OnlineResult(text, 0, 0)
    return OnlineResult(stdout, 0, 0)


def _wait(process, stdin_text: Optional[str], timeout: float, control) -> tuple[str, str]:
    """Wait for the tool while honouring cancellation and the time limit."""
    import threading

    result: Dict[str, Any] = {}
    worker = threading.Thread(target=lambda: result.update(out=process.communicate(stdin_text)), daemon=True)
    worker.start()
    started = time.monotonic()
    while worker.is_alive():
        if control is not None:
            try:
                control.check()
            except BaseException:
                process.kill()
                raise
        if time.monotonic() - started > timeout:
            process.kill()
            worker.join(5)
            raise OnlineUnreachable("The subscription tool timed out.")
        worker.join(0.2)
    return result.get("out", ("", ""))


def _call_cli(route: OnlineRoute, system: str, prompt: str, timeout: float, control=None) -> OnlineResult:
    """Run the subscription tool once. The prompt goes through stdin or a file, never the command line."""
    import subprocess
    import tempfile

    if not _cli_path(route.provider):
        raise OnlineModelError(f"'{route.provider.command}' is not installed for {route.provider.label}.")
    system_text = system or "You are a tribunal voter. Answer in the requested format."
    # Codex has no separate system prompt; the instructions lead the prompt instead.
    # Grok reads its prompt from the file, so it gets no stdin (a large prompt could fill the pipe).
    antigravity = route.provider.name == "antigravity-cli"
    prompt_on_stdin = route.provider.name != "grok-cli"
    stdin_text = f"{system_text}\n\n{prompt}" if route.provider.name == "codex-cli" else prompt
    if antigravity:
        stdin_text = json.dumps({"event": "user", "message": {"content": f"{system_text}\n\n{prompt}"}}) + "\n"
    with tempfile.TemporaryDirectory(prefix="consensus-voter-") as scratch:
        folder = Path(scratch)
        system_file, prompt_file, output_file = folder / "system.txt", folder / "prompt.txt", folder / "answer.txt"
        if antigravity:
            system_file = folder / "antigravity-permissions.json"
            system_file.write_text(json.dumps(ANTIGRAVITY_PERMISSIONS), encoding="utf-8")
            workdir = folder / "empty-workspace"
            workdir.mkdir()
        else:
            system_file.write_text(system_text, encoding="utf-8")
            prompt_file.write_text(prompt, encoding="utf-8")
            workdir = _cli_workdir()
        process = subprocess.Popen(
            cli_command(route, system_text, prompt_file, system_file, output_file),
            cwd=workdir, env=_cli_env(route.provider),
            stdin=subprocess.PIPE if prompt_on_stdin else subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            stdout, stderr = _wait(process, stdin_text if prompt_on_stdin else None, timeout, control)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode != 0:
            if antigravity:
                login = any(word in (stderr or stdout or "").lower()
                            for word in ("authentication required", "sign in", "not signed in"))
                message = "run agy and sign in to Google" if login else f"exit status {process.returncode}"
                raise OnlineModelError(f"Gemini failed: {message}.")
            lines = (stderr or stdout or "").strip().splitlines()
            message = lines[-1][:200] if lines else f"exit code {process.returncode}"
            if any(word in message.lower() for word in ("sign", "login", "auth")):
                message = f"not signed in ({message})"
                if route.provider.name == "codex-cli":
                    message = "its own profile is not signed in yet (see docs/ONLINE_MODELS.md)"
            raise OnlineModelError(f"{route.provider.label} failed: {message}")
        return _cli_result(route, stdout, output_file)


def _send_once(send, route: OnlineRoute, key: str, system: str, prompt: str, temperature: Optional[float],
               max_tokens: int, timeout: float, post: Poster) -> OnlineResult:
    """One request, with httpx errors turned into this module's errors (10.20.2: also for the retry without a
    temperature, whose time-out had left `_call` raw, so the hung route was not skipped for the rest of the vote)."""
    try:
        return send(route, key, system, prompt, temperature, max_tokens, timeout, post)
    except httpx.TimeoutException as exc:
        raise OnlineUnreachable(f"{route.label} timed out.") from exc
    except httpx.TransportError as exc:  # no connection (10.20.0: skipped for the rest of the vote)
        raise OnlineUnreachable(f"{route.provider.label} could not be reached ({type(exc).__name__}).") from exc
    except httpx.HTTPError as exc:
        raise OnlineModelError(f"{route.provider.label} could not be reached ({type(exc).__name__}).") from exc


def _call(route: OnlineRoute, system: str, prompt: str, temperature: Optional[float], max_tokens: int,
          timeout: float, post: Poster) -> OnlineResult:
    key = _api_key(route.provider)
    if not key:
        raise OnlineModelError(f"No API key for {route.provider.label} ({route.provider.key_env}).")
    send = _anthropic if route.provider.api == "anthropic" else _openai
    deadline = time.monotonic() + timeout
    try:
        return _send_once(send, route, key, system, prompt, temperature, max_tokens, timeout, post)
    except OnlineUnreachable:
        raise
    except OnlineModelError as exc:
        # Some reasoning models accept only their default temperature; ask once more without it. 10.34.2: within
        # the time left, so the two requests together keep to the limit the countdown shows.
        if temperature is not None and "temperature" in str(exc).lower():
            left = deadline - time.monotonic()
            if left < 1.0:
                raise OnlineUnreachable(f"{route.label} timed out.") from exc
            return _send_once(send, route, key, system, prompt, None, max_tokens, left, post)
        raise


def complete(route: OnlineRoute, system: str, prompt: str, *, temperature: Optional[float] = 0.2,
             max_tokens: int = 900, timeout: float = DEFAULT_TIMEOUT_SECONDS, control=None,
             post: Poster = _post, small: bool = False) -> OnlineResult:
    """Ask the online model once. A cancelled submission stops waiting at once.

    `small` is for settings tests and pings: they keep their own token and time limits instead of
    the vote minimums.
    """
    if not small:
        max_tokens = max(int(max_tokens), MIN_OUTPUT_TOKENS)
    if route.provider.subscription:
        limit = timeout if small else max(timeout, CLI_TIMEOUT_SECONDS)
        if control is not None:
            control.check()
            # the countdown's limit for this route (proposal 66) and its EXTERNAL power (10.31.0)
            control.progress("WAITING", limit=limit, route="online")
        result = _call_cli(route, system, prompt, limit, control)
        if control is not None:
            control.check()
            control.progress("GENERATING")
    elif control is None:
        result = _call(route, system, prompt, temperature, max_tokens, timeout, post)
    else:
        control.check()
        control.progress("WAITING", limit=timeout, route="online")
        sender = _CancellablePost() if post is _post else None
        pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="online-model")
        future = None
        try:
            future = pool.submit(_call, route, system, prompt, temperature, max_tokens, timeout, sender or post)
            while not future.done():
                control.check()
                time.sleep(0.1)
            result = future.result()
            control.check()
            control.progress("GENERATING")
        except BaseException:
            # Proposal 69: a cancelled request is stopped and its connection closed before the submission lock is
            # released, so a RETRY never runs beside it. A request that will not stop in time is left to end alone.
            if sender is not None and future is not None and not future.done():
                sender.cancel()
                wait_for([future], timeout=CANCEL_CLEANUP_SECONDS)
            raise
        finally:
            pool.shutdown(wait=False)
    if not result.text.strip():
        raise OnlineModelError(f"{route.label} returned an empty answer.")
    return result


def main() -> int:
    """Show which voters use an online model. `--ping` sends one tiny request per online voter."""
    import sys

    for row in status_report():
        print(f"{row['agent_id']:<11} {row['state']:<28} {row['model'] or row['setting'] or '-'}")
    backup = setting(BACKUP_ENV)
    if backup:
        print(f"{'BACKUP':<11} {setting_state('BACKUP', backup)[1]:<28} {backup}")
    print(f"Personal brief and earlier votes sent online: {'yes' if share_personal_context() else 'no'}; "
          f"token budget per deliberation: {token_budget()}")
    if "--ping" not in sys.argv[1:]:
        return 0
    failed = 0
    for agent_id in TRIBUNAL_AGENT_IDS:
        route = route_for(agent_id)
        if route is None:
            continue
        try:
            result = complete(route, "", "Reply with the single word READY.", temperature=None,
                              max_tokens=TEST_OUTPUT_TOKENS, small=True)
            print(f"{agent_id}: {route.label} answered ({result.input_tokens}+{result.output_tokens} tokens)")
        except OnlineModelError as exc:
            if _still_thinking(exc):
                print(f"{agent_id}: {route.label} answered (it thinks before answering)")
                continue
            failed += 1
            print(f"{agent_id}: {exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
