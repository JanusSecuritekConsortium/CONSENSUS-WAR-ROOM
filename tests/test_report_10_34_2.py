"""10.34.2: the four issues of the report of 16 Dec 2026. Example data only; no model is called and no window opens.

1. Tests that ran a vote added example proposals to the owner's real proposal history.
2. Conflicting units (20°C and 20°F, 5 kg and 5 lb) could be listed as settled agreement.
3. A failed "saving the verdict" mark let a cancel promise "nothing is saved" while the vote went on to save it.
4. An online answer that kept trickling in could run past the time limit the countdown showed.
"""
from __future__ import annotations

import gzip
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from core.llm import online
from core.models import FinalVerdict, Vote, VoteValue
from integrations.mcp import tribunal_job as job

QUESTION = "Should the team label the spare USB cables by length?"


# ---- 1: proposals and verdict files from tests stay out of the owner's reports --------------------------------

def test_1_tests_keep_proposals_verdicts_and_dossiers_in_their_own_folder():
    from core.export.dossier import DOSSIER_DIR
    from core.export.simulation import SIMULATION_DOSSIER_DIR
    from core.export.verdict import VERDICT_DIR
    from core.paths import SYSTEM_ROOT
    from core.proposals.store import PROPOSAL_HISTORY_PATH
    test_dir = Path(os.environ["CONSENSUS_TEST_DECISION_DIR"]).resolve()
    real = (SYSTEM_ROOT / "reports").resolve()
    for path in (PROPOSAL_HISTORY_PATH, VERDICT_DIR, DOSSIER_DIR, SIMULATION_DOSSIER_DIR):
        assert test_dir in path.resolve().parents
        assert real not in path.resolve().parents


def test_1_a_vote_run_by_a_test_writes_its_proposal_to_the_test_folder():
    from config.runtime import RuntimeConfig
    from core.paths import SYSTEM_ROOT
    from core.proposals.store import PROPOSAL_HISTORY_PATH, get_proposal
    from ui import flet_app as gui
    real = SYSTEM_ROOT / "reports" / "proposal_history.jsonl"
    before = real.stat().st_mtime if real.exists() else None
    state = gui.create_gui_state("eva", RuntimeConfig(theme="eva", backend="mock"))
    gui.submit_proposal_live_for_gui(state, QUESTION, skip_animations=True)
    assert get_proposal(state.last_proposal_record_id, path=PROPOSAL_HISTORY_PATH)["body"] == QUESTION
    assert (real.stat().st_mtime if real.exists() else None) == before


# ---- 2: different units are never settled agreement ------------------------------------------------------------

def _points(*conditions):
    from core.voting.decision_points import decision_points
    keys = (RATIONALIS, AETERNUM, BELLATOR)
    votes = {key: Vote(node_key=key, role=key, vote=VoteValue.APPROVE, confidence=0.9, reasoning="ok",
                       conditions=[text], model="m") for key, text in zip(keys, conditions)}
    result = type("Result", (), {"verdict": FinalVerdict.APPROVE, "votes": votes})()
    return decision_points(result)


@pytest.mark.parametrize("first, second", [
    ("Keep the server room at 20°C", "Keep the server room at 20°F"),
    ("Keep the server room at 20 degrees Celsius", "Keep the server room at 20 degrees Fahrenheit"),
    ("Ship the samples in 5 kg boxes", "Ship the samples in 5 lb boxes"),
    ("Fence the yard 100 m from the road", "Fence the yard 100 ft from the road"),
    ("Store 20 litres of water", "Store 20 gallons of water"),
    ("Limit the van to 50 km/h", "Limit the van to 50 mph"),
    ("Keep the freezer at -18°C", "Keep the freezer at 18°C"),
    ("Pay the supplier 500 GBP", "Pay the supplier 500 USD"),
])
def test_2_conditions_with_different_units_are_left_to_the_owner(first, second):
    points = _points(first, second, first)
    assert not points["settled"]
    assert points["decide"]  # "Voters differ", or each wording on its own line when the unit is a key word too


@pytest.mark.parametrize("first, second", [
    ("Keep the server room at 20°C", "keep the server room at 20 ºC"),
    ("Keep the server room at 20°C", "Keep the server room at 20 degrees Celsius"),
    ("Ship the samples in 1 kg boxes", "Ship the samples in 1000 g boxes"),
    ("Fence the yard 1 km from the road", "Fence the yard 1000 metres from the road"),
    ("Store 2 l of water", "Store 2000 ml of water"),
    ("Retry the upload 3 times", "Retry the upload 3 times"),
])
def test_2_the_same_amount_in_the_same_or_an_exact_metric_unit_is_still_settled(first, second):
    points = _points(first, second, first)
    assert points["settled"] and not points["decide"]


def test_2_unit_reading():
    from core.voting.decision_points import _amounts, _units
    assert _units("at 20°C and 68°F") == ("celsius", "fahrenheit")
    assert _units("heat to 20° and then 30 degrees") == ("degree", "degree")
    assert _amounts("heat to 20°") != _amounts("heat to 20°C")
    assert _amounts("1 lb") != _amounts("0.45 kg")  # other systems are never converted: shown as differing
    assert _amounts("keep logs 30 days") == _amounts("keep logs 1 month")  # proposal 70 unchanged
    assert _amounts("retry 3 times") == _amounts("retry 3 retries")  # unknown words still not compared


# ---- 3: a cancel never promises "nothing is saved" while the verdict is being saved -----------------------------

def _start(jobs: Path) -> str:
    return job.start(QUESTION, jobs_dir=jobs, launch=lambda ticket: None, check_memory=lambda: None,
                     free_local_ai=lambda: [])["ticket"]


def _busy_lock(monkeypatch, busy: list) -> None:
    original = job._ticket_lock

    def lock(path, *args, **kwargs):
        if busy:
            raise job.TicketBusy("The ticket is being updated; try again in a moment.")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(job, "_ticket_lock", lock)


def test_3_when_the_ticket_cannot_be_marked_the_marker_file_still_refuses_a_cancel(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    ticket = _start(tmp_path)
    busy: list = []
    _busy_lock(monkeypatch, busy)
    original = job._write

    def write(path, record):
        if busy:
            raise OSError("the ticket cannot be written just now")
        return original(path, record)

    monkeypatch.setattr(job, "_write", write)
    refused = []

    def deliberate(query, ask_owner=None, on_event=None):
        busy.append(True)
        try:
            on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        finally:
            busy.clear()
        assert not json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8")).get("saving_verdict")
        with pytest.raises(ValueError, match="Too late to cancel"):
            job.cancel(ticket, jobs_dir=tmp_path)
        refused.append(True)
        return result(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert refused and record["status"] == "finished" and record.get("result")
    assert not (tmp_path / f"{ticket}.saving").exists()


def test_3_a_cancel_that_still_got_through_is_reported_as_too_late(tmp_path, monkeypatch):
    from tests.test_tribunal_job import result
    ticket = _start(tmp_path)
    # The marker file cannot be written either (its folder is missing).
    monkeypatch.setattr(job, "_saving_marker", lambda path: tmp_path / "missing" / f"{ticket}.saving")
    original = job._write

    def deliberate(query, ask_owner=None, on_event=None):
        on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        # The worst case: the mark is lost and the owner's cancel still lands on the ticket.
        stored = json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))
        stored.update(cancel_requested=True, saving_verdict=False)
        original(tmp_path / f"{ticket}.json", stored)
        return result(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    saved = json.loads((tmp_path / f"{ticket}.json").read_text(encoding="utf-8"))
    assert record["status"] == saved["status"] == "finished" and saved.get("result")
    assert saved["detail"] == job.LATE_CANCEL_DETAIL and "verdict is saved" in saved["detail"]


def test_3_a_cancel_before_the_save_still_stops_the_vote_and_leaves_no_marker(tmp_path):
    ticket = _start(tmp_path)
    saved = []

    def deliberate(query, ask_owner=None, on_event=None):
        job.cancel(ticket, jobs_dir=tmp_path)
        on_event({"type": "verdict_saving", "phase": "verdict", "verdict": "APPROVE"})
        saved.append(query)

    record = job.run(ticket, jobs_dir=tmp_path, deliberate=deliberate)
    assert record["status"] == "cancelled" and saved == []
    assert not (tmp_path / f"{ticket}.saving").exists()


# ---- 4: an online answer keeps to the limit the countdown shows ------------------------------------------------

class _Server(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length") or 0))
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("content-type", "application/json")
        if self.path == "/gzip":
            packed = gzip.compress(body)
            self.send_header("content-encoding", "gzip")
            self.send_header("content-length", str(len(packed)))
            self.end_headers()
            self.wfile.write(packed)
            return
        self.end_headers()
        try:
            if self.path == "/trickle":  # keep-alive spaces every 0.1 s for 4 s, then the answer
                for _ in range(40):
                    self.wfile.write(b" ")
                    self.wfile.flush()
                    time.sleep(0.1)
            self.wfile.write(body)
        except OSError:
            pass  # the client gave up

    def log_message(self, *args):
        pass


@pytest.fixture()
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Server)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_4_a_trickling_answer_is_given_up_at_the_limit(server):
    started = time.monotonic()
    with pytest.raises(httpx.TimeoutException):
        online._post(f"{server}/trickle", {}, {"q": 1}, 1.0)
    assert time.monotonic() - started < 2.5  # the whole answer would take over 4 s


def test_4_a_trickling_answer_is_given_up_at_the_limit_when_cancellable_too(server):
    started = time.monotonic()
    with pytest.raises(httpx.TimeoutException):
        online._CancellablePost()(f"{server}/trickle", {}, {"q": 1}, 1.0)
    assert time.monotonic() - started < 2.5


def test_4_ordinary_and_compressed_answers_still_read(server):
    assert online._post(f"{server}/plain", {}, {"q": 1}, 5.0).json() == {"ok": True}
    assert online._post(f"{server}/gzip", {}, {"q": 1}, 5.0).json() == {"ok": True}
    assert online._CancellablePost()(f"{server}/gzip", {}, {"q": 1}, 5.0).json() == {"ok": True}


def test_4_the_retry_without_a_temperature_gets_only_the_time_left(monkeypatch):
    monkeypatch.setattr(online, "_api_key", lambda provider: "test-key")
    limits = []

    def post(url, headers, body, timeout):
        limits.append(timeout)
        if "temperature" in body:
            time.sleep(0.3)
            return httpx.Response(400, json={"error": {"message": "temperature is not supported"}},
                                  request=httpx.Request("POST", url))
        return httpx.Response(200, json={"choices": [{"message": {"content": "APPROVE"}}]},
                              request=httpx.Request("POST", url))

    route = online.parse_route(BELLATOR, "openai:gpt-5")
    online._call(route, "system", "prompt", 0.2, 900, 5.0, post)
    assert limits[0] == 5.0 and 4.0 < limits[1] < 4.8
