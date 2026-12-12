"""Short tones on the MAGI themes' board (10.28.0).

Owner, 12 Dec 2026: "The short tones are acceptable." Three quiet cues, each under a fifth of a second, made here as
sound in memory (nothing downloaded) and played without holding anything up:

- lock-on, when a voter's vote lands: two short beeps at 1706.35 Hz, the pitch of the MAGI selector in magi by
  gonzalo (https://github.com/gonzalo-/magi, MIT License, Copyright (c) 2026 gonzalo@x61.sh);
- confirm, when ARBITER gives a verdict: a rising two-step;
- alert, on an ESCALATE verdict or a failed answer: a short falling buzz.
The shapes follow EVA-UI's sound cues (EVA-UI by Soham Waychal, MIT License): short, quiet, rising to confirm and
falling to warn.

They play only on the MAGI themes, only while the tones are switched on (the "Short MAGI tones" box on the
diagnostics screen, on by default), never while a voice speaks or is about to (ARBITER's verdict voice, a monolith
reading an answer), and never during the tests.
"""
from __future__ import annotations

import io
import math
import os
import struct
import sys
import threading
import time
import wave
from functools import lru_cache
from typing import Callable, Dict, List, Optional, Tuple

RATE = 22050
LOCK_HZ = 1706.35          # magi's selector pulse (PULSE_F)
VOLUME = 0.10              # magi's PULSE_AMP: quiet
LONGEST = 0.2              # no cue is longer than this, in seconds
VOICE_QUIET_SECONDS = 30.0  # after ARBITER's voice is sent off, no tone for this long

# (frequency at start, frequency at end, seconds, wave) for each piece; 0 Hz is silence.
Piece = Tuple[float, float, float, str]
CUES: Dict[str, List[Piece]] = {
    "lock": [(LOCK_HZ, LOCK_HZ, 0.055, "sine"), (0, 0, 0.04, "sine"), (LOCK_HZ, LOCK_HZ, 0.055, "sine")],
    "confirm": [(880.0, 880.0, 0.07, "sine"), (0, 0, 0.015, "sine"), (1320.0, 1320.0, 0.09, "sine")],
    "alert": [(520.0, 300.0, 0.18, "square")],
}

_quiet_until = 0.0
_lock = threading.Lock()


def in_tests() -> bool:
    return "pytest" in sys.modules or bool(os.environ.get("PYTEST_CURRENT_TEST"))


def samples(cue: str) -> List[float]:
    """The cue as samples from -1 to 1, with a 4 ms fade at each end of every piece so nothing clicks."""
    out: List[float] = []
    for start, end, seconds, shape in CUES[cue]:
        count = int(RATE * seconds)
        fade = int(RATE * 0.004)
        phase = 0.0
        for index in range(count):
            if not start:
                out.append(0.0)
                continue
            frequency = start + (end - start) * index / max(1, count - 1)
            phase += 2 * math.pi * frequency / RATE
            value = math.sin(phase)
            if shape == "square":
                value = 0.6 * (1.0 if value >= 0 else -1.0)
            envelope = min(1.0, index / fade if fade else 1.0, (count - 1 - index) / fade if fade else 1.0)
            out.append(VOLUME * value * envelope)
    return out


@lru_cache(maxsize=None)
def wav_bytes(cue: str) -> bytes:
    """The cue as a 16-bit mono WAV file in memory."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(b"".join(struct.pack("<h", round(max(-1.0, min(1.0, s)) * 32767)) for s in samples(cue)))
    return buffer.getvalue()


def duration(cue: str) -> float:
    return sum(seconds for *_, seconds, _ in CUES[cue])


def hold_for_voice(seconds: float = VOICE_QUIET_SECONDS) -> None:
    """A voice is about to speak: no tone for this long."""
    global _quiet_until
    _quiet_until = max(_quiet_until, time.monotonic() + seconds)


def _default_player(data: bytes) -> None:
    import winsound  # Windows only; elsewhere the tones simply stay silent
    winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)


def play(cue: str, *, theme_key: str, enabled: bool, voice_busy: bool = False, wait: bool = False,
         player: Optional[Callable[[bytes], None]] = None) -> bool:
    """Play a cue if it may play now; True when it was started. `wait` plays it before returning (used just before a
    voice starts, so the tone never runs under it); otherwise it plays on its own thread."""
    if (theme_key not in {"eva", "nerv"} or not enabled or voice_busy or cue not in CUES
            or time.monotonic() < _quiet_until or (player is None and in_tests())):
        return False
    data, run = wav_bytes(cue), player or _default_player

    def go() -> None:
        if not _lock.acquire(blocking=False):
            return  # a cue is already playing; never pile them up
        try:
            run(data)
        except Exception:
            pass  # no sound device: the board works the same without tones
        finally:
            _lock.release()

    if wait:
        go()
    else:
        threading.Thread(target=go, name="magi-tone", daemon=True).start()
    return True
