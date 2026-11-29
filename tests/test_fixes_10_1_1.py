"""10.1.1: AURELIUS's key form closes itself once the key works, and a web vote's memory check uses its own settings."""
from __future__ import annotations

import pytest

from integrations.mcp import tribunal_job as job


def form():
    """The key form; skipped where tkinter is missing (Linux and GitHub CI), like tests/test_voice_relay.py."""
    pytest.importorskip("tkinter")
    from integrations.msty.personal import voice_setup
    return voice_setup


class Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Button(dict):
    def __init__(self):
        super().__init__(state="normal")

    def config(self, **options):
        self.update(options)


class Root:
    def __init__(self):
        self.pending, self.destroyed = [], False

    def after(self, ms, callback):
        self.pending.append((ms, callback))

    def destroy(self):
        self.destroyed = True

    def run(self, steps=20):
        for _ in range(steps):
            if not self.pending or self.destroyed:
                return
            self.pending.pop(0)[1]()


def test_the_form_closes_by_itself_once_the_saved_key_works_again():
    voice_setup = form()
    root, token, button, state = Root(), Var(), Button(), Var("Solo se comprueba la conexión.")
    answers = iter([False, False, True])
    checks = []
    voice_setup.close_when_working(root, token, button, state, works=lambda: checks.append(1) or next(answers),
                                   start=lambda job: job())
    assert root.pending[0][0] == voice_setup.CLOSE_CHECK_MS  # no check at once: the form opened for a rejected key
    root.run()
    assert len(checks) == 3 and root.destroyed
    assert state.get() == voice_setup.WORKS_AGAIN and button["state"] == "disabled"


def test_the_form_stays_while_the_owner_is_typing_a_key():
    voice_setup = form()
    root, token, button, state = Root(), Var("half-typed"), Button(), Var()
    checks = []
    voice_setup.close_when_working(root, token, button, state, works=lambda: checks.append(1) or True,
                                   start=lambda job: job())
    root.run(steps=5)
    assert checks == [] and not root.destroyed


def test_saved_key_works_closes_its_connection_and_never_raises():
    voice_setup = form()
    closed = []

    class Client:
        def __init__(self, ok):
            self.ok = ok

        def initialize(self):
            if not self.ok:
                raise RuntimeError("rejected")

        def close(self):
            closed.append(self.ok)

    assert voice_setup.saved_key_works(lambda: Client(True)) is True
    assert voice_setup.saved_key_works(lambda: Client(False)) is False
    assert closed == [True, False]

    def no_key():
        raise ValueError("Configure the local MCP bearer token")
    assert voice_setup.saved_key_works(no_key) is False


def test_a_web_votes_memory_check_measures_its_own_settings(tmp_path, monkeypatch):
    seen = []

    def settings_config(settings=None):
        seen.append(settings)
        raise RuntimeError("stop here")  # memory_note treats any error as "cannot tell"
    monkeypatch.setattr(job, "settings_config", settings_config)
    settings = {"backend": "msty-local", "majority": 3}
    started = job.start("Should the library open on Sundays?", jobs_dir=tmp_path, launch=lambda ticket: None,
                        free_local_ai=lambda: [], options={"source": "the web API", "settings": settings})
    assert started["status"] == "queued" and seen == [settings]
