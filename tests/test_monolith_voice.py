"""10.0.0: each monolith reads its own answer aloud in its own voice (owner, 29 Nov 2026).

No voice model runs here: the voice makers, the player and the vote lock are stand-ins.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from pathlib import Path

import pytest

from config.names import AETERNUM, ARBITER, BELLATOR, RATIONALIS
from core.models import Vote, VoteValue
from core.vote_lock import VoteBusy
from ui.deliberation import assessment_record
from voice import monolith_voice as mv


def record(agent=AETERNUM, vote="APPROVE", body="The cost compounds slowly. It pays back in year three.", **extra):
    return {"agent_id": agent, "vote": vote, "body": body, "valid": True, "simulation": False, **extra}


@contextmanager
def free_lock(source):
    yield


class Recorder:
    def __init__(self):
        self.statuses, self.played, self.done = [], [], threading.Event()

    def on_status(self, key, status, message):
        self.statuses.append((key, status, message))
        if status in {mv.FINISHED, mv.FAILED, mv.UNAVAILABLE}:
            self.done.set()

    def player(self, path, cancel):
        self.played.append(Path(path).name)


def maker(parts_seen):
    def make(voice, parts, folder, cancel, progress):
        parts_seen.append((voice, list(parts)))
        for index, _ in enumerate(parts):
            yield folder / f"part-{index:02d}.wav"
    return make


def speaker(tmp_path, recorder, **kwargs):
    kwargs.setdefault("lock", free_lock)
    kwargs.setdefault("chatterbox", maker([]))
    kwargs.setdefault("glados", maker([]))
    return mv.MonolithSpeaker(recorder.on_status, work_dir=tmp_path, player=recorder.player, **kwargs)


def test_each_monolith_has_its_chosen_voice():
    assert mv.VOICES == {AETERNUM: "aeternum", BELLATOR: "bellator", RATIONALIS: "rationalis", ARBITER: "arbiter"}
    assert mv.VOICE_LABELS[RATIONALIS] == "Capri" and mv.VOICE_LABELS[ARBITER] == "GLaDOS"


def test_the_monolith_says_its_name_and_its_actual_vote_before_the_full_answer():
    text = mv.speech_text_for_record(record(body="Full assessment text. Evidence: the ledger."))
    assert text.startswith("AETERNUM votes APPROVE.") and "Evidence: the ledger." in text


def test_a_failed_answer_is_read_as_unavailable_never_as_an_older_one():
    text = mv.speech_text_for_record(record(valid=False, body="ignored"))
    assert "unavailable" in text and "ignored" not in text
    assert mv.speech_text_for_record(record(simulation=True)).startswith("Simulation. ")


def test_cards_carry_the_exact_answer_id_and_whether_it_passed():
    good = Vote(node_key=BELLATOR, role="Growth", vote=VoteValue.APPROVE, confidence=0.8, reasoning="Take the market.",
                timestamp="2026-11-29T09:00:00", model="mistral")
    bad = Vote(node_key=BELLATOR, role="Growth", vote=VoteValue.ABSTAIN, confidence=0.0, reasoning="",
               timestamp="2026-11-29T09:01:00", model="mistral", validation_errors=["no vote"])
    first, second = assessment_record(good, 1, "assessment"), assessment_record(bad, 1, "critique")
    assert first["valid"] is True and second["valid"] is False
    assert first["record_id"] != second["record_id"] and first["record_id"].startswith("1-assessment-BELLATOR-")


def test_long_answers_are_cut_at_sentences_with_a_short_first_part():
    sentence = "This sentence is about fifty characters in length. "
    parts = mv.split_for_speech(sentence * 60)
    assert len(parts[0]) <= mv.FIRST_PART_CHARS
    assert all(len(part) <= mv.PART_CHARS for part in parts)
    assert all(part.endswith(".") for part in parts)
    assert " ".join(parts).count("fifty") == 60


def test_one_endless_sentence_is_still_cut_below_the_tool_limit():
    parts = mv.split_for_speech("word, " * 600)
    assert parts and all(len(part) <= mv.PART_CHARS for part in parts)


def test_speech_is_made_then_played_in_order_and_reported_truthfully(tmp_path):
    seen, recorder = [], Recorder()
    voice = speaker(tmp_path, recorder, chatterbox=maker(seen))
    voice.speak("card-1", AETERNUM, mv.speech_text_for_record(record(body="One. " * 100)))
    assert recorder.done.wait(5)
    assert seen[0][0] == "aeternum"
    assert recorder.played == [f"part-{index:02d}.wav" for index in range(len(seen[0][1]))]
    states = [status for key, status, _ in recorder.statuses]
    assert states[0] == mv.PREPARING and mv.PLAYING in states and states[-1] == mv.FINISHED
    assert all(key == "card-1" for key, _, _ in recorder.statuses)


def test_no_voice_is_made_while_a_vote_runs(tmp_path):
    recorder = Recorder()

    @contextmanager
    def busy(source):
        raise VoteBusy("A vote started from the window is already running")
        yield

    voice = speaker(tmp_path, recorder, lock=busy)
    voice.speak("card-1", BELLATOR, "Take it.")
    assert recorder.done.wait(5)
    assert recorder.statuses[-1][1] == mv.UNAVAILABLE and "vote ends" in recorder.statuses[-1][2]
    assert recorder.played == []


def test_arbiter_speaks_only_as_native_glados(tmp_path):
    used_chatterbox, used_glados, recorder = [], [], Recorder()
    voice = speaker(tmp_path, recorder, chatterbox=maker(used_chatterbox), glados=maker(used_glados))
    voice.speak("verdict-1", ARBITER, "ARBITER. Verdict: APPROVE.")
    assert recorder.done.wait(5)
    assert used_glados and not used_chatterbox


def test_a_failed_glados_voice_is_never_replaced(tmp_path):
    used_chatterbox, recorder = [], Recorder()

    def broken(voice, parts, folder, cancel, progress):
        raise mv.SpeechUnavailable("GLaDOS's voice could not be made, so ARBITER stays silent.")
        yield

    voice = speaker(tmp_path, recorder, chatterbox=maker(used_chatterbox), glados=broken)
    voice.speak("verdict-1", ARBITER, "ARBITER. Verdict: DENY.")
    assert recorder.done.wait(5)
    assert recorder.statuses[-1][1] == mv.UNAVAILABLE and "stays silent" in recorder.statuses[-1][2]
    assert not used_chatterbox and recorder.played == []


def test_stop_ends_playback_and_later_news_from_that_answer_is_ignored(tmp_path):
    recorder, started, release = Recorder(), threading.Event(), threading.Event()

    def slow_player(path, cancel):
        started.set()
        release.wait(5)

    voice = mv.MonolithSpeaker(recorder.on_status, work_dir=tmp_path, lock=free_lock,
                               chatterbox=maker([]), glados=maker([]), player=slow_player)
    voice.speak("card-1", RATIONALIS, "First sentence. Second sentence.")
    assert started.wait(5)
    voice.stop()
    release.set()
    assert recorder.statuses[-1][1] == mv.STOPPED
    count = len(recorder.statuses)
    threading.Event().wait(0.3)
    assert len(recorder.statuses) == count  # no FINISHED after STOP
    assert voice.current_key() is None


def test_a_new_answer_replaces_the_one_playing(tmp_path):
    recorder, started, release = Recorder(), threading.Event(), threading.Event()

    def player(path, cancel):
        started.set()
        cancel.wait(5)

    voice = mv.MonolithSpeaker(recorder.on_status, work_dir=tmp_path, lock=free_lock,
                               chatterbox=maker([]), glados=maker([]), player=player)
    voice.speak("card-1", BELLATOR, "Old answer.")
    assert started.wait(5)
    voice.speak("card-2", AETERNUM, "New answer.")
    assert ("card-1", mv.STOPPED, "Stopped.") in recorder.statuses
    assert voice.current_key() == "card-2"
    voice.stop()


def test_missing_voice_files_are_reported_not_hidden(tmp_path, monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(mv, "voice_tools", lambda: {"python": tmp_path / "none.exe", "script": tmp_path / "none.py",
                                                    "packs": tmp_path / "none"})
    voice = mv.MonolithSpeaker(recorder.on_status, work_dir=tmp_path, lock=free_lock, player=recorder.player)
    voice.speak("card-1", BELLATOR, "Take the market.")
    assert recorder.done.wait(5)
    assert recorder.statuses[-1][1] == mv.UNAVAILABLE and "not installed" in recorder.statuses[-1][2]


class FakeProcess:
    """Stands in for the voice tool: prints one result line per finished part, or the CUDA refusal."""

    def __init__(self, args, stdout=None, stderr=None, **kwargs):
        self.args = args
        device = args[args.index("--device") + 1]
        jobs = __import__("json").loads(Path(args[args.index("--batch") + 1]).read_text(encoding="utf-8"))
        if device == "cuda":
            stderr.write("RuntimeError: CUDA requires at least 5 GiB free; use CPU\n")
            self.stdout, self.returncode = iter([]), 1
        else:
            self.stdout, self.returncode = iter(['{"voice": "x"}\n' for _ in jobs]), 0
        FakeProcess.devices.append(device)

    def poll(self):
        return self.returncode

    def wait(self):
        return self.returncode

    def kill(self):
        pass


def test_no_room_on_the_graphics_card_uses_the_processor_and_says_so(tmp_path, monkeypatch):
    for name in ("python.exe", "speak.py"):
        (tmp_path / name).write_text("", encoding="utf-8")
    (tmp_path / "packs").mkdir()
    monkeypatch.setattr(mv, "voice_tools", lambda: {"python": tmp_path / "python.exe", "script": tmp_path / "speak.py",
                                                    "packs": tmp_path / "packs"})
    FakeProcess.devices = []
    monkeypatch.setattr(mv.subprocess, "Popen", FakeProcess)
    voice = mv.MonolithSpeaker(lambda *a: None, work_dir=tmp_path, lock=free_lock, player=lambda p, c: None)
    notes = []
    folder = tmp_path / "AETERNUM"
    folder.mkdir()
    paths = list(voice._chatterbox_parts("aeternum", ["One.", "Two."], folder, threading.Event(), notes.append))
    assert FakeProcess.devices == ["cuda", "cpu"]
    assert [path.name for path in paths] == ["part-00.wav", "part-01.wav"]
    assert notes and "processor" in notes[0]


def writing_maker(voice, parts, folder, cancel, progress):
    (folder / "jobs.json").write_text('[{"text": "a private answer"}]', encoding="utf-8")
    (folder / "render-cuda.log").write_text("log", encoding="utf-8")
    for index, _ in enumerate(parts):
        path = folder / f"part-{index:02d}.wav"
        path.write_bytes(b"RIFF")
        yield path


def wait_until(check, seconds=5.0):
    deadline = threading.Event()
    for _ in range(int(seconds / 0.05)):
        if check():
            return True
        deadline.wait(0.05)
    return check()


def test_a_spoken_answer_leaves_no_text_or_sound_files_behind(tmp_path):
    """Codex review 2026-11-29: the answer's text and sound files are removed once it has played."""
    recorder = Recorder()
    voice = speaker(tmp_path, recorder, chatterbox=writing_maker)
    voice.speak("card-1", AETERNUM, "One sentence. Another sentence.")
    assert recorder.done.wait(5) and recorder.played
    folder = tmp_path / AETERNUM
    assert wait_until(lambda: not (folder / "jobs.json").exists() and not list(folder.glob("part-*.wav")))
    assert (folder / "render-cuda.log").exists()  # logs stay for troubleshooting


def test_a_stopped_answer_leaves_no_text_or_sound_files_behind(tmp_path):
    recorder, started = Recorder(), threading.Event()

    def player(path, cancel):
        started.set()
        cancel.wait(5)

    voice = mv.MonolithSpeaker(recorder.on_status, work_dir=tmp_path, lock=free_lock,
                               chatterbox=writing_maker, glados=maker([]), player=player)
    voice.speak("card-1", RATIONALIS, "First sentence. Second sentence.")
    assert started.wait(5)
    folder = tmp_path / RATIONALIS
    assert (folder / "jobs.json").exists()
    voice.stop()
    assert wait_until(lambda: not (folder / "jobs.json").exists() and not list(folder.glob("part-*.wav")))
