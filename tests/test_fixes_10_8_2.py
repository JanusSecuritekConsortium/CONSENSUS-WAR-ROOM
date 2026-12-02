"""10.8.2: an extra round uses only looked-up passages that are about the proposal (owner, 2 Dec 2026).

The voters' open questions are worded generically, so in two test votes every looked-up passage was unrelated
(a hijacked airliner's pilot for "a pilot test", an undersea cable for "cables"). A passage now needs at least
two key words in common with the proposal itself. Example data only.
"""
from __future__ import annotations

from config.names import AETERNUM, RATIONALIS
from core.voting import orchestrator as orchestrator_module
from core.voting.orchestrator import new_passages
from core.voting.relevance import about_the_proposal, key_words
from tests.test_owner_approved_2026_12_01 import _ScriptedRuntime, _deliberate_looking_up

DOORS = "Should the team put name cards on the meeting-room doors so rooms are found faster?"


def test_word_forms_meet_and_common_words_do_not_count():
    assert key_words("labels labelling labeled") == key_words("label")
    assert key_words("cables") == key_words("cable") and key_words("moved moving moves") == key_words("move")
    assert key_words("Should the team provide data on the time and cost this week?") == set()


def test_a_passage_about_the_proposal_is_kept():
    passage = {"source": "decision:x", "text": "Earlier vote: name cards on each meeting-room door. Verdict: APPROVE."}
    assert about_the_proposal(passage, DOORS)


def test_a_passage_matching_only_the_questions_words_is_not():
    # The questions asked for "a pilot test" and "baseline data"; the archive answered with the news.
    passage = {"source": "https://example.test/wire", "title": "The Wire",
               "text": "An airliner's pilot was wounded during an attempted hijacking; baseline data were released."}
    assert not about_the_proposal(passage, DOORS)


def test_one_shared_word_is_not_enough_unless_the_proposal_has_only_one():
    passage = {"source": "https://example.test/wire", "text": "A door of the embassy was damaged overnight."}
    assert not about_the_proposal(passage, DOORS)
    assert about_the_proposal({"source": "decision:k", "text": "The kettle was replaced."}, "Buy a kettle?")


def test_accents_and_spanish_common_words():
    proposal = "¿Debería el equipo etiquetar los cables de la impresora?"
    assert about_the_proposal({"source": "decision:e", "text": "Etiquetar la impresora ahorró tiempo."}, proposal)
    assert not about_the_proposal({"source": "decision:f", "text": "Debería el equipo hacer todo esta semana."},
                                  proposal)


def test_new_passages_leaves_out_unrelated_ones_and_says_which():
    found = [{"source": "decision:x", "text": "Name cards on the meeting-room doors were approved."},
             {"source": "https://example.test/wire", "text": "An airliner's pilot was wounded."}]
    unrelated = []
    kept = new_passages(found, DOORS, {}, unrelated)
    assert [item["source"] for item in kept] == ["decision:x"]
    assert [item["source"] for item in unrelated] == ["https://example.test/wire"]  # records since 10.9.1


def test_only_unrelated_passages_end_the_reruns(monkeypatch):
    events = []
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, payload, **k: events.append((name, payload)))
    runtime = _ScriptedRuntime(agree_from=99)
    unrelated = {"source": "https://example.test/wire", "text": "An airliner's pilot was wounded during a hijacking."}
    _, _, asked = _deliberate_looking_up(runtime, lambda questions: [unrelated])
    assert len(asked) == 1 and max(runtime.rounds_seen) == 3  # no extra round of about 50 minutes for nothing
    ended = [payload for name, payload in events if name == "rerun_without_new_information"]
    assert ended and ended[0]["unrelated"] == 1
    assert {item["agent"] for item in asked[0]} == {AETERNUM, RATIONALIS}
