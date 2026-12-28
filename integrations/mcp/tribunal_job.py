"""Tribunal deliberations requested over the CONSENSUS MCP connection, run in their own process.

    python -m integrations.mcp.tribunal_job TICKET   # run the deliberation saved under TICKET

A deliberation takes minutes on local models, longer than an MCP call waits, so `start` saves the question as a
job record, launches this module detached and returns a ticket; `status` reads the record. One deliberation runs
at a time because the voters share one GPU. Records live in the git-ignored _ARBITER/memory folder.
"""
from __future__ import annotations

from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from core.paths import ARBITER_DIR

JOBS_DIR = ARBITER_DIR / "memory" / "tribunal_jobs"
MAX_QUERY_CHARS = 4000
# A job with no worker and no heartbeat this long after it was requested never ran. 10.1.0: 10 minutes instead of
# 2 hours, so a worker that crashes at start-up no longer blocks every phone, MCP and web vote for 2 hours
# (Codex review 2026-11-28, proposal 7). A started worker writes its process number within seconds.
NEVER_STARTED_AFTER = timedelta(minutes=10)
STALE_AFTER = NEVER_STARTED_AFTER  # the older name
HEARTBEAT_EVERY = 60  # seconds; a running deliberation touches <ticket>.alive this often
TICKET_LOCK_WAIT = 10.0  # seconds a status change waits for another one on the same ticket
# Fields only the owner's side writes while the worker runs; the worker's own writes keep them.
OWNER_FIELDS = ("cancel_requested", "cancel_requested_at")
CANCELLED_DETAIL = "Cancelled by the owner. Nothing was saved as a verdict."
HEARTBEAT_STALE = timedelta(minutes=5)  # a heartbeat older than this means the run died without saying so
ANSWER_WAIT = timedelta(hours=24)  # how long a vote waits for the owner's answers before it ends with its result
CANCEL_POLL = 2.0  # seconds between looks for a cancel request while a voter is answering
ANSWER_POLL = 15  # seconds between looks at the record while waiting for answers
MAX_ANSWER_CHARS = 4000
# A job in any of these states holds the tribunal: no second deliberation starts.
ACTIVE = ("queued", "running", "awaiting_answers", "answered", "declined")
WAITING = ("awaiting_answers", "answered", "declined")  # paused for the owner: the models are idle


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _path(ticket: str, jobs_dir: Path) -> Path:
    if not ticket or not all(char in "0123456789abcdef" for char in ticket):
        raise ValueError("Unknown ticket")
    return jobs_dir / f"{ticket}.json"


def _write(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # One temporary file per write: two writes at once (two owner answers, or an answer and the worker)
    # must not share one and lose a write (Codex review 2026-11-28).
    temporary = path.with_name(f"{path.stem}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        temporary.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        _replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _replace(temporary: Path, path: Path, attempts: int = 10) -> None:
    """Rename into place; on Windows the rename fails while a reader (the phone page, the API) has the ticket
    open for a moment, so it is tried again briefly (Codex review 2026-11-28, proposal 5)."""
    for attempt in range(attempts):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.05 * (attempt + 1))


def _read(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


class TicketBusy(ValueError):
    """Another status change of the same ticket did not finish in time."""


@contextmanager
def _ticket_lock(path: Path, wait: float = TICKET_LOCK_WAIT) -> Iterator[None]:
    """One status change of a ticket at a time, across processes (the worker, the API, the phone, MCP).

    Before 10.1.0 an answer could be checked as welcome, then overwritten by the worker giving up the wait at
    the same moment: the API said "received" and the answer was lost (Codex review 2026-11-28, proposal 5).
    The operating system releases the lock when a process ends, even after a crash.
    """
    from core.vote_lock import _try_lock, _unlock
    lock = path.with_suffix(".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock, "a+b")
    try:
        deadline = time.monotonic() + wait
        while not _try_lock(handle):
            if time.monotonic() >= deadline:
                raise TicketBusy("The ticket is being updated; try again in a moment.")
            time.sleep(0.05)
        try:
            yield
        finally:
            _unlock(handle)
    finally:
        handle.close()


def _keep_owner_fields(path: Path, record: Dict[str, Any]) -> None:
    """Copy what the owner's side wrote meanwhile (a cancel request) into the worker's record before it writes."""
    try:
        current = _read(path)
    except (OSError, ValueError):
        return
    for key in OWNER_FIELDS:
        if key in current:
            record[key] = current[key]


CANCELLING_DETAIL = ("Cancellation requested. The vote will stop within seconds, also while a voter is answering, if "
                     "verdict saving has not already begun. Check this ticket for its final result.")


LATE_CANCEL_DETAIL = ("A cancel request arrived while the verdict was being saved, too late to stop it: the vote "
                      "finished and its verdict is saved.")


def _save(path: Path, record: Dict[str, Any]) -> None:
    """The worker's write: never overwrites a cancel request the owner wrote meanwhile.

    10.34.2: a finished vote whose ticket still got a cancel request (the verdict was already being saved) says so,
    so the ticket never leaves "nothing is saved" standing beside a saved verdict."""
    def write() -> None:
        _keep_owner_fields(path, record)
        if record.get("status") == "finished" and record.get("cancel_requested"):
            record["detail"] = LATE_CANCEL_DETAIL
        _write(path, record)
    try:
        with _ticket_lock(path):
            write()
    except TicketBusy:  # a stuck holder must not cost the vote its result
        write()


def _cancel_requested(path: Path) -> bool:
    try:
        return bool(_read(path).get("cancel_requested"))
    except (OSError, ValueError):
        return False


def _worker_alive(record: Dict[str, Any]) -> bool:
    """The worker process named in the record still exists (same process, not a reused number)."""
    pid, born = record.get("worker_pid"), record.get("worker_started")
    if not isinstance(pid, int) or not isinstance(born, (int, float)):
        return False
    try:
        import psutil
        process = psutil.Process(pid)
        return process.is_running() and abs(process.create_time() - born) < 2
    except Exception:
        return False


def _stale(record: Dict[str, Any], path: Path) -> bool:
    """An unfinished job whose process is gone: its heartbeat stopped, or it never started one.

    Loading an 18 GB voter model can freeze the worker (and its heartbeat) for several minutes
    when memory is tight (test vote 6, 17 Nov 2026), so a live worker process counts as running.
    """
    if _worker_alive(record):
        return False
    alive = path.with_suffix(".alive")
    try:
        beat = datetime.fromtimestamp(alive.stat().st_mtime, timezone.utc)
    except OSError:
        return _now() - datetime.fromisoformat(record["requested_at"]) >= NEVER_STARTED_AFTER
    return _now() - beat >= HEARTBEAT_STALE


def _running(jobs_dir: Path) -> Optional[Dict[str, Any]]:
    for path in jobs_dir.glob("*.json") if jobs_dir.exists() else ():
        try:
            record = _read(path)
        except (OSError, ValueError):
            continue
        if record.get("status") in ACTIVE and not _stale(record, path):
            return record
    return None


def deliberation_running(jobs_dir: Path = JOBS_DIR) -> bool:
    """True while a tribunal deliberation holds the GPU; other local model work should wait for it.
    A vote paused for the owner's answers leaves the GPU free."""
    record = _running(jobs_dir)
    return record is not None and record.get("status") not in WAITING


def voters_busy(jobs_dir: Path = JOBS_DIR) -> bool:
    """True while anything uses the voters' graphics card: a background vote (not one paused for the owner's
    answers), or a desktop or command-line vote, a talk, a voice or the voter check, which hold only the shared
    vote lock. AURELIUS's mail scan checked only background votes; on 1 Dec 2026 it loaded its model 13 minutes
    into a command-line test vote, and BELLATOR ran out of time (10.7.0)."""
    record = _running(jobs_dir)
    if record is not None:
        return record.get("status") not in WAITING  # a paused ticket's worker still holds the lock
    from core import vote_lock
    try:
        return vote_lock.holder() is not None
    except OSError:
        return False


def _free_local_ai() -> list:
    """Unload Msty's Local AI models (an Ollama-compatible server), which would otherwise hold the GPU and RAM."""
    from config.runtime import load_runtime_config
    from core.paths import CONFIG_PATH
    from integrations.msty import api
    return api.unload_ollama_models(load_runtime_config(CONFIG_PATH).msty_base_url)


def _launch(ticket: str) -> None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen([sys.executable, "-m", "integrations.mcp.tribunal_job", ticket],
                     cwd=str(Path(__file__).resolve().parents[2]), stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)


def _free_gpu_bytes() -> int:
    from integrations.msty import api
    return api.free_gpu_bytes()


def _guest_local_only() -> bool:
    from core.llm import online
    return online.setting("CONSENSUS_GUEST_ONLINE", "0") != "1"


def voter_models(local_only: bool = False, settings: Optional[Dict[str, Any]] = None, config: Any = None,
                 base_url: Optional[str] = None):
    """Each local voter's installed models in the order it tries them, as (name, bytes), with every model size on
    the voters' server and its address. Raises when it cannot tell. Shared by memory_note, memory_report (10.2.0)
    and the start-up screen's memory warning (proposal 54, 10.24.0), so they all weigh the same models. `base_url`
    names the server to ask, when the caller already knows which one answered (the start-up health check)."""
    from integrations.msty import api
    config = config if config is not None else settings_config(settings)
    base_url = base_url or api.resolve_provider_base_url(config)
    sizes = api.model_file_sizes(base_url)
    from core.llm import online
    from config.names import TRIBUNAL_AGENT_IDS
    from config.nodes import configured_nodes
    nodes = configured_nodes(config)
    # A voter without its own model setting uses its node's model, so it is measured too (DeepSeek, 2026-11-24).
    # Only the three voters: ARBITER's model setting is not loaded during the deliberation (proposal 54, 10.24.0).
    names = {agent: getattr(nodes.get(agent), "model", "") for agent in TRIBUNAL_AGENT_IDS}
    voters: Dict[str, List[Tuple[str, int]]] = {}
    for agent, name in names.items():
        # Voters on an online model load nothing locally unless every online attempt fails.
        if not name or not (local_only or not online.routes_for(agent)):
            continue
        usable = [(model, sizes[model]) for model in api.real_model_candidates(agent, name, list(sizes), config)
                  if model in sizes]
        if usable:
            voters[agent] = usable
    return voters, sizes, base_url


def smallest_need(voters: Dict[str, List[Tuple[str, int]]]) -> Optional[Tuple[str, int]]:
    """The voter whose smallest allowed model is the largest, and that model's bytes. The runtime moves on to a
    smaller same-maker backup when the main model does not fit (9.21.1), so a voter fits when its smallest allowed
    model fits (Codex review 2026-11-24)."""
    needed = {agent: min(size for _, size in models) for agent, models in voters.items() if models}
    if not needed:
        return None
    agent = max(needed, key=needed.get)
    return agent, needed[agent]


def _voter_memory(local_only: bool = False, settings: Optional[Dict[str, Any]] = None):
    """Each local voter's installed models in the order it tries them, as (name, bytes), and the memory a vote
    counts as free: RAM, free graphics memory and the models the voters' server holds, which it unloads before
    each voter. Raises when it cannot tell. Shared by memory_note and memory_report (10.2.0)."""
    import psutil
    from integrations.msty import api
    voters, sizes, base_url = voter_models(local_only, settings)
    if not voters:
        return voters, 0
    # Every model the router holds is unloaded before a voter's model loads, so its memory counts as free.
    resident = sum(sizes.get(model, 0) for model in api.loaded_models(base_url))
    return voters, psutil.virtual_memory().available + _free_gpu_bytes() + resident


def memory_note(*, local_only: bool = False, settings: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """A warning when the largest voter model will not fit in the free RAM and graphics memory; None if it fits.

    A model larger than what is free makes the model server refuse it, or pushes the whole PC into swap, where
    one answer takes twenty minutes instead of two (test vote 8). The model also needs MEMORY_HEADROOM_BYTES.
    settings are a web API vote's own settings (10.1.1), so the check measures the models that vote will use.
    """
    try:
        from integrations.msty import api
        voters, free = _voter_memory(local_only, settings)
    except Exception:
        return None
    largest = smallest_need(voters)
    if largest is None:
        return None
    agent, size = largest
    if size + api.MEMORY_HEADROOM_BYTES <= free:
        return None
    gb = lambda value: f"{value / 2**30:.0f} GB"
    return (f"Low memory: {agent}'s model needs about {gb(size)} (its smallest allowed model, backups "
            f"included), but only about {gb(free)} of RAM and "
            "graphics memory is free. The deliberation will probably fail or slow the PC; close other programs "
            "or unload other models first.")


def memory_report(*, settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Will a real test vote fit in memory now? The 00:15 night run asks this before a test vote (10.2.0).

    It measures what a vote measures: free RAM plus free graphics memory plus the models the voters' server
    holds, against each voter's first model (the one it tries first) plus MEMORY_HEADROOM_BYTES. Before, the
    night run skipped the vote when less than 16 GB of RAM alone was free, so it skipped votes that would
    have fitted. "fits" is None when it cannot tell (for example, the voters' model server did not answer).
    """
    gb = lambda value: round(value / 2**30, 1)
    try:
        from integrations.msty import api
        voters, free = _voter_memory(settings=settings)
    except Exception as error:
        return {"fits": None, "error": f"{type(error).__name__}: {error}"[:300]}
    if not voters:
        return {"fits": None, "error": "No local voter model was found on the voters' model server."}
    headroom = api.MEMORY_HEADROOM_BYTES
    first = {agent: models[0] for agent, models in voters.items()}
    agent = max(first, key=lambda name: first[name][1])
    smallest = max(min(size for _, size in models) for models in voters.values())
    return {
        "fits": first[agent][1] + headroom <= free,
        "free_gb": gb(free),
        "largest_voter": agent,
        "model": first[agent][0],
        "needed_gb": gb(first[agent][1] + headroom),
        "backups_fit": smallest + headroom <= free,
        "voters": {name: {"model": model, "needed_gb": gb(size + headroom)} for name, (model, size) in first.items()},
    }


def _as_written(text: Any) -> str:
    return str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def start(query: str, *, jobs_dir: Path = JOBS_DIR, launch: Callable[[str], None] = _launch,
          check_memory: Optional[Callable[[], Optional[str]]] = None,
          free_local_ai: Callable[[], list] = lambda: _free_local_ai(), guest: bool = False,
          guest_limit: Optional[int] = None, submitted_by: Optional[str] = None,
          options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Queue a deliberation and return a ticket.

    options carries a web API caller's choices for this vote: theme, sequential, minimum_confidence, source,
    and settings, the web API's own effective settings (its settings file, command-line options and the
    request's backend), so the vote runs by the API's rules, not the default file's (10.1.0). operator names who
    unlocked the API; the worker records it on the decision (10.50.0).

    submitted_by names the signed-in operator (the phone page passes it); the worker
    records it on the decision.

    guest=True is a question from another system (integrations.guest): it never unloads the owner's
    Local AI models, never learns about the owner's own deliberations, and runs as a guest deliberation.
    """
    # The owner's question keeps its lines, as in the desktop window, so a list, table or code reaches the voters as
    # written; another system's is still one line, so it cannot lay out text like a prompt section (proposal 78).
    query = " ".join(str(query or "").split()) if guest else _as_written(query)
    if not query:
        raise ValueError("A question is required")
    if len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"Questions are limited to {MAX_QUERY_CHARS} characters")
    from core.history import unfilled_template_fields
    blanks = unfilled_template_fields(query)
    if len(blanks) >= 2:
        raise ValueError("The question is an unfilled template; fill in " + ", ".join(blanks) + " first")
    jobs_dir.mkdir(parents=True, exist_ok=True)
    # Both entry points reserve jobs under the same cross-process SQLite writer lock.
    # SQLite releases the lock if the admitting process exits unexpectedly.
    with closing(sqlite3.connect(jobs_dir / "admission.sqlite3", timeout=0)) as gate:
        try:
            gate.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if str(error) != "database is locked":
                raise
            return {"status": "busy", "detail": "The tribunal is admitting another request; try again later."}
        with gate:
            return _admit(query, jobs_dir, launch, check_memory, free_local_ai, guest, guest_limit, submitted_by,
                          options)


def _admit(query, jobs_dir, launch, check_memory, free_local_ai, guest, guest_limit, submitted_by=None, options=None):
    if guest and guest_limit is not None and guest_daily_count(jobs_dir) >= guest_limit:
        return {"status": "limit_reached", "detail": "The daily limit of guest questions is reached."}
    busy = _running(jobs_dir)
    if busy:
        if guest:
            return {"status": "busy", "detail": "The tribunal is busy with another deliberation; try again later."}
        if busy.get("status") == "awaiting_answers":
            return {"status": "busy", "ticket": busy["ticket"], "questions": busy.get("questions", []),
                    **({"question_set": busy["question_set"]} if busy.get("question_set") else {}),
                    "detail": "The tribunal is waiting for the owner's answers to its voters' questions on this ticket; "
                              "answer them (or stop the questions) with tribunal_answer first."}
        return {"status": "busy", "ticket": busy["ticket"],
                "detail": "Another deliberation is running; ask again when tribunal_verdict reports it finished."}
    from core import vote_lock
    held = vote_lock.holder()
    if held:  # a vote from the desktop window or the command line holds the voters' graphics card
        return {"status": "busy", "detail": held["detail"]}
    if not guest:
        try:  # before measuring: Local AI's assistant model is memory the tribunal can reclaim
            free_local_ai()
        except Exception:
            pass  # best effort; the worker tries again and records a failure on the ticket
    local_only = guest and _guest_local_only()
    warning = check_memory() if check_memory is not None else memory_note(
        local_only=local_only, settings=(options or {}).get("settings"))
    if warning:
        return {"status": "not_started", "detail": warning}
    ticket = uuid.uuid4().hex[:12]
    record = {"ticket": ticket, "query": query, "status": "queued", "requested_at": _now().isoformat(timespec="seconds")}
    if options:
        record["options"] = {key: options[key] for key in ("theme", "sequential", "minimum_confidence", "source",
                                                           "settings", "proposal_only", "operator")
                             if options.get(key) is not None}
    if guest:
        record.update(guest=True, guest_local_only=local_only)
    elif submitted_by:
        record["submitted_by"] = str(submitted_by)[:64]
    path = _path(ticket, jobs_dir)
    _write(path, record)
    try:
        launch(ticket)
    except Exception:
        detail = "The tribunal worker could not start."
        record.update(status="failed", error=detail, launch_failed=True, finished_at=_now().isoformat())
        _write(path, record)
        return {"status": "not_started", "detail": detail}
    return {"status": "queued", "ticket": ticket,
            "detail": "The tribunal is deliberating; on local models this can take an hour. Check with tribunal_verdict."}


def _answered_by(agent: str, vote: Dict[str, Any], transcript: Any) -> Dict[str, Any]:
    """{"model", "backup"} for a voter's final vote: its model, and whether a backup model answered instead of the
    voter's own (the last turn of that voter in the transcript says so). Empty for an old result without a model.
    A voter that was not asked after another failed (10.20.2) gives {"not_asked": True}: its placeholder ABSTAIN
    carries the configured model, but that model never answered."""
    from core.models import NOT_ASKED
    if NOT_ASKED in (vote.get("validation_errors") or []):
        return {"not_asked": True}
    model = str(vote.get("model") or "")
    if not model or model == "mock":
        return {}
    turns = [turn for turn in transcript or [] if isinstance(turn, dict) and turn.get("agent_id") == agent]
    return {"model": model[:80], "backup": bool(turns and turns[-1].get("model_fallback"))}


def summary(result: Dict[str, Any]) -> Dict[str, Any]:
    """The verdict as a caller needs it: no raw model output or transcripts."""
    # Imported here: core.voting loads the orchestrator (see 10.15.1); relevance itself is plain text work.
    from core.voting.decision_points import shown
    from core.voting.relevance import left_out_sentence
    left_out = left_out_sentence(result.get("context_left_out"))  # 10.19.0, as in the saved report and the cable
    return {
        "session_id": result.get("session_id"),
        "verdict": result.get("verdict"),
        "confidence": result.get("confidence"),
        "reason": result.get("reason"),
        "votes": {agent: {"vote": (vote or {}).get("vote"), "confidence": (vote or {}).get("confidence"),
                          "reasoning": str((vote or {}).get("reasoning") or "")[:600],
                          # 10.20.0 (proposal 48): the model that gave the vote, and whether it was a backup
                          **_answered_by(agent, vote or {}, result.get("deliberation_transcript"))}
                  for agent, vote in (result.get("votes") or {}).items()},
        "next_steps": list(result.get("next_steps") or [])[:5],
        # 10.20.0 (proposal 44): at most 8 of each kind, then "...and N more (see the saved report)"
        "decision_points": shown(dict(result.get("decision_points") or {})),
        "review_triggers": list(result.get("review_triggers") or [])[:10],
        **({"left_out": left_out} if left_out else {}),
    }


def status(ticket: str, *, jobs_dir: Path = JOBS_DIR) -> Dict[str, Any]:
    path = _path(ticket, jobs_dir)
    if not path.exists():
        raise ValueError("Unknown ticket")
    record = _read(path)
    if record.get("status") in ACTIVE and _stale(record, path):
        never_started = record.get("status") == "queued" and not path.with_suffix(".alive").exists()
        record.update(status="failed", error="The vote's background worker never started." if never_started
                      else "The deliberation stopped without reporting a result.")
    elif record.get("status") in ("running", *WAITING) and record.get("started_at"):
        record["elapsed_minutes"] = int((_now() - datetime.fromisoformat(record["started_at"])).total_seconds() // 60)
        if record.get("status") == "running" and _progress_detail(record):
            record["detail"] = _progress_detail(record)
    if record.get("status") == "awaiting_answers":
        record["detail"] = ("The voters could not agree and are waiting for the owner's answers to their questions. "
                            "Answer with tribunal_answer; the vote then reruns with the answers. Without an answer "
                            f"it ends with its current result after {int(ANSWER_WAIT.total_seconds() // 3600)} hours.")
    if record.get("status") in ACTIVE and record.get("cancel_requested"):
        record["detail"] = "Cancelling: " + CANCELLING_DETAIL
    return record


def answer(ticket: str, text: str = "", *, stop: bool = False, question_set: Optional[str] = None,
           jobs_dir: Path = JOBS_DIR) -> Dict[str, Any]:
    """Give the owner's answer to the voters' questions on a paused vote, or stop asking (the vote then
    ends with its current result). Only a vote waiting for answers accepts one.

    The check and the write happen under the ticket's lock, and the worker settles its wait under the same
    lock, so "received" always means the vote reruns with the answer (10.1.0).

    A vote can ask more than once. `question_set` is the id of the questions the caller was shown; an answer to an
    earlier set is refused (proposal 106, owner 23 Dec 2026). A caller that sends none is not checked.
    """
    path = _path(ticket, jobs_dir)
    if not path.exists():
        raise ValueError("Unknown ticket")
    with _ticket_lock(path):
        record = status(ticket, jobs_dir=jobs_dir)
        if record.get("status") != "awaiting_answers":
            raise ValueError("This ticket is not waiting for answers")
        if record.get("cancel_requested"):
            raise ValueError("This vote is being cancelled")
        if question_set is not None and question_set != record.get("question_set"):
            raise ValueError("These questions were already answered; press Refresh to see the new ones.")
        text = _as_written(text)
        if not stop and not text:
            raise ValueError("An answer is required (or stop the questions)")
        if len(text) > MAX_ANSWER_CHARS:
            raise ValueError(f"Answers are limited to {MAX_ANSWER_CHARS} characters")
        stored = _read(path)
        stored.update(status="declined" if stop else "answered", answer="" if stop else text,
                      answer_given_at=_now().isoformat(timespec="seconds"))
        _write(path, stored)
    return {"ticket": ticket, "status": stored["status"],
            "detail": "The vote ends with its current result." if stop else "Answer received; the vote reruns with it."}


def cancel(ticket: str, *, jobs_dir: Path = JOBS_DIR) -> Dict[str, Any]:
    """Stop a background vote at the owner's request (10.1.0, Codex review 2026-11-28, proposal 6).

    A vote that has not started ends at once. A running vote stops within seconds, also while a voter is answering
    (proposal 103, 10.39.0; before, that voter finished first), and a vote waiting for the owner's answers stops at its next look at
    the ticket. The ticket then reads "cancelled" and nothing is saved as a verdict. Once the voters have finished
    and the verdict is being saved, a cancel is refused as too late (proposal 68, 14 Dec 2026).
    """
    path = _path(ticket, jobs_dir)
    if not path.exists():
        raise ValueError("Unknown ticket")
    with _ticket_lock(path):
        record = status(ticket, jobs_dir=jobs_dir)
        if record.get("status") not in ACTIVE:
            raise ValueError(f"This vote is not running (it is {record.get('status')})")
        stored = _read(path)
        now = _now().isoformat(timespec="seconds")
        if stored.get("status") == "queued":  # the worker takes a queued ticket only under this same lock
            stored.update(status="cancelled", detail=CANCELLED_DETAIL, cancelled_at=now, finished_at=now)
            _write(path, stored)
            return {"ticket": ticket, "status": "cancelled", "detail": "Cancelled before it started."}
        # Proposal 68: the voters are done and the verdict is being saved; 10.34.2: the marker file says so too
        # when the ticket could not be marked.
        if stored.get("saving_verdict") or _saving_marker(path).exists():
            raise ValueError("Too late to cancel: the voters have finished and the verdict is being saved.")
        stored.update(cancel_requested=True, cancel_requested_at=now)
        _write(path, stored)
    return {"ticket": ticket, "status": "cancelling",
            "detail": CANCELLING_DETAIL}


def _asker(path: Path, record: Dict[str, Any], *, wait: timedelta = ANSWER_WAIT, poll: float = ANSWER_POLL,
           sleep: Callable[[float], None] = None) -> Callable[[list], Optional[str]]:
    """ask_owner for a job: pause the record with the voters' questions and wait for answer()."""
    import time
    pause = sleep or time.sleep

    def ask(questions: list) -> Optional[str]:
        from core.llm.generation import SubmissionCancelled
        with _ticket_lock(path):
            _keep_owner_fields(path, record)
            if record.get("cancel_requested"):
                raise SubmissionCancelled(CANCELLED_DETAIL)
            record.update(status="awaiting_answers", questions=questions, question_set=uuid.uuid4().hex[:12],
                          asked_at=_now().isoformat(timespec="seconds"))
            record.pop("answer", None)
            _write(path, record)
        from core.notify import questions_alert
        questions_alert(questions)  # a Windows notification, so the owner knows the vote is waiting
        deadline = _now() + wait
        reply: Optional[str] = None
        outcome = "unanswered"
        while _now() < deadline:
            pause(poll)
            try:
                current = _read(path)
            except (OSError, ValueError):
                continue
            if current.get("cancel_requested"):
                outcome = "cancelled"
                break
            if current.get("status") == "answered":
                reply, outcome = str(current.get("answer") or ""), "answered"
                break
            if current.get("status") == "declined":
                outcome = "stopped"
                break
        # Settle the wait under the ticket's lock: an answer written after the last look still counts.
        with _ticket_lock(path):
            try:
                current = _read(path)
            except (OSError, ValueError):
                current = {}
            if outcome == "unanswered" and current.get("status") == "answered":
                reply, outcome = str(current.get("answer") or ""), "answered"
            elif outcome == "unanswered" and current.get("status") == "declined":
                outcome = "stopped"
            _keep_owner_fields(path, record)
            record.setdefault("owner_rounds", []).append({
                "questions": questions, "asked_at": record.get("asked_at"), "outcome": outcome,
                "answer": reply or "", "answered_at": _now().isoformat(timespec="seconds")})
            for key in ("questions", "question_set", "asked_at", "answer", "answer_given_at"):
                record.pop(key, None)
            record["status"] = "running"
            _write(path, record)
        if outcome == "cancelled" or record.get("cancel_requested"):
            raise SubmissionCancelled(CANCELLED_DETAIL)
        return reply
    return ask


def _saving_marker(path: Path) -> Path:
    """A small file beside the ticket that says the verdict is being saved (10.34.2, report of 16 Dec 2026)."""
    return path.with_suffix(".saving")


def _remove_marker(path: Path) -> None:
    """Auxiliary cleanup must not prevent final ticket publication."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _mark_saving_verdict(path: Path, record: Dict[str, Any]) -> None:
    """The last cancel check, just before the verdict is saved (proposal 68 of the 13 Dec review).

    Under the ticket lock: a cancel request already written stops the vote (nothing is saved); otherwise the ticket
    is marked `saving_verdict`, and cancel() refuses from then on, so the owner is never told "nothing is saved" while
    the verdict is being saved.

    10.34.2 (report of 16 Dec 2026): when that mark could not be written to the ticket either, a cancel was still
    accepted with "Nothing is saved as a verdict" while the vote went on to save it. The vote now also leaves a
    small marker file beside the ticket first, which cancel() reads as well; and if a cancel still gets through,
    the finished ticket says the verdict was saved (`_save`)."""
    from core.llm.generation import SubmissionCancelled
    marker = _saving_marker(path)
    try:
        marker.touch()
    except OSError:
        pass
    try:
        _mark_ticket_saving(path, record)
    except SubmissionCancelled:
        _remove_marker(marker)
        raise


def _mark_ticket_saving(path: Path, record: Dict[str, Any]) -> None:
    from core.llm.generation import SubmissionCancelled
    try:
        with _ticket_lock(path):
            _keep_owner_fields(path, record)
            if record.get("cancel_requested"):
                raise SubmissionCancelled(CANCELLED_DETAIL)
            record["saving_verdict"] = True
            record.setdefault("progress", {"completed_turns": 0}).update(
                step="saving the verdict", last_progress_at=_now().isoformat(timespec="seconds"))
            _write(path, record)
    except (TicketBusy, OSError):  # a stuck lock or a failed write (review of 14 Dec 2026) must not cost the vote
        # its verdict. Proposal 71 (owner, 15 Dec 2026: "proceed"): mark the ticket anyway, without the lock and
        # best effort (as _save does), so a cancel that comes later is refused as too late; then look once more for
        # a cancel written meanwhile. Only the short moment between the two can still let a cancel through.
        _keep_owner_fields(path, record)
        if record.get("cancel_requested"):
            raise SubmissionCancelled(CANCELLED_DETAIL)
        record["saving_verdict"] = True
        record.setdefault("progress", {"completed_turns": 0}).update(
            step="saving the verdict", last_progress_at=_now().isoformat(timespec="seconds"))
        try:
            _write(path, record)
        except OSError:
            pass
        if _cancel_requested(path):
            record.pop("saving_verdict", None)
            raise SubmissionCancelled(CANCELLED_DETAIL)


def _progress(path: Path, record: Dict[str, Any]) -> Callable[[Dict[str, Any]], None]:
    """on_event for a job: keep the round, voter and model on the ticket, so a status check can tell a
    slow model load from a later round or a backup attempt (Codex review 2026-11-24).

    It is also where the owner's cancel request takes effect (10.1.0): a round's start and each voter's turn
    look at the ticket first, and a cancel request stops the vote there. Since 10.39.0 `_watch_cancel` also stops a
    voter in the middle of its answer."""
    def note(event: Dict[str, Any]) -> None:
        kind = event.get("type")
        if kind == "verdict_saving":
            _mark_saving_verdict(path, record)
            return
        # 10.19.1: also at a round's end, so a cancel during the last voter's answer saves no verdict
        # (Codex review 2026-12-04).
        if kind in ("round_started", "agent_started", "round_completed") and _cancel_requested(path):
            from core.llm.generation import SubmissionCancelled
            raise SubmissionCancelled(CANCELLED_DETAIL)
        if kind not in ("round_started", "agent_started", "vote_received", "round_completed"):
            return
        progress = record.setdefault("progress", {"completed_turns": 0})
        progress.update(round=event.get("round"), phase=event.get("phase"),
                        last_progress_at=_now().isoformat(timespec="seconds"))
        agent = event.get("agent_id")
        if kind == "round_started":
            progress["rerun"] = int(event.get("rerun") or 0)
            progress["step"] = "round started"
        elif kind == "agent_started":
            progress["voter"] = agent
            progress["step"] = f"{agent} is answering"
        elif kind == "vote_received":
            vote = event.get("vote")
            progress["completed_turns"] = int(progress.get("completed_turns") or 0) + 1
            model = getattr(vote, "model", "") or "unknown model"
            failed = bool(getattr(vote, "validation_errors", None))
            value = getattr(getattr(vote, "vote", None), "value", "")
            progress["model"] = model
            progress["step"] = f"{agent} {'failed' if failed else 'answered ' + value} on {model}"
        else:
            progress["step"] = "round completed"
        try:
            _save(path, record)
        except OSError:
            pass  # progress is a courtesy; the vote goes on
    return note


def _progress_detail(record: Dict[str, Any]) -> Optional[str]:
    progress = record.get("progress") or {}
    if not progress.get("round"):
        return None
    label = (f"Rerun {progress['rerun']} (round {progress['round']})" if progress.get("rerun")
             else f"Round {progress['round']}")
    text = f"{label}, {progress.get('phase')}: {progress.get('step')}"
    try:
        minutes = int((_now() - datetime.fromisoformat(progress["last_progress_at"])).total_seconds() // 60)
        text += f"; last progress {minutes} minutes ago" if minutes else "; just now"
    except (KeyError, ValueError, TypeError):
        pass
    return text + ". Loading one voter model can take 7 to 25 minutes."


@contextmanager
def _watch_cancel(path: Path, control: Any, poll: float = CANCEL_POLL) -> Iterator[None]:
    """Pass a cancel request on the ticket to the model call now running (proposal 103, 10.39.0)."""
    ended = threading.Event()

    def watch() -> None:
        while not ended.wait(poll):
            if _cancel_requested(path):
                control.cancel()
                return
    watcher = threading.Thread(target=watch, name="cancel-watch", daemon=True)
    watcher.start()
    try:
        yield
    finally:
        ended.set()
        watcher.join()


def run(ticket: str, *, jobs_dir: Path = JOBS_DIR, deliberate: Optional[Callable[..., Any]] = None) -> Dict[str, Any]:
    path = _path(ticket, jobs_dir)
    with _ticket_lock(path):  # a cancel of a queued ticket and this start never cross
        record = _read(path)
        if record.get("status") != "queued":
            return record
        record.update(status="running", started_at=_now().isoformat(timespec="seconds"))
        try:
            import psutil
            record.update(worker_pid=os.getpid(), worker_started=psutil.Process(os.getpid()).create_time())
        except Exception:
            pass  # the heartbeat alone still reports the run
        _write(path, record)
    alive, done = path.with_suffix(".alive"), threading.Event()
    from core.llm.generation import SubmissionCancelled

    def beat() -> None:
        while True:
            alive.touch()
            if done.wait(HEARTBEAT_EVERY):
                return
    heartbeat = threading.Thread(target=beat, daemon=True)
    heartbeat.start()
    try:
        guest = bool(record.get("guest"))
        if deliberate is None and not guest:
            from core import vote_lock
            if vote_lock.holder() is not None:
                # Another vote took the voters after this one was admitted: unloading now would throw away
                # that vote's loaded model (Codex review 2026-11-29). This run then fails as busy, as before.
                record["free_models_skipped"] = "another vote holds the voters"
            else:
                try:  # a 9B assistant model on the GPU pushes the 18 GB voter models into the page file
                    record["freed_models"] = _free_local_ai()
                except Exception as error:  # deliberate anyway, but leave a trace of why memory was not freed
                    record["free_models_error"] = type(error).__name__
        from core.history import result_to_dict
        # A web API vote names who unlocked the API in its options: submitted_by marks a ticket as the phone page's.
        asked_by = record.get("submitted_by") or (record.get("options") or {}).get("operator")
        if asked_by:
            # This worker runs one deliberation; its decision record carries who asked for it.
            from core import identity
            identity.sign_in(identity.Operator(name=str(asked_by)[:64]))
        ask_owner = None if guest else _asker(path, record)
        on_event = _progress(path, record)
        if deliberate:
            import inspect
            extra = {"on_event": on_event} if "on_event" in inspect.signature(deliberate).parameters else {}
            result = deliberate(record["query"], ask_owner=ask_owner, **extra)
        else:
            result = _deliberate(record["query"], guest=guest, guest_local_only=record.get("guest_local_only"),
                                 ask_owner=ask_owner, on_event=on_event, options=record.get("options"), ticket_path=path)
        record.update(status="finished", result=summary(result_to_dict(result)))
    except SubmissionCancelled:
        record.update(status="cancelled", detail=CANCELLED_DETAIL)
    except Exception as error:  # the record is the only place a windowless run can report
        record.update(status="failed", error=str(error)[:500])
    except BaseException:
        _stop_heartbeat(path, done, heartbeat)
        raise
    record["finished_at"] = _now().isoformat(timespec="seconds")
    if record["status"] == "cancelled":
        record["cancelled_at"] = record["finished_at"]
    try:
        _final_save(path, record)
        # Publish before cleanup; retain the marker if every final-write attempt fails.
        _remove_marker(_saving_marker(path))
    finally:
        # Proposal 75: the heartbeat stops only after the last write, so a slow write never reads as a dead run.
        _stop_heartbeat(path, done, heartbeat)
    return record


def _stop_heartbeat(path: Path, done: threading.Event, heartbeat: threading.Thread) -> None:
    done.set()
    heartbeat.join()
    _remove_marker(path.with_suffix(".alive"))


# Proposal 75 of the 15 Dec review (owner 16 Dec 2026: "proceed with proposals 74 to 77"): the last write of a
# ticket is tried again for about 15 s more (a full disk, a reader holding the file) while the heartbeat still runs.
# Before, one failed write after the heartbeat was gone left "The deliberation stopped without reporting a result"
# on the phone and in MCP, although the verdict was saved in the decision history.
FINAL_SAVE_WAITS = (1.0, 2.0, 4.0, 8.0)


def _final_save(path: Path, record: Dict[str, Any]) -> None:
    """The ticket's last write, tried again; if it still fails, the log names the vote so its verdict can be found."""
    for wait in (*FINAL_SAVE_WAITS, None):
        try:
            _save(path, record)
            return
        except OSError as error:
            if wait is None:
                _report_lost_write(path, record, error)
                raise
            time.sleep(wait)


def _report_lost_write(path: Path, record: Dict[str, Any], error: OSError) -> None:
    session = (record.get("result") or {}).get("session_id")
    payload = {"ticket": path.stem, "status": record.get("status"), "session_id": session,
               "note": ("the ticket's last write failed; the verdict is in the decision history under this session id"
                        if session else "the ticket's last write failed")}
    try:
        from core.logging import log_error
        log_error("tribunal_job_final_write_failed", error, payload)
    except Exception:
        pass
    print(f"tribunal job {path.stem}: last write failed ({type(error).__name__}); status {record.get('status')}, "
          f"session {session or 'none'}", file=sys.stderr)


def guest_daily_count(jobs_dir: Path = JOBS_DIR, *, now: Optional[datetime] = None) -> int:
    """Guest deliberations requested in the last 24 hours."""
    since = (now or _now()) - timedelta(hours=24)
    count = 0
    for path in jobs_dir.glob("*.json") if jobs_dir.exists() else ():
        try:
            record = _read(path)
            if (record.get("guest") and not record.get("launch_failed")
                    and datetime.fromisoformat(record["requested_at"]) >= since):
                count += 1
        except (OSError, ValueError, KeyError):
            continue
    return count


def settings_config(settings: Optional[Dict[str, Any]] = None):
    """The settings a background vote runs by: the web API's own when it handed them over, else the settings file.

    Before 10.1.0 the worker always reloaded the default settings file, so a web API started with another
    settings file or `--majority 3`, or a request naming a backend, voted by the default rules (Codex review
    2026-11-28, proposal 1). The settings hold model names, addresses and voting rules, no keys or passwords.
    """
    from config.runtime import DEFAULT_RUNTIME_CONFIG, RuntimeConfig, load_runtime_config, runtime_config_to_dict
    if not isinstance(settings, dict) or not settings:
        from core.paths import CONFIG_PATH
        return load_runtime_config(CONFIG_PATH)
    base = runtime_config_to_dict(DEFAULT_RUNTIME_CONFIG)
    base.update({key: value for key, value in settings.items() if key in base})
    return RuntimeConfig(**base)


def _deliberate(query: str, guest: bool = False, *, guest_local_only: Optional[bool] = None,
                ask_owner: Optional[Callable[[list], Optional[str]]] = None,
                on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
                options: Optional[Dict[str, Any]] = None, ticket_path: Optional[Path] = None):
    """The same tribunal the command line builds from the runtime config.

    Proposal 103 (owner 23 Dec 2026: "all of the above"): a model answers as in the desktop window, streamed and with
    one limit for the whole answer. Before, the limit counted from the last bytes received, so a server that kept
    dribbling them could hold the vote lock past it. A cancel on the ticket also ends the answer being written.

    A guest deliberation uses local models only unless CONSENSUS_GUEST_ONLINE=1, so another system's
    questions never go out on the owner's Claude, ChatGPT or Grok subscriptions.
    """
    if guest and (guest_local_only is True or _guest_local_only()):
        os.environ["CONSENSUS_ONLINE_MODELS"] = "0"  # this process runs only this one deliberation
    from config.nodes import DEFAULT_NODES, apply_node_overrides, configured_nodes
    from core.llm.generation import GenerationControl
    from core.tribunal import Tribunal
    from core.voting.rules import ConsensusRules
    from integrations.msty.runtime import MstyRuntime
    options = options or {}  # what a web API caller chose for this vote (theme, sequential, minimum confidence)
    config = settings_config(options.get("settings"))
    nodes = configured_nodes(config)
    minimum_confidence = options.get("minimum_confidence")
    rules = ConsensusRules(
        minimum_confidence=config.minimum_confidence if minimum_confidence is None else float(minimum_confidence),
        quorum=config.quorum, majority=config.majority,
        high_risk_review=config.high_risk_review, evidence_threshold=config.evidence_threshold,
        classification_confidence_threshold=config.classification_confidence_threshold,
        tie_break_priority=config.tie_break_priority, proposal_taxonomy=config.proposal_taxonomy,
        monolith_domain_map=config.monolith_domain_map,
    )
    sequential = options.get("sequential")
    control = GenerationControl(timeout=float(config.generation_timeout_seconds))
    runtime = MstyRuntime(config)
    runtime.generation_control = control
    tribunal = Tribunal(nodes, runtime, rules=rules, theme_key=options.get("theme") or config.theme)
    with _watch_cancel(ticket_path, control) if ticket_path is not None else nullcontext():
        return tribunal.deliberate(
            query, sequential=config.sequential if sequential is None else bool(sequential), guest=guest,
            ask_owner=ask_owner, on_event=on_event,
            source=options.get("source") or "a background vote (phone, MCP or web API)",
            proposal_only=bool(options.get("proposal_only")))


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("usage: python -m integrations.mcp.tribunal_job TICKET")
        return 2
    return 0 if run(args[0]).get("status") in ("finished", "cancelled") else 1


if __name__ == "__main__":
    raise SystemExit(main())
