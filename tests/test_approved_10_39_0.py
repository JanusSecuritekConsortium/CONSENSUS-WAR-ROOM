"""10.39.0: proposals 101 to 104 of the 22 Dec 2026 review (owner, 23 Dec: "Yes, do 104", "and all of the above")."""
from __future__ import annotations

import http.server
import json
import threading
import time

import pytest

from config.names import BELLATOR
from config.nodes import DEFAULT_NODES
from core.llm import online
from core.llm.generation import GenerationControl, SubmissionCancelled
from core.prompting.assembler import IN_EVIDENCE_PASSAGES, assemble_monolith_prompt
from core.prompting.fit import fit_prompt
from core.voting.evidence import audit_evidence, supplied_passages
from core.voting.parser import parse_unit_float, parse_vote, split_list
from integrations.mcp import tribunal_job as job

TEXT = "The archive stays on the portable drive. Nothing is copied to the cloud."


# ---- 101: a number with an exponent is read as what it says ---------------------------------------------

@pytest.mark.parametrize("value, expected", [
    ("2e-1", 0.2), ("8.5e-1", 0.85), ("2E-01", 0.2), ("1e0", 1.0), ("5e-1 (low)", 0.5), ("2e-1%", 0.002),
    ("2e1", None), ("0.8", 0.8), ("85%", 0.85), ("0,85", 0.85), ("0.9.", 0.9),
])
def test_an_exponent_is_part_of_the_number(value, expected):
    parsed = parse_unit_float(value)
    assert parsed is None if expected is None else parsed == pytest.approx(expected)


# ---- 104: semicolons separate the items of a text list -------------------------------------------------

def _answer(conditions: str) -> str:
    return ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.5\nCRITICAL_RISK: false\nRATIONALE: fine\n"
            f"RISKS: a delay, then a cost; noise;\nCONDITIONS: {conditions}")


def test_a_condition_with_a_comma_stays_whole_before_a_semicolon():
    node = DEFAULT_NODES[BELLATOR]
    vote = parse_vote(_answer("If the backup fails, stop deployment;"), node, 0.1, "fixture")
    assert vote.conditions == ["If the backup fails, stop deployment"]
    assert vote.risks == ["a delay, then a cost", "noise"]
    assert parse_vote(_answer("audit, rollback"), node, 0.1, "fixture").conditions == ["audit", "rollback"]
    assert parse_vote(_answer("none;"), node, 0.1, "fixture").conditions == []
    assert split_list("Keep 1,000; review in 2027") == ["Keep 1,000", "review in 2027"]


def test_the_prompt_asks_for_semicolons():
    prompt = assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], "q", {})
    assert "comma-separated" not in prompt
    for field in ("RISKS: ", "CONDITIONS: ", "SUGGESTIONS: "):
        line = next(line for line in prompt.splitlines() if line.startswith(field))
        assert "each ended with a semicolon (;)" in line


# ---- 102: the owner's brief is a passage like any other ------------------------------------------------

def _context(content: str = TEXT) -> dict:
    context = {"memory_context": {"summary": "none", "items": [], "second_brain": {
        "status": "available", "source": "brief.md", "content": content, "scope": "curated startup brief only"}}}
    context["evidence_passages"] = supplied_passages("q", context)
    return context


@pytest.mark.parametrize("quote, anchor", [
    ("stays on the portable drive", "matched"), ("stays in the cloud", "mismatch"), (None, "missing_quote")])
def test_a_quote_from_the_brief_is_checked(quote, anchor):
    argument = {"evidence": [{"source": "brief.md", "detail": "where it is kept", "quote": quote}]}
    assert audit_evidence(argument, _context())[0]["anchor"] == anchor


def test_the_brief_is_printed_once_and_still_shortened():
    prompt = assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], "q", _context())
    assert prompt.count("The archive stays on the portable drive.") == 1 and IN_EVIDENCE_PASSAGES in prompt
    context = _context("A plain sentence about folders. " * 250)

    def render(current: dict) -> str:
        current["evidence_passages"] = supplied_passages("q", current)
        return assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], "q", current)
    full = len(render(context))
    fitted, trimmed = fit_prompt(render, context, 6000)
    assert "memory_context.second_brain" in trimmed and len(fitted) < full
    passage = next(item for item in context["evidence_passages"] if item["source"] == "brief.md")
    assert passage["text"] == context["memory_context"]["second_brain"]["content"]


def test_a_withheld_brief_is_no_passage_either():
    context = _context()
    assert online.strip_personal_context(context)
    assert TEXT not in json.dumps(supplied_passages("q", context)[1:])
    unread = {"second_brain": {"status": "brief_too_large"}}
    assert [item["source"] for item in supplied_passages("q", unread)] == ["proposal"]


# ---- 103: background votes have one limit for the whole answer, and a cancel stops an answer -----------

class _Dribble(http.server.BaseHTTPRequestHandler):
    """A model server that keeps sending a space and never finishes."""

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.server.asked.set()
        try:
            while not self.server.over.is_set():
                self.wfile.write(b" ")
                self.wfile.flush()
                time.sleep(0.05)
        except OSError:
            pass

    def log_message(self, *args):
        pass


@pytest.fixture
def dribble():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Dribble)
    server.asked, server.over = threading.Event(), threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server, f"http://127.0.0.1:{server.server_port}"
    server.over.set()
    server.shutdown()
    server.server_close()


@pytest.fixture
def background(monkeypatch):
    """_deliberate with a Tribunal that makes one real model call through the runtime's control."""
    import core.tribunal
    from integrations.msty import api

    def use(url: str, limit: float) -> dict:
        seen: dict = {}

        class Tribunal:
            def __init__(self, nodes, runtime, rules=None, theme_key=None):
                seen["control"] = runtime.generation_control
                runtime.generation_control.timeout = min(runtime.generation_control.timeout, limit)

            def deliberate(self, query, **kw):
                return api.send_prompt("m", "p", base_url=url, control=seen["control"])
        monkeypatch.setattr(core.tribunal, "Tribunal", Tribunal)
        return seen
    return use


def test_a_dribbling_server_is_stopped_at_the_limit(dribble, background):
    seen = background(dribble[1], 1.0)
    started = time.monotonic()
    with pytest.raises(Exception, match="timed out"):
        job._deliberate("q", options={"settings": {"backend": "msty-local", "generation_timeout_seconds": 1500}})
    assert time.monotonic() - started < 20
    assert isinstance(seen["control"], GenerationControl)


def test_a_cancel_on_the_ticket_ends_an_answer_being_written(dribble, background, monkeypatch, tmp_path):
    server, url = dribble
    background(url, 60.0)
    real = job._watch_cancel
    monkeypatch.setattr(job, "_watch_cancel", lambda path, control: real(path, control, poll=0.05))
    path = tmp_path / "abc123abc123.json"
    path.write_text(json.dumps({"status": "running"}), encoding="utf-8")

    def cancel() -> None:
        server.asked.wait(20)
        job.cancel("abc123abc123", jobs_dir=tmp_path)
    monkeypatch.setattr(job, "status", lambda ticket, jobs_dir: {"status": "running"})
    owner = threading.Thread(target=cancel)
    owner.start()
    started = time.monotonic()
    with pytest.raises(SubmissionCancelled):
        job._deliberate("q", options={"settings": {"backend": "msty-local"}}, ticket_path=path)
    owner.join()
    assert time.monotonic() - started < 40


def test_the_cancel_watch_ends_with_the_vote(tmp_path):
    path = tmp_path / "t.json"
    path.write_text("{}", encoding="utf-8")
    control = GenerationControl()
    with job._watch_cancel(path, control, poll=0.01):
        time.sleep(0.05)
    control.check()  # no cancel was asked for
    assert not [thread for thread in threading.enumerate() if thread.name == "cancel-watch"]


def test_the_wording_says_a_cancel_works_within_seconds():
    from integrations.phone.page import PAGE
    assert "Cancelling: it stops within seconds." in PAGE and "within seconds" in job.CANCELLING_DETAIL
