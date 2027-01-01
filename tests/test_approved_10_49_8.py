"""10.49.8, proposal 130: the owner's startup brief is shortened once before BELLATOR's news is dropped."""
from __future__ import annotations

import json

from core.prompting import fit

BRIEF = "memory_context.second_brain"
NEWS = "bellator_context_packet.rss_intelligence.items"


def render(context):
    return json.dumps(context)


def packet(brief=4_000, news=6, references=2):
    return {
        "memory_context": {"external_reference_context": {"matches": ["r" * 400] * references}, "items": [],
                           "second_brain": {"content": "b" * brief}},
        "bellator_context_packet": {"rss_intelligence": {"items": ["n" * 400] * news, "citations": ["c" * 50],
                                                         "item_count": news}},
    }


def fitted(monkeypatch, context, budget):
    monkeypatch.setattr(fit, "char_budget", lambda *a: budget)
    return fit.fit_prompt(render, context, 900)


def test_the_brief_makes_room_before_any_news_goes(monkeypatch):
    context = packet()
    prompt, trimmed = fitted(monkeypatch, context, 5_000)
    assert len(prompt) <= 5_000
    assert trimmed[-1] == BRIEF and trimmed.count(BRIEF) == 1
    assert NEWS not in trimmed and len(context["bellator_context_packet"]["rss_intelligence"]["items"]) == 6


def test_references_and_citations_still_go_before_the_brief(monkeypatch):
    _, trimmed = fitted(monkeypatch, packet(), 5_000)
    assert trimmed.index(BRIEF) == 3 and BRIEF not in trimmed[:3]
    context = packet(references=4)
    _, trimmed = fitted(monkeypatch, context, 7_200)
    assert BRIEF not in trimmed and context["memory_context"]["second_brain"]["content"] == "b" * 4_000


def test_the_brief_is_shortened_only_once_before_news(monkeypatch):
    context = packet()
    _, trimmed = fitted(monkeypatch, context, 3_500)
    assert trimmed.count(BRIEF) == 1 and NEWS in trimmed
    news = context["bellator_context_packet"]["rss_intelligence"]
    assert 0 < len(news["items"]) < 6 and news["item_count"] == len(news["items"])
    assert len(context["memory_context"]["second_brain"]["content"]) >= 2_000


def test_a_brief_already_at_its_floor_does_not_stop_the_trimming(monkeypatch):
    context = packet(brief=fit.BRIEF_FLOOR)
    prompt, trimmed = fitted(monkeypatch, context, 2_000)
    assert len(prompt) <= 2_000 and BRIEF not in trimmed and NEWS in trimmed


def test_without_news_the_brief_still_goes_last(monkeypatch):
    context = packet(news=0)
    context["memory_context"]["items"] = [{"source": "decision:1", "text": "m" * 900}]
    _, trimmed = fitted(monkeypatch, context, 4_400)
    assert "memory_context.items" in trimmed and BRIEF not in trimmed
