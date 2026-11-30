"""10.2.0: the six improvements the owner approved on 30 Nov 2026 ("Yes, all six").

Proposals 13-16 of the 2026-11-29 Codex review (a stuck voice is stopped, CLOSE stops a talk's answer, the phone
shows a vote's progress and says why it cannot start one), the night run's memory check, and the throwaway test
log. No model server, voice program or real window: stand-ins only.
"""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.runtime import RuntimeConfig
from core import monolith_chat as chat
from core import vote_lock
from core.llm.generation import SubmissionCancelled
from integrations.mcp import tribunal_job as job
from integrations.msty import api
from integrations.msty import runtime as runtime_module
from integrations.msty.runtime import MstyRuntime
from voice import monolith_voice as mv

GB = 2**30


# ---- 1. a voice program that stops printing is stopped, so it no longer holds the voters -----------------

class HungProcess:
    """Prints that it is loading, then nothing, until it is killed."""

    def __init__(self, args, stdout=None, stderr=None, **kwargs):
        self.killed = threading.Event()
        self.returncode = None
        HungProcess.made.append(self)

        def lines():
            yield "Loading pinned local Chatterbox Turbo\n"
            self.killed.wait(10)
        self.stdout = lines()

    def poll(self):
        return self.returncode

    def wait(self):
        return self.returncode

    def kill(self):
        self.returncode = -9
        self.killed.set()


def voice_files(tmp_path, monkeypatch):
    for name in ("python.exe", "speak.py"):
        (tmp_path / name).write_text("", encoding="utf-8")
    (tmp_path / "packs").mkdir()
    monkeypatch.setattr(mv, "voice_tools", lambda: {"python": tmp_path / "python.exe", "script": tmp_path / "speak.py",
                                                    "packs": tmp_path / "packs"})
    monkeypatch.setattr(mv, "log_event", lambda *a, **kw: None)


def test_a_silent_voice_program_is_stopped_and_says_so(tmp_path, monkeypatch):
    voice_files(tmp_path, monkeypatch)
    HungProcess.made = []
    monkeypatch.setattr(mv.subprocess, "Popen", HungProcess)
    monkeypatch.setattr(mv, "STALL_SECONDS", {"cuda": 0.3, "cpu": 0.3})
    monkeypatch.setattr(mv, "STALL_CHECK_SECONDS", 0.05)
    voice = mv.MonolithSpeaker(lambda *a: None, work_dir=tmp_path, lock=lambda source: contextmanager(lambda: (yield))(),
                               player=lambda p, c: None)
    folder = tmp_path / "BELLATOR"
    folder.mkdir()
    with pytest.raises(RuntimeError, match="stopped responding"):
        list(voice._chatterbox_parts("bellator", ["One."], folder, threading.Event(), lambda note: None))
    assert len(HungProcess.made) == 1 and HungProcess.made[0].killed.is_set()  # stopped, not retried on the processor


def test_the_speaker_frees_the_voters_after_a_stalled_voice(tmp_path, monkeypatch):
    holds = []

    @contextmanager
    def lock(source):  # like vote_lock.hold: released also when the voice fails
        holds.append("taken")
        try:
            yield
        finally:
            holds.append("released")

    def stalled(voice, parts, folder, cancel, progress):
        raise RuntimeError("The voice stopped responding (nothing new for 10 minutes), so it was stopped.")
        yield  # pragma: no cover

    statuses, done = [], threading.Event()

    def on_status(key, status, message):
        statuses.append((status, message))
        if status in (mv.FAILED, mv.UNAVAILABLE, mv.FINISHED):
            done.set()
    monkeypatch.setattr(mv, "log_event", lambda *a, **kw: None)
    speaker = mv.MonolithSpeaker(on_status, work_dir=tmp_path, lock=lock, chatterbox=stalled, player=lambda p, c: None)
    speaker.speak("card-1", BELLATOR, "Take the market.")
    assert done.wait(5)
    assert statuses[-1][0] == mv.FAILED and "stopped responding" in statuses[-1][1]
    assert holds == ["taken", "released"]


# ---- 2. CLOSE stops a talk's answer -------------------------------------------------------------------

@pytest.fixture
def quiet_runtime_logs(monkeypatch):
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    monkeypatch.setattr(runtime_module, "log_error", lambda *a, **kw: None)


TALK = {"require_real_model": True, "conversation": True, "local_only": True, "session_id": "talk-test"}


def talk_runtime(monkeypatch, models=("deepseek:33b",), free=30):
    monkeypatch.setattr(api, "health_check", lambda *a, **kw: {
        "status": "ready", "models": list(models), "base_url": "http://localhost:1", "active_backend": "test"})
    monkeypatch.setattr(api, "real_model_candidates", lambda *a, **kw: list(models))
    monkeypatch.setattr(api, "loaded_models", lambda base_url: [])
    monkeypatch.setattr(api, "model_file_sizes", lambda base_url: {model: 17 * GB for model in models})
    monkeypatch.setattr(api, "free_memory_bytes", lambda: free * GB)
    runtime = MstyRuntime(RuntimeConfig(base_model=models[-1], agent_model_overrides={RATIONALIS: models[0]}))
    runtime._sleep = lambda seconds: None
    runtime.stop_event = threading.Event()
    return runtime


def test_closing_during_the_memory_wait_ends_it(monkeypatch, quiet_runtime_logs):
    runtime = talk_runtime(monkeypatch, free=12)
    monkeypatch.setattr(api, "send_prompt", lambda *a, **kw: pytest.fail("no model may be called"))
    runtime.memory_notice = lambda notice: runtime.stop_event.set()  # the owner closes the window while it waits
    with pytest.raises(SubmissionCancelled):
        runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK))


def test_closing_during_the_model_call_unloads_the_model_and_tries_no_backup(monkeypatch, quiet_runtime_logs):
    runtime = talk_runtime(monkeypatch, models=("big:33b", "small:8b"))
    unloaded, calls = threading.Event(), []

    def send_prompt(model, *args, **kwargs):
        calls.append(model)
        runtime.stop_event.set()  # the owner closes the window while the model loads
        assert unloaded.wait(5), "the model was not unloaded"
        raise ConnectionError("the model server dropped the request")
    monkeypatch.setattr(api, "send_prompt", send_prompt)
    monkeypatch.setattr(api, "unload_model", lambda base_url, model: unloaded.set() or True)
    with pytest.raises(SubmissionCancelled):
        runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK))
    assert calls == ["big:33b"]


def test_a_normal_talk_answer_is_not_disturbed(monkeypatch, quiet_runtime_logs):
    runtime = talk_runtime(monkeypatch)
    monkeypatch.setattr(api, "send_prompt", lambda *a, **kw: "Patience compounds.")
    monkeypatch.setattr(api, "unload_model", lambda *a: pytest.fail("nothing may be unloaded"))
    assert runtime.send_to_agent(RATIONALIS, "Hello", dict(TALK)) == "Patience compounds."


@contextmanager
def free_lock(source):
    yield


class ClosingRuntime:
    """The owner closes the window while this runtime is answering; its reply arrives anyway."""

    def __init__(self):
        self.memory_notice = None
        self.stop_event = None
        self.last_execution = {}

    def send_to_agent(self, agent_id, prompt, context=None):
        self.stop_event.set()
        return "A late reply."


def test_a_reply_that_arrives_after_close_is_dropped(monkeypatch):
    monkeypatch.setattr(chat, "log_event", lambda *a, **kw: None)
    runtime = ClosingRuntime()
    talk = chat.MonolithConversation(AETERNUM, lambda: runtime, lock=free_lock)
    with pytest.raises(SubmissionCancelled):
        talk.ask("Keep the old car?")
    assert talk.turns == [] and talk.cancel() is False  # nothing kept, and nothing is running any more


def test_cancel_stops_the_answer_being_made(monkeypatch):
    monkeypatch.setattr(chat, "log_event", lambda *a, **kw: None)
    started, outcome = threading.Event(), []

    class SlowRuntime(ClosingRuntime):
        def send_to_agent(self, agent_id, prompt, context=None):
            started.set()
            if self.stop_event.wait(5):
                raise ConnectionError("unloaded")
            return "Too slow."
    talk = chat.MonolithConversation(AETERNUM, SlowRuntime, lock=free_lock)

    def ask():
        try:
            talk.ask("Hello?")
        except SubmissionCancelled:
            outcome.append("stopped")
    worker = threading.Thread(target=ask)
    worker.start()
    assert started.wait(5) and talk.cancel() is True
    worker.join(5)
    assert outcome == ["stopped"] and talk.turns == []


def test_closing_right_after_send_stops_the_talk_before_it_starts(monkeypatch):
    from tests.test_monolith_window import Page, StubSpeaker, button
    from tests.helpers.gui_harness import make_gui_state
    from ui import flet_app as gui
    monkeypatch.setattr(gui, "save_directorate_preferences", lambda state: None)
    monkeypatch.setattr(chat, "log_event", lambda *a, **kw: None)
    state = make_gui_state()
    state.monolith_speaker = StubSpeaker()
    page = Page()
    gui._render_page(page, state)
    state.config = replace(state.config, backend="msty-local")
    monkeypatch.setattr(gui, "MstyRuntime", lambda config: pytest.fail("the model may not be called after CLOSE"))
    button(page, "TALK TO A MONOLITH").on_click(None)
    state.talk_draft = "Keep the old car?"
    button(page, "SEND").on_click(None)
    button(page, "CLOSE").on_click(None)  # before the answer has started
    page.run_jobs()
    assert not state.talk_open and not state.talk_busy and state.talk_stop is None
    assert state.talk_draft == "Keep the old car?" and "stopped" in state.talk_message
    assert state.monolith_speaker.spoken == []


# ---- 3 and 4. the phone shows a vote's progress, and why it cannot start one -------------------------------

from tests.test_phone_page import _sign_in, phone, users  # noqa: E402,F401  (pytest fixtures)


def ticket(jobs_dir: Path, name: str, **record) -> None:
    jobs_dir.mkdir(parents=True, exist_ok=True)
    (jobs_dir / f"{name}.json").write_text(json.dumps({"ticket": name, "query": "Rack?", **record}))
    (jobs_dir / f"{name}.alive").touch()


def test_the_phone_shows_the_round_and_the_voter_answering(phone) -> None:
    from datetime import datetime, timezone
    client, jobs_dir, _, _ = phone
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ticket(jobs_dir, "aaaaaaaaaaaa", status="running", requested_at=now, started_at=now, submitted_by="Owner",
           progress={"round": 1, "phase": "assessment", "step": "BELLATOR is answering", "last_progress_at": now})
    _sign_in(client)
    item = client.get("/phone/v1/proposals").json()["proposals"][0]
    assert item["progress"].startswith("Round 1, assessment: BELLATOR is answering")


def test_the_phone_opens_its_own_vote_that_waits_for_answers(phone) -> None:
    client, jobs_dir, launched, _ = phone
    ticket(jobs_dir, "aaaaaaaaaaaa", status="awaiting_answers", requested_at="2026-11-30T08:00:00+00:00",
           submitted_by="Owner", questions=[{"agent": AETERNUM, "asks": ["What power does it draw?"]}])
    _sign_in(client)
    refused = client.post("/phone/v1/proposals", json={"question": "Another one?"})
    assert refused.status_code == 409 and refused.json()["ticket"] == "aaaaaaaaaaaa"
    assert "waiting for your answers" in refused.json()["detail"] and launched == []


def test_the_phone_names_a_vote_from_another_app(phone) -> None:
    client, jobs_dir, _, _ = phone
    ticket(jobs_dir, "bbbbbbbbbbbb", status="running", requested_at="2026-11-30T08:00:00+00:00")
    _sign_in(client)
    refused = client.post("/phone/v1/proposals", json={"question": "Another one?"})
    assert refused.status_code == 409 and "ticket" not in refused.json()
    assert refused.json()["detail"] == "A vote sent from MCP or the web is running. Try again when it ends."


def test_the_phone_says_a_monoliths_voice_holds_the_voters(phone) -> None:
    client, _, _, _ = phone
    _sign_in(client)
    with vote_lock.hold("BELLATOR's voice"):
        refused = client.post("/phone/v1/proposals", json={"question": "Another one?"})
    assert refused.status_code == 409 and refused.json()["detail"].startswith("BELLATOR's voice is being made")


def test_what_holds_the_voters_is_named_plainly():
    assert vote_lock._describe({"source": "a talk with RATIONALIS"}).startswith("A talk with RATIONALIS is going on")
    assert vote_lock._describe({"source": "the voter check"}).startswith("The voter check is running")
    assert vote_lock._describe({"source": "the desktop window", "since": "2026-11-30 08:00"}).startswith(
        "A vote started from the desktop window is already running (since 2026-11-30 08:00 UTC)")


# ---- 5. the night run measures memory the way a vote does -------------------------------------------------

def memory(monkeypatch, *, ram, gpu, loaded=()):
    from unittest import mock
    sizes = {"gemma.gguf": 16 * GB, "gemma-small.gguf": 7 * GB, "mistral.gguf": 13 * GB}
    config = RuntimeConfig(agent_model_overrides={AETERNUM: "gemma.gguf", BELLATOR: "mistral.gguf"})
    monkeypatch.setattr(job, "settings_config", lambda settings=None: config)
    monkeypatch.setattr(api, "resolve_provider_base_url", lambda config: "http://router")
    monkeypatch.setattr(api, "model_file_sizes", lambda base_url: sizes)
    monkeypatch.setattr(api, "loaded_models", lambda base_url: list(loaded))
    monkeypatch.setattr(api, "real_model_candidates", lambda agent, name, models, config: (
        ["gemma.gguf", "gemma-small.gguf"] if agent == AETERNUM else [name] if name in sizes else []))
    monkeypatch.setattr("core.llm.online.routes_for", lambda agent: [])
    monkeypatch.setattr(job, "_free_gpu_bytes", lambda: gpu * GB)
    monkeypatch.setattr("psutil.virtual_memory", lambda: mock.Mock(available=ram * GB))
    return job.memory_report()


def test_free_graphics_memory_counts_like_in_a_vote(monkeypatch):
    # 12 GB of RAM alone failed the old night rule; with 8 GB free on the graphics card AETERNUM's 16 + 3 fits.
    report = memory(monkeypatch, ram=12, gpu=8)
    assert report["fits"] is True and report["free_gb"] == 20.0
    assert report["largest_voter"] == AETERNUM and report["model"] == "gemma.gguf" and report["needed_gb"] == 19.0


def test_a_vote_that_would_only_fit_on_backups_does_not_count_as_fitting(monkeypatch):
    # 16 GB free: AETERNUM's first model needs 19, its 7 GB backup and BELLATOR's 13 GB model fit.
    report = memory(monkeypatch, ram=12, gpu=4)
    assert report["fits"] is False and report["backups_fit"] is True
    # A model the voters' server holds is unloaded before each voter, so it counts as free.
    assert memory(monkeypatch, ram=12, gpu=4, loaded=["mistral.gguf"])["fits"] is True


def test_the_memory_check_says_when_it_cannot_tell(monkeypatch):
    def broken(settings=None):
        raise ConnectionError("the voters' model server did not answer")
    monkeypatch.setattr(job, "settings_config", broken)
    report = job.memory_report()
    assert report["fits"] is None and "did not answer" in report["error"]


def test_the_night_runs_command_exits_by_the_answer(monkeypatch, capsys):
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "tools" / "vote_memory_check.py"
    spec = importlib.util.spec_from_file_location("vote_memory_check", path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    for fits, code in ((True, 0), (False, 1), (None, 2)):
        monkeypatch.setattr(job, "memory_report", lambda fits=fits: {"fits": fits, "free_gb": 20.0})
        assert tool.main() == code
        assert json.loads(capsys.readouterr().out)["fits"] is fits


# ---- 6. tests write their events to a throwaway log ---------------------------------------------------

def test_tests_never_write_to_the_real_system_log():
    from core import logging as system_log
    from core import paths
    assert paths.SYSTEM_LOG_PATH.parent != paths.ARBITER_DIR / "logs"
    assert system_log.SYSTEM_LOG_PATH == paths.SYSTEM_LOG_PATH
