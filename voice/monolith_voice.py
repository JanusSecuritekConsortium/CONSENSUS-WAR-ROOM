"""Each monolith reads its own answer aloud in its own voice (10.0.0, owner 2026-11-29).

AETERNUM speaks as the Drake ship computer, BELLATOR as Anathema Prime, RATIONALIS as Capri and ARBITER
as GLaDOS. The voices only read; they never change how a monolith reasons or how a vote is decided, and a
replay never creates or recalculates a verdict (that stays with the automatic verdict announcement).

Speech is made on demand on this PC. The three voter voices use the private Chatterbox voice packs on the
portable drive (``Tools/monolith-voices/speak_monolith.py`` in ``Runtimes/monolith-voice-env``), run as a
separate process with an argument list and a managed job file, never a shell command built from answer
text. ARBITER uses the native GLaDOS voice; no other voice is ever substituted for it. Audio and job files
stay in ``.local/monolith-voice`` inside the checkout, which Git ignores.

Making speech needs memory, so it waits for no vote: while a vote holds the voters' lock the speaker says
so and does nothing. It uses the graphics card when at least 5 GB is free there and the processor
otherwise, which is much slower (about a minute per short sentence), so long answers are cut into parts
and the first part plays while the rest is still being made. One answer plays at a time; a new request or
STOP ends the current one. A voice program that stays silent too long is stopped, so it never holds
the voters for good (10.2.0).
"""
from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path
from typing import Callable, Iterator, List, Optional

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from core.logging import log_event
from core.paths import SYSTEM_ROOT, on_portable_drive
from voice.text_normalization import prepare_speech_text

VOICES = {AETERNUM: "aeternum", BELLATOR: "bellator", RATIONALIS: "rationalis", ARBITER: "arbiter"}
VOICE_LABELS = {AETERNUM: "Drake ship computer", BELLATOR: "Anathema Prime", RATIONALIS: "Capri", ARBITER: "GLaDOS"}
FIRST_PART_CHARS = 220   # a short first part starts playing sooner
PART_CHARS = 900         # the voice tool accepts at most 1200 characters per part
WORK_DIR = SYSTEM_ROOT / ".local" / "monolith-voice"
# The voice program prints a line when it has loaded and when each part starts and ends. A voice that stays
# silent longer than this has hung: it is stopped, so it no longer holds the voters (10.2.0, Codex review
# 2026-11-29). Generous: loading takes about 2.5 minutes, and one long part on the processor about 10.
STALL_SECONDS = {"cuda": 10 * 60, "cpu": 20 * 60}
STALL_CHECK_SECONDS = 5.0

# Status values sent to on_status(key, status, message).
PREPARING, PLAYING, FINISHED, STOPPED, UNAVAILABLE, FAILED = (
    "preparing", "playing", "finished", "stopped", "unavailable", "failed")


class SpeechUnavailable(RuntimeError):
    """The voice cannot be made now (a vote is running, or the voice files are not on this PC)."""


def voice_tools() -> dict:
    return {
        "python": on_portable_drive("Runtimes", "monolith-voice-env", "Scripts", "python.exe"),
        "script": on_portable_drive("Tools", "monolith-voices", "speak_monolith.py"),
        "packs": on_portable_drive("AI_MODELS", "Voices", "Monoliths"),
    }


def speech_text_for_record(record: dict) -> str:
    """What a monolith says for one assessment card: its name, its actual vote, then its full assessment."""
    agent = str(record.get("agent_id", "")).upper()
    simulated = "Simulation. " if record.get("simulation") else ""
    if not record.get("valid", True):
        return f"{simulated}{agent}. This assessment is unavailable: the response failed validation."
    return f"{simulated}{agent} votes {record.get('vote', '')}. {record.get('body', '')}"


def split_for_speech(text: str, first_limit: int = FIRST_PART_CHARS, limit: int = PART_CHARS) -> List[str]:
    """Cut text into parts at sentence ends, a short first part, none longer than the voice tool accepts."""
    clean = re.sub(r"\s+", " ", prepare_speech_text(text)).strip()
    if not clean:
        return []
    pieces: List[str] = []
    for sentence in re.split(r"(?<=[.!?;:])\s+", clean):
        while len(sentence) > limit:
            # Cut an over-long sentence at a comma, else at a space, else hard.
            cut = sentence.rfind(", ", 0, limit) + 1
            if cut <= limit // 3:
                cut = sentence.rfind(" ", 0, limit)
            if cut <= 0:
                cut = limit
            pieces.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            pieces.append(sentence)
    parts: List[str] = []
    for piece in pieces:
        if parts:
            cap = first_limit if len(parts) == 1 else limit
            if len(parts[-1]) + 1 + len(piece) <= cap:
                parts[-1] = f"{parts[-1]} {piece}"
                continue
        parts.append(piece)
    return parts


def wav_seconds(path: Path) -> float:
    try:
        with wave.open(str(path), "rb") as audio:
            return audio.getnframes() / float(audio.getframerate() or 1)
    except (OSError, wave.Error, EOFError):
        return 0.0


def play_wav(path: Path, cancel: threading.Event) -> None:
    """Play one file to the end unless cancelled."""
    if sys.platform.startswith("linux"):
        from voice.linux_audio import play_wav as linux_play
        linux_play(path)
        return
    if os.name != "nt":
        return
    import winsound
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
    end = time.monotonic() + wav_seconds(path) + 0.2
    while time.monotonic() < end:
        if cancel.wait(0.1):
            winsound.PlaySound(None, 0)
            return


class MonolithSpeaker:
    """Makes and plays one monolith's speech at a time, off the window's thread."""

    def __init__(self, on_status: Callable[[str, str, str], None], *, work_dir: Optional[Path] = None,
                 lock: Optional[Callable[[str], object]] = None, chatterbox=None, glados=None, player=None) -> None:
        self.on_status = on_status
        self.work_dir = work_dir or WORK_DIR
        if lock is None:
            from core import vote_lock
            lock = vote_lock.hold
        self._lock = lock
        self._chatterbox = chatterbox or self._chatterbox_parts
        self._glados = glados or self._glados_parts
        self._play = player or play_wav
        self._guard = threading.Lock()
        self._job: Optional[dict] = None
        self._process: Optional[subprocess.Popen] = None

    # --- public -----------------------------------------------------------------------------------------
    def speak(self, key: str, agent_id: str, text: str) -> None:
        """Start speaking text as agent_id; ends whatever was playing."""
        self.stop()
        agent = str(agent_id).upper()
        job = {"key": key, "agent": agent, "cancel": threading.Event()}
        with self._guard:
            self._job = job
        threading.Thread(target=self._run, args=(job, text), name=f"monolith-voice-{agent}", daemon=True).start()

    def stop(self) -> None:
        with self._guard:
            job, self._job = self._job, None
            process = self._process
        if job:
            job["cancel"].set()
            if process and process.poll() is None:
                process.kill()
            self._status(job, STOPPED, "Stopped.", force=True)

    def current_key(self) -> Optional[str]:
        with self._guard:
            return self._job["key"] if self._job else None

    # --- work -------------------------------------------------------------------------------------------
    def _status(self, job: dict, status: str, message: str, force: bool = False) -> None:
        with self._guard:
            current = self._job is job
        if current or force:
            try:
                self.on_status(job["key"], status, message)
            except Exception:
                pass

    def _run(self, job: dict, text: str) -> None:
        agent = job["agent"]
        cancel = job["cancel"]
        if agent not in VOICES:
            self._status(job, UNAVAILABLE, f"{agent} has no voice.")
            return
        parts = split_for_speech(text)
        if not parts:
            self._status(job, UNAVAILABLE, "There is nothing to read.")
            return
        ready: "queue.Queue[Optional[Path]]" = queue.Queue()
        player = threading.Thread(target=self._player, args=(job, ready), daemon=True)
        player.start()
        try:
            with self._lock(f"{agent}'s voice"):
                self._status(job, PREPARING, f"Making {VOICE_LABELS[agent]}'s voice. The first words take a "
                                             "couple of minutes while the voice loads.")
                folder = self.work_dir / agent
                folder.mkdir(parents=True, exist_ok=True)
                maker = self._glados if agent == ARBITER else self._chatterbox
                for path in maker(VOICES[agent], parts, folder, cancel, lambda message: self._status(job, PREPARING, message)):
                    if cancel.is_set():
                        break
                    ready.put(path)
            ready.put(None)
            player.join()
        except Exception as error:
            ready.put(None)
            cancel.set()
            busy = type(error).__name__ == "VoteBusy"
            message = ("Voices wait until the vote ends: the voters need the memory." if busy else str(error)[:300])
            self._status(job, UNAVAILABLE if busy or isinstance(error, SpeechUnavailable) else FAILED, message)
            log_event("monolith_voice_failed", {"agent": agent, "error_type": type(error).__name__}, level="WARNING")
            player.join(timeout=30)
        finally:
            with self._guard:
                if self._job is job:
                    self._job = None
                # A newer answer by the same monolith uses the same folder: leave its files to that answer.
                # Held under the guard, so no new answer can start writing while these files are removed.
                if not (self._job and self._job["agent"] == agent):
                    self._forget_spoken(self.work_dir / agent)

    @staticmethod
    def _forget_spoken(folder: Path) -> None:
        """Remove the answer's text (jobs.json) and its sound files once it has been played or stopped, so a
        spoken answer is not kept on disk (Codex review 2026-11-29). The render logs stay for troubleshooting."""
        try:
            leftovers = [folder / "jobs.json", *folder.glob("part-*.wav")]
        except OSError:
            return
        for path in leftovers:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass

    def _player(self, job: dict, ready: "queue.Queue[Optional[Path]]") -> None:
        played = 0
        while True:
            path = ready.get()
            if path is None or job["cancel"].is_set():
                break
            if played == 0:
                self._status(job, PLAYING, f"{job['agent']} is speaking.")
            self._play(path, job["cancel"])
            played += 1
        if played and not job["cancel"].is_set():
            self._status(job, FINISHED, "Finished.")
            log_event("monolith_voice_played", {"agent": job["agent"], "parts": played})

    def _chatterbox_parts(self, voice: str, parts: List[str], folder: Path, cancel: threading.Event,
                          progress: Callable[[str], None]) -> Iterator[Path]:
        tools = voice_tools()
        if not all(Path(tools[name]).exists() for name in ("python", "script", "packs")):
            raise SpeechUnavailable("The monolith voices are not installed on this PC.")
        jobs = [{"voice": voice, "text": text, "out": str(folder / f"part-{index:02d}.wav")}
                for index, text in enumerate(parts)]
        jobs_file = folder / "jobs.json"
        jobs_file.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        for device in ("cuda", "cpu"):
            if device == "cpu":
                progress("No room on the graphics card, so the voice is made on the processor: "
                         "about a minute per sentence. The first sentence plays as soon as it is ready.")
            log_path = folder / f"render-{device}.log"
            done = 0
            stalled = threading.Event()
            with open(log_path, "w", encoding="utf-8") as log:
                process = subprocess.Popen(
                    [str(tools["python"]), str(tools["script"]), "--batch", str(jobs_file), "--device", device],
                    stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8", errors="replace",
                    cwd=str(Path(tools["script"]).parent), env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                with self._guard:
                    self._process = process
                heard = [time.monotonic()]
                ended = threading.Event()
                threading.Thread(target=self._watch_for_stall, args=(process, heard, ended, stalled, device),
                                 name="monolith-voice-watch", daemon=True).start()
                try:
                    for line in process.stdout:
                        heard[0] = time.monotonic()
                        if cancel.is_set():
                            break
                        if line.startswith("{") and done < len(jobs):
                            yield Path(jobs[done]["out"])
                            heard[0] = time.monotonic()
                            done += 1
                finally:
                    ended.set()
                    if cancel.is_set() and process.poll() is None:
                        process.kill()
                    process.wait()
                    with self._guard:
                        self._process = None
            if stalled.is_set() and not cancel.is_set():
                minutes = STALL_SECONDS[device] // 60
                log_event("monolith_voice_stalled", {"device": device, "parts_done": done, "minutes": minutes},
                          level="WARNING")
                raise RuntimeError(f"The voice stopped responding (nothing new for {minutes} minutes), so it was "
                                   "stopped. Votes can start again.")
            if cancel.is_set() or (process.returncode == 0 and done == len(jobs)):
                return
            errors = log_path.read_text(encoding="utf-8", errors="replace")
            if device == "cuda" and done == 0 and "CUDA requires" in errors:
                continue  # not enough room on the graphics card: try the processor
            last = [line for line in errors.strip().splitlines() if line.strip()][-1:] or ["no details"]
            raise RuntimeError(f"The voice could not be made ({last[0][:200]}).")

    @staticmethod
    def _watch_for_stall(process, heard: list, ended: threading.Event, stalled: threading.Event, device: str) -> None:
        """Stop the voice program when it has printed nothing for STALL_SECONDS (10.2.0)."""
        while not ended.wait(STALL_CHECK_SECONDS):
            if time.monotonic() - heard[0] > STALL_SECONDS[device]:
                stalled.set()
                if process.poll() is None:
                    process.kill()
                return

    def _glados_parts(self, voice: str, parts: List[str], folder: Path, cancel: threading.Event,
                      progress: Callable[[str], None]) -> Iterator[Path]:
        from voice.glados_adapter import GladosAdapter
        adapter = GladosAdapter(output_dir=folder, timeout=180)
        for text in parts:
            if cancel.is_set():
                return
            result = adapter.save_only(text)
            if not result.ok or result.mode != "glados_tts" or not result.audio_path:
                # Never substitute another voice for ARBITER's.
                raise SpeechUnavailable("GLaDOS's voice could not be made, so ARBITER stays silent.")
            yield Path(result.audio_path)
