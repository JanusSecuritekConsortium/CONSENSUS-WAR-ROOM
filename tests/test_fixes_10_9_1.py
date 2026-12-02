"""10.9.1: the system log names the looked-up passages an extra round leaves out (Gemini's idea 4, owner: "add
Gemini's idea 4, log the left-out passages", 2 Dec 2026), so the two-word rule of 10.8.2 can be checked for being
too strict. Example data only.
"""
from __future__ import annotations

from core.voting import orchestrator as orchestrator_module
from core.voting.orchestrator import new_passages
from core.voting.relevance import LEFT_OUT_LOGGED, LEFT_OUT_TITLE_CHARS, left_out_record
from tests.test_fixes_10_8_2 import DOORS
from tests.test_owner_approved_2026_12_01 import _ScriptedRuntime, _deliberate_looking_up

WIRE = {"source": "https://example.test/wire", "title": "The Wire",
        "text": "A door of the embassy was damaged overnight."}


def test_a_left_out_passage_keeps_its_source_title_and_shared_words():
    record = left_out_record(WIRE, DOORS)
    assert record == {"source": "https://example.test/wire", "title": "The Wire", "shared": ["door"]}


def test_an_earlier_vote_without_a_title_is_named_by_its_first_words():
    long_vote = {"source": "decision:x", "text": "Earlier vote:   buy a new kettle for the kitchen. " + "word " * 60}
    title = left_out_record(long_vote, DOORS)["title"]
    assert title.startswith("Earlier vote: buy a new kettle") and "  " not in title
    assert len(title) <= LEFT_OUT_TITLE_CHARS and title.endswith("...")


def test_new_passages_records_what_it_left_out():
    found = [{"source": "decision:x", "text": "Name cards on the meeting-room doors were approved."}, WIRE]
    unrelated = []
    assert [item["source"] for item in new_passages(found, DOORS, {}, unrelated)] == ["decision:x"]
    assert unrelated == [left_out_record(WIRE, DOORS)]


def _events(monkeypatch):
    events = []
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, payload, **k: events.append((name, payload)))
    return events


# The scripted vote below is on "Buy a kettle"; the wire story shares no key word with it.
def test_the_log_names_the_passages_left_out_when_the_reruns_end(monkeypatch):
    events = _events(monkeypatch)
    _deliberate_looking_up(_ScriptedRuntime(agree_from=99), lambda questions: [WIRE])
    ended = [payload for name, payload in events if name == "rerun_without_new_information"]
    assert ended[0]["unrelated"] == 1
    assert ended[0]["left_out"] == [{"source": "https://example.test/wire", "title": "The Wire", "shared": []}]


def test_the_log_names_them_beside_passages_that_were_used(monkeypatch):
    events = _events(monkeypatch)
    useful = {"source": "decision:earlier", "text": "Earlier vote: Buy a kettle. Verdict: APPROVE."}
    _deliberate_looking_up(_ScriptedRuntime(agree_from=4), lambda questions: [useful, WIRE])
    looked = [payload for name, payload in events if name == "rerun_lookup"]
    assert looked[0]["passages"] == 1 and [item["title"] for item in looked[0]["left_out"]] == ["The Wire"]


def test_a_long_list_is_cut_in_the_log_but_counted_in_full(monkeypatch):
    events = _events(monkeypatch)
    many = [{"source": f"https://example.test/{n}", "title": f"Story {n}", "text": "Weather report."}
            for n in range(LEFT_OUT_LOGGED + 3)]
    _deliberate_looking_up(_ScriptedRuntime(agree_from=99), lambda questions: many)
    ended = [payload for name, payload in events if name == "rerun_without_new_information"]
    assert ended[0]["unrelated"] == LEFT_OUT_LOGGED + 3 and len(ended[0]["left_out"]) == LEFT_OUT_LOGGED
