"""Keep test deliberations out of the owner's decision history and session memory."""
import atexit
import os
import shutil
import tempfile

import pytest


@pytest.fixture(autouse=True, scope="session")
def _throwaway_model_cache(tmp_path_factory):
    """The provider model-list cache (integrations.msty.api.MODEL_CACHE_PATH) in a throwaway folder (10.19.0).
    Fourteen test files probed the model server through the live cache in _ARBITER: their results depended on what
    CONSENSUS had cached in the last two minutes, and their example model lists were written into it."""
    from integrations.msty import api
    original = api.MODEL_CACHE_PATH
    api.MODEL_CACHE_PATH = tmp_path_factory.mktemp("model-cache") / "provider_model_cache.json"
    yield
    api.MODEL_CACHE_PATH = original

# Set before any test module imports core.paths, which reads it once.
if not os.environ.get("CONSENSUS_TEST_DECISION_DIR"):
    _folder = tempfile.mkdtemp(prefix="consensus-test-decisions-")
    os.environ["CONSENSUS_TEST_DECISION_DIR"] = _folder
    atexit.register(shutil.rmtree, _folder, ignore_errors=True)

# The system log: tests write their events to a throwaway folder, never to the real log (10.2.0).
if not os.environ.get("CONSENSUS_TEST_LOG_DIR"):
    _logs = tempfile.mkdtemp(prefix="consensus-test-logs-")
    os.environ["CONSENSUS_TEST_LOG_DIR"] = _logs
    atexit.register(shutil.rmtree, _logs, ignore_errors=True)

# Aurelius' private store (accounts, interactions, voice relay) must not receive test data either.
if not os.environ.get("AURELIUS_PRIVATE_DIR"):
    _private = tempfile.mkdtemp(prefix="consensus-test-aurelius-private-")
    os.environ["AURELIUS_PRIVATE_DIR"] = _private
    atexit.register(shutil.rmtree, _private, ignore_errors=True)

# Operator profiles and PINs: tests use an empty throwaway file, never the owner's, so the PIN lock is off.
if not os.environ.get("CONSENSUS_USERS_FILE"):
    _users = tempfile.mkdtemp(prefix="consensus-test-users-")
    os.environ["CONSENSUS_USERS_FILE"] = os.path.join(_users, "users.json")
    atexit.register(shutil.rmtree, _users, ignore_errors=True)

# The one-vote-at-a-time lock: tests use their own file, so a vote running in the owner's app never blocks them.
if not os.environ.get("CONSENSUS_VOTE_LOCK"):
    _lock = tempfile.mkdtemp(prefix="consensus-test-vote-lock-")
    os.environ["CONSENSUS_VOTE_LOCK"] = os.path.join(_lock, "vote_in_progress.lock")
    atexit.register(shutil.rmtree, _lock, ignore_errors=True)

# Msty Local AI: a test vote must never unload AURELIUS's model on the owner's PC or read its graphics card (10.7.0).
os.environ["CONSENSUS_LOCAL_AI_URL"] = ""

# The world map downloads GDELT news events; tests must not reach the network for them.
os.environ.setdefault("BELLATOR_GDELT_EVENTS", "0")

# The owner's .env must not switch feeds or keys on in tests, and tests show no Windows notifications.
os.environ["CONSENSUS_DATA_ENV_FILE"] = ""
os.environ["CONSENSUS_DESKTOP_ALERTS"] = "0"
# A game the owner is playing must not make tests' mail scans wait (10.9.0); game-mode tests switch it on.
os.environ["CONSENSUS_GAME_MODE"] = "0"

# Online voter models: ignore the owner's .env (keys and model choices) and any shell settings,
# so no test reaches a paid API. Tests that need a route set it themselves.
os.environ["CONSENSUS_ONLINE_ENV_FILE"] = ""
for _name in [name for name in os.environ if name.startswith("CONSENSUS_ONLINE_MODEL_")]:
    del os.environ[_name]


# ---- tests that open real CONSENSUS windows ---------------------------------------------------
# A plain local `pytest` must not put the desktop app on the owner's screen. Tests marked
# `opens_window` start the real Flet app (hidden or not) and run only when
# CONSENSUS_GUI_TESTS=1, which CI sets. Without it, any other test that reaches flet.app()
# fails with a clear error instead of opening a window.
import pytest

GUI_TESTS_ENABLED = os.environ.get("CONSENSUS_GUI_TESTS") == "1"


def pytest_configure(config):
    config.addinivalue_line("markers", "opens_window: starts the real desktop app; needs CONSENSUS_GUI_TESTS=1")


def pytest_collection_modifyitems(config, items):
    if GUI_TESTS_ENABLED:
        return
    skip = pytest.mark.skip(reason="opens a CONSENSUS window; set CONSENSUS_GUI_TESTS=1 to run")
    for item in items:
        if "opens_window" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True, scope="session")
def _no_windows_unless_asked():
    if GUI_TESTS_ENABLED:
        yield
        return
    try:
        import flet
    except ImportError:
        yield
        return

    def refuse(*args, **kwargs):
        raise RuntimeError("This test tried to open a CONSENSUS window; mark it opens_window "
                           "or stub the launcher. Set CONSENSUS_GUI_TESTS=1 to allow it.")

    patcher = pytest.MonkeyPatch()
    patcher.setattr(flet, "app", refuse)
    yield
    patcher.undo()
