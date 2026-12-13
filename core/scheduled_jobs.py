"""The Windows scheduled jobs under \\CONSENSUS\\ and whether each one's last run ended normally (10.18.0).

On 4 Dec 2026 the two-hourly news refresh failed at every run for two hours (an import loop, fixed in 10.15.1) and
nothing on screen said so: BELLATOR's news would have gone stale unnoticed. Diagnostics -> System Checks now has a
SCHEDULED JOBS line that names a failed job in plain words. It only reads the Task Scheduler; it never starts, stops
or changes a job.

    python -m core.scheduled_jobs     # prints the same check, for agents and the night run
"""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

TASK_PATH = "\\CONSENSUS\\"
READ_TIMEOUT_SECONDS = 30
# Last-run results that are not failures. 0x800710E0 means "a run was asked for while one was still running, so the
# extra one was skipped": normal for the long-running watchers (WhatsApp listener, game mode) while they run.
FINE_RESULTS = {0: "ended normally", 0x41301: "running now", 0x41303: "not run yet", 0x41325: "queued"}
SKIPPED_WHILE_RUNNING = 0x800710E0
# Each job is read on its own (10.20.0, proposal 45 of the 5 Dec review): one job whose details cannot be read is
# reported as such, and the others are still checked. Before, it failed the whole command and the check said only
# "could not be read", which could hide a real failure of another job.
# Only "not found" means no jobs (proposal 50 of the 7 Dec review, owner 13 Dec 2026: "Don't ask me unless it's very
# major"): with -ErrorAction SilentlyContinue any error gave an empty list, shown as AVAILABLE "No scheduled jobs".
# Another error ends PowerShell with exit 3, which the check reports as DEGRADED "could not be read".
_SCRIPT = (
    "try { $tasks = @(Get-ScheduledTask -TaskPath '" + TASK_PATH + "' -ErrorAction Stop) } "
    "catch { if ($_.CategoryInfo.Category -eq 'ObjectNotFound') { $tasks = @() } else { exit 3 } }; "
    "$tasks | ForEach-Object { $task = $_; "
    "try { $info = $task | Get-ScheduledTaskInfo -ErrorAction Stop; [pscustomobject]@{ name = $task.TaskName; "
    "state = [string]$task.State; result = [int64]$info.LastTaskResult; last = $(if ($info.LastRunTime) "
    "{ $info.LastRunTime.ToString('s') } else { '' }) } } "
    "catch { [pscustomobject]@{ name = $task.TaskName; state = [string]$task.State; unreadable = $true } } } "
    "| ConvertTo-Json -Compress"
)

Runner = Callable[..., Any]


def read_jobs(run: Runner = subprocess.run, *, windows: Optional[bool] = None) -> Optional[List[Dict[str, Any]]]:
    """Each job's name, state, last result and last run time; None when this is not Windows."""
    if not (os.name == "nt" if windows is None else windows):
        return None
    completed = run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
                    capture_output=True, text=True, timeout=READ_TIMEOUT_SECONDS,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if completed.returncode != 0:
        raise RuntimeError(f"PowerShell exit {completed.returncode}")
    text = (completed.stdout or "").strip()
    if not text:
        return []
    payload = json.loads(text)
    jobs = payload if isinstance(payload, list) else [payload]
    return [job for job in jobs if isinstance(job, dict) and job.get("name")]


def _when(value: Any) -> str:
    try:
        moment = datetime.fromisoformat(str(value))
    except ValueError:
        return "an unknown time"
    return f"{moment.day} {moment:%b %H:%M}"


def failed_jobs(jobs: List[Dict[str, Any]]) -> List[str]:
    """A plain line for each job whose last run did not end normally; disabled jobs are left out."""
    problems = []
    for job in jobs:
        state = str(job.get("state") or "")
        if job.get("unreadable"):  # see unreadable_jobs
            continue
        try:
            result = int(job.get("result") or 0) & 0xFFFFFFFF
        except (TypeError, ValueError):
            result = -1
        if state == "Disabled" or result in FINE_RESULTS:
            continue
        if result == SKIPPED_WHILE_RUNNING and state == "Running":
            continue
        problems.append(f"{job['name']} failed at {_when(job.get('last'))} (result {result:#x})")
    return problems


def unreadable_jobs(jobs: List[Dict[str, Any]]) -> List[str]:
    """The names of the jobs whose details could not be read (disabled jobs left out)."""
    return [str(job["name"]) for job in jobs if job.get("unreadable") and str(job.get("state") or "") != "Disabled"]


def scheduled_jobs_check(run: Runner = subprocess.run, *, windows: Optional[bool] = None) -> Tuple[str, str]:
    """(status, summary) for Diagnostics -> System Checks: AVAILABLE when every job's last run ended normally,
    DEGRADED when one failed or the jobs could not be read."""
    try:
        jobs = read_jobs(run, windows=windows)
    except Exception as exc:  # the check must never stop the other checks
        return "DEGRADED", f"Scheduled jobs could not be read ({type(exc).__name__})"
    if jobs is None:
        return "AVAILABLE", "Not Windows: no scheduled jobs to check"
    if not jobs:
        return "AVAILABLE", f"No scheduled jobs under {TASK_PATH} on this PC"
    problems, unreadable = failed_jobs(jobs), unreadable_jobs(jobs)
    parts = []
    if problems:
        parts.append(f"{len(problems)} of {len(jobs)} last runs failed: " + "; ".join(problems))
    if unreadable:
        parts.append(f"{len(unreadable)} of {len(jobs)} could not be read: " + ", ".join(unreadable))
    if parts:
        return "DEGRADED", ". ".join(parts)
    return "AVAILABLE", f"{len(jobs)} jobs; each last run ended normally or is running"


if __name__ == "__main__":
    status, summary = scheduled_jobs_check()
    print(f"SCHEDULED JOBS: {status}: {summary}")
