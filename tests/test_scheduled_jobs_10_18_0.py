"""10.18.0: Diagnostics -> System Checks names a Windows scheduled job whose last run failed. Example data only: the
Task Scheduler is never read, and no job is started, stopped or changed.
"""
from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

from core import scheduled_jobs
from core.scheduled_jobs import failed_jobs, scheduled_jobs_check

JOBS = [
    {"name": "News feeds refresh", "state": "Ready", "result": 1, "last": "2026-12-04T16:29:23"},
    {"name": "WhatsApp listener", "state": "Running", "result": 2147946720, "last": "2026-12-04T17:20:01"},
    {"name": "Weekly data backup", "state": "Ready", "result": 0, "last": "2026-11-29T20:00:00"},
    {"name": "Old job", "state": "Disabled", "result": 1, "last": "2026-11-01T08:00:00"},
    {"name": "Fresh job", "state": "Ready", "result": 267011, "last": ""},
]


def _runner(payload, returncode=0, seen=None):
    def run(command, **kwargs):
        if seen is not None:
            seen.append((command, kwargs))
        return SimpleNamespace(returncode=returncode, stdout=json.dumps(payload) if payload is not None else "")
    return run


def test_a_failed_job_is_named_in_plain_words():
    assert failed_jobs(JOBS) == ["News feeds refresh failed at 4 Dec 16:29 (result 0x1)"]
    status, summary = scheduled_jobs_check(_runner(JOBS), windows=True)
    assert status == "DEGRADED"
    assert summary == "1 of 5 last runs failed: News feeds refresh failed at 4 Dec 16:29 (result 0x1)"


def test_watchers_still_running_disabled_and_new_jobs_are_not_failures():
    fine = [job for job in JOBS if job["name"] != "News feeds refresh"]
    assert scheduled_jobs_check(_runner(fine), windows=True) == (
        "AVAILABLE", "4 jobs; each last run ended normally or is running")
    stopped_watcher = [{**JOBS[1], "state": "Ready"}]  # refused while not running: a real failure
    assert failed_jobs(stopped_watcher) == ["WhatsApp listener failed at 4 Dec 17:20 (result 0x800710e0)"]


def test_one_job_comes_back_as_a_single_object_and_none_as_nothing():
    assert scheduled_jobs_check(_runner(JOBS[2]), windows=True)[0] == "AVAILABLE"
    assert scheduled_jobs_check(_runner(None), windows=True) == (
        "AVAILABLE", "No scheduled jobs under \\CONSENSUS\\ on this PC")


def test_it_only_reads_without_a_window_and_never_stops_the_other_checks():
    seen = []
    scheduled_jobs_check(_runner(JOBS, seen=seen), windows=True)
    command, kwargs = seen[0]
    script = command[-1]
    assert command[0] == "powershell.exe" and "Get-ScheduledTask" in script and "Get-ScheduledTaskInfo" in script
    for verb in ("Start-ScheduledTask", "Stop-ScheduledTask", "Set-ScheduledTask", "Disable-ScheduledTask",
                 "Unregister-ScheduledTask", "Register-ScheduledTask", "Enable-ScheduledTask"):
        assert verb not in script
    assert kwargs["timeout"] == scheduled_jobs.READ_TIMEOUT_SECONDS
    assert kwargs["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def broken(*a, **k):
        raise subprocess.TimeoutExpired("powershell.exe", 30)
    assert scheduled_jobs_check(broken, windows=True) == (
        "DEGRADED", "Scheduled jobs could not be read (TimeoutExpired)")
    assert scheduled_jobs_check(_runner(JOBS, returncode=1), windows=True)[0] == "DEGRADED"
    assert scheduled_jobs_check(lambda *a, **k: (_ for _ in ()).throw(AssertionError), windows=False) == (
        "AVAILABLE", "Not Windows: no scheduled jobs to check")


def test_system_checks_show_the_line(monkeypatch, tmp_path):
    from tests.test_directorate import make_state, stub_startup
    import ui.flet_app as gui
    stub_startup(monkeypatch, tmp_path, [{"status": "ready", "provider": {"status": "ready"}}])
    monkeypatch.setattr(gui, "scheduled_jobs_check", lambda: ("DEGRADED", "1 of 9 last runs failed: News feeds"
                                                                         " refresh failed at 4 Dec 16:29 (result 0x1)"))
    state = make_state()
    state.directorate.emit("CONFIG", "STARTUP_CHECK", "AVAILABLE", "Loaded", check=True)
    state.directorate.emit("INTERFACE", "STARTUP_CHECK", "AVAILABLE", "Mounted", check=True)
    gui.initialize_directorate(state)
    line = next(event for event in state.directorate.checks() if event.component == "SCHEDULED JOBS")
    assert line.status == "DEGRADED" and "News feeds refresh failed" in line.summary
    assert state.directorate.startup_status() == "DEGRADED"  # stale news is a degraded system...
    assert {"CONFIG", "INTERFACE"} <= {e.component for e in state.directorate.checks() if e.status == "AVAILABLE"}
    # ...but the war room still opens: CLOSE needs only the configuration and the interface (ui.directorate).


# ---- tools/vote_timing.py: where a real vote's time went (away backlog item 3) ----------------------------------

def _line(kind, when, **payload):
    return json.dumps({"timestamp": when, "event_type": kind, "payload": payload})


def test_vote_timing_shows_the_time_lost_to_refused_answers():
    from tools.vote_timing import report, vote_timings
    log = [
        _line("proposal", "2026-12-03T13:00:00", session_id="v1", query="Buy a   kettle?"),
        _line("deliberation_turn", "2026-12-03T13:20:00", session_id="v1", round=1, phase="assessment",
              agent_id="AETERNUM", model="backup-12b", backend="msty-llama-cpp", status="completed",
              model_attempts=[{"model": "main-26b", "backend": "msty-llama-cpp", "status": "failed", "response_time": 900},
                              {"model": "backup-12b", "backend": "msty-llama-cpp", "status": "completed", "response_time": 300}]),
        "not json",
        _line("verdict", "2026-12-03T13:30:00", session_id="v1", verdict="APPROVE"),
        _line("proposal", "2026-12-03T14:00:00", session_id="m1", query="Mock vote"),
        _line("deliberation_turn", "2026-12-03T14:00:01", session_id="m1", round=1, phase="assessment",
              agent_id="AETERNUM", model="mock", backend="mock", status="completed", response_time=0.01),
    ]
    votes = vote_timings(log)
    assert [vote["session_id"] for vote in votes] == ["v1"]  # the mock vote is not a real one
    vote = votes[0]
    assert vote["minutes"] == 30.0 and vote["lost_minutes"] == 15.0 and vote["verdict"] == "APPROVE"
    assert vote["question"] == "Buy a kettle?"
    assert vote["answers"][0]["seconds"] == 1200 and vote["answers"][0]["refused"] == 1
    lines = report(vote)
    assert "30.0 minutes in all, 15.0 of them on refused or failed attempts" in lines[1]
    assert lines[2].endswith("20.0 min; 1 refused or failed first (15.0 min)")
