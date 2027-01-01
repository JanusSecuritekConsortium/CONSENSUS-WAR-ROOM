"""Keep a voter's prompt inside the local model's context window by dropping the least important extras first.

Msty's llama.cpp server gives every model CONTEXT_TOKENS (the preset's `c = 8192`). A longer request is refused
with "exceeds the available context size" before any answer, and every other model has the same limit, so the
vote would fail. On a busy news day BELLATOR's prompt reached 9,572 tokens. Rather than fail, background extras
are trimmed in this order until the prompt fits: the data feeds' health reports, archive reference passages, news
citations, news items, AETERNUM data items, older retrieved decisions, passages other voters cited, deliberation rounds
older than the latest, the personal brief (shortened to its floor), the passages looked up for earlier extra rounds,
the question lists of the owner's earlier answers, the owner's earlier answers (shortened; the latest answer is
kept whole and every answer stays whole in the saved record), the latest earlier round, shortened to each voter's
vote, claim, objection and conditions, and last the latest extra round's looked-up passages, shortened.
(Proposal 52, owner: "The first six", 11 Dec 2026: every answer of up to 4,000 characters and its questions stayed
in the prompt, so a long vote with long answers could be refused by the server late on.) (Owner, 4 Dec 2026, proposal 32: the brief is shortened before the
looked-up passages go, since those are the evidence the voters asked for.) The proposal, the voter's instructions, the current round and each
peer's claim in the latest earlier round (which later rounds must answer) are never cut.

The test vote of 1 Dec 2026 failed in its first extra round (10.7.1): the passages CONSENSUS looked up were
added to prompts that were already full after every extra had gone, BELLATOR's reached 8,782 tokens and the
server refused it. All three voters were over the budget in that round.

The test vote of 2 Dec 2026 failed in its second extra round (10.8.1): each extra round's looked-up passages
were kept for every later round, and nothing could trim them. BELLATOR's prompt stayed at 26,829 characters
after every other trim (budget about 24,960); its source ids are long web addresses, which take more of the
window per character than prose, so the prompt left no room for the answer and three attempts in a row
stopped at "length".

The feeds' health reports go first since 10.49.6 (night vote of 30 Dec 2026): they are not evidence, but they were kept
until every reference, news item and earlier vote was gone.

The personal brief is shortened once, to about half, before the first news item is dropped (10.49.8, proposal 130, owner
1 Jan 2027: "Yes, do 130"). It took about a third of BELLATOR's prompt and was shortened only after all news was gone, so
BELLATOR read 1 of 12 news items in the night vote of 31 Dec and none in that of 1 Jan. Any further shortening stays late.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Tuple

CONTEXT_TOKENS = 8192   # Msty llama.cpp preset: c = 8192
CHARS_PER_TOKEN = 4.0   # measured 4.3 on an English vote prompt, 3.7 on BELLATOR's rerun prompt of 1 Dec 2026;
                        # the output room (max_output_tokens, 1,600+) is far above a real answer (~250 tokens)
MARGIN_TOKENS = 300     # chat template and the execution-model line
# A voter whose answer is refused gets it back with a correction message added to the same fitted prompt
# (integrations/msty/runtime.py). The problems it lists are capped and the whole message's room is kept free here,
# so the retry cannot go over the window (proposal 25 of the 1 Dec review).
CORRECTION_PROBLEMS_CHARS = 600
CORRECTION_RESERVE_CHARS = 900  # the message's fixed words (about 260 characters) and the capped problems

NEWS_ITEMS = ("bellator_context_packet", "rss_intelligence", "items")
# (path to a list, which end to drop, how many to always keep): least important first.
DROPPABLE = (
    (("memory_context", "external_reference_context", "matches"), -1, 0),
    (("bellator_context_packet", "rss_intelligence", "citations"), -1, 0),
    (NEWS_ITEMS, -1, 0),
    (("aeternum_data_packet", "items"), -1, 0),
    (("memory_context", "items"), -1, 0),
    (("peer_cited_passages",), -1, 0),  # 10.49.4: a dropped one stays citable (orchestrator.carry_earlier_sources)
    # Later rounds answer the latest round: dropping it fails the vote ("peer round unavailable").
    (("deliberation", "previous_rounds"), 0, 1),
)
BRIEF = ("memory_context", "second_brain")
BRIEF_FLOOR = 600       # characters of the personal brief always kept
# The data feeds' health reports (which feed is off or stale and why): not evidence about the proposal, and
# the packet's operator_note still names each feed's status (10.7.1).
DIAGNOSTICS = (
    ("bellator_context_packet", "sources"),
    ("bellator_context_packet", "filters"),
    ("bellator_context_packet", "real_data_layer", "sources"),
    ("aeternum_data_packet", "sources"),
)
LATEST_ROUND = "deliberation.previous_rounds.latest"
LATEST_REASONING_CHARS = 300   # of each peer's reasoning when the latest round is shortened
# Looked-up passages (10.8.1): an earlier extra round's were already weighed in the round they were added for.
EARLIER_LOOKUP = "lookup_answers.earlier"
LATEST_LOOKUP = "lookup_answers.latest"
LOOKUP_PASSAGE_CHARS = 300     # of each of the latest extra round's passages when they are shortened
# The owner's answers to the voters' questions (proposal 52): earlier answers lose their question lists, then are
# shortened; the latest answer is never cut here.
EARLIER_OWNER_QUESTIONS = "owner_answers.earlier.questions"
EARLIER_OWNER_ANSWERS = "owner_answers.earlier"
OWNER_ANSWER_CHARS = 800       # of each earlier answer when it is shortened


def char_budget(max_output_tokens: int, system_prompt_chars: int = 0) -> int:
    return (int((CONTEXT_TOKENS - int(max_output_tokens) - MARGIN_TOKENS) * CHARS_PER_TOKEN) - int(system_prompt_chars)
            - CORRECTION_RESERVE_CHARS)


def _at(context: Dict[str, Any], path: Tuple[str, ...]) -> Any:
    value: Any = context
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _shorter(text: str) -> str:
    return text[:max(BRIEF_FLOOR, len(text) // 2)].rstrip() + " [shortened to fit]"


def _shorten_brief(context: Dict[str, Any]) -> bool:
    """Shorten the personal brief once. True only if it really got shorter, so the fitting loop always ends."""
    holder = _at(context, BRIEF[:-1])
    brief = holder.get(BRIEF[-1]) if isinstance(holder, dict) else None
    if isinstance(brief, str) and len(brief) > BRIEF_FLOOR:
        new = _shorter(brief)
        if len(new) < len(brief):
            holder[BRIEF[-1]] = new
            return True
        return False
    if isinstance(brief, dict):
        for key in ("summary", "text", "content", "body"):
            text = brief.get(key)
            if isinstance(text, str) and len(text) > BRIEF_FLOOR:
                new = _shorter(text)
                if len(new) < len(text):
                    brief[key] = new
                    return True
    return False


def _drop_diagnostics(context: Dict[str, Any]) -> str:
    """Drop one data-feed health report; returns its path, or "" when none is left."""
    for path in DIAGNOSTICS:
        holder = _at(context, path[:-1])
        if isinstance(holder, dict) and path[-1] in holder:
            del holder[path[-1]]
            return ".".join(path)
    return ""


def _shorten_latest_round(context: Dict[str, Any]) -> bool:
    """Shorten the latest earlier round once, keeping what the next round must answer and what the checks read:
    each voter's vote, confidence, flags, claim, objection, change condition and conditions. True only the first
    time, so the fitting loop always ends."""
    rounds = _at(context, ("deliberation", "previous_rounds"))
    if not isinstance(rounds, list) or not rounds or not isinstance(rounds[-1], dict):
        return False
    changed = False
    for assessment in (rounds[-1].get("assessments") or {}).values():
        if not isinstance(assessment, dict) or assessment.get("shortened_to_fit"):
            continue
        for key in ("evidence_audit", "peer_responses", "unresolved_disagreements"):
            assessment.pop(key, None)
        argument = assessment.get("argument")
        if isinstance(argument, dict):
            argument.pop("evidence", None)
            argument.pop("assumptions", None)
        reasoning = assessment.get("reasoning")
        if isinstance(reasoning, str) and len(reasoning) > LATEST_REASONING_CHARS:
            assessment["reasoning"] = reasoning[:LATEST_REASONING_CHARS].rstrip() + " [shortened to fit]"
        assessment["shortened_to_fit"] = True
        assessment["excerpted"] = True
        changed = True
    return changed


def _drop_earlier_lookup(context: Dict[str, Any]) -> bool:
    """Drop the oldest extra round's looked-up passages while a later round's remain."""
    answers = context.get("lookup_answers")
    if isinstance(answers, list) and len(answers) > 1:
        answers.pop(0)
        return True
    return False


def _drop_earlier_owner_questions(context: Dict[str, Any]) -> bool:
    """Drop the question lists of all but the latest owner answer. True only if one was dropped."""
    answers = context.get("owner_answers")
    changed = False
    for entry in answers[:-1] if isinstance(answers, list) else []:
        if isinstance(entry, dict) and "questions" in entry:
            del entry["questions"]
            changed = True
    return changed


def _shorten_earlier_owner_answers(context: Dict[str, Any]) -> bool:
    """Shorten each owner answer but the latest once. A quote must match the text the voter saw, and
    evidence_passages follows the context. True only if something changed, so the fitting loop always ends."""
    answers = context.get("owner_answers")
    changed = False
    for entry in answers[:-1] if isinstance(answers, list) else []:
        text = entry.get("text") if isinstance(entry, dict) else None
        if isinstance(text, str) and len(text) > OWNER_ANSWER_CHARS and not entry.get("shortened_to_fit"):
            entry["text"] = text[:OWNER_ANSWER_CHARS].rstrip() + " [shortened to fit]"
            entry["shortened_to_fit"] = True
            changed = True
    return changed


def _shorten_latest_lookup(context: Dict[str, Any]) -> bool:
    """Shorten each remaining looked-up passage once. A quote must match the shortened text the voter saw, and
    evidence_passages follows the context, so the quote check stays consistent. True only if something changed."""
    changed = False
    for entry in context.get("lookup_answers") or []:
        for passage in (entry.get("passages") or []) if isinstance(entry, dict) else []:
            text = passage.get("text") if isinstance(passage, dict) else None
            if isinstance(text, str) and len(text) > LOOKUP_PASSAGE_CHARS and not passage.get("shortened_to_fit"):
                passage["text"] = text[:LOOKUP_PASSAGE_CHARS].rstrip() + " [shortened to fit]"
                passage["shortened_to_fit"] = True
                changed = True
    return changed


def _resummarize_memory(context: Dict[str, Any]) -> None:
    """Rebuild the earlier votes' summary from the votes still in the prompt (proposal 65, owner 13 Dec 2026: "Don't
    ask me unless it's very major"). The summary ("RELEVANT MEMORY CONTEXT") kept naming votes whose passages had been
    trimmed out, so a voter cited one and was refused "source not supplied" (night votes 076b23d9c4d2, 745bca848105)."""
    memory = context.get("memory_context")
    if not isinstance(memory, dict) or not isinstance(memory.get("items"), list) or "summary" not in memory:
        return
    from core.memory.retrieval import summarize_context  # imported here to keep core.prompting free of import cycles
    record = memory.get("track_record") if isinstance(memory.get("track_record"), dict) else None
    memory["summary"] = summarize_context(memory["items"], record)
    memory["prior_decisions_used"] = len(memory["items"])


def _count_news_left(context: Dict[str, Any]) -> None:
    """The news packet's count follows the items still in it (30 Dec review): it said 12 after some were dropped."""
    news = _at(context, ("bellator_context_packet", "rss_intelligence"))
    if isinstance(news, dict) and "item_count" in news and isinstance(news.get("items"), list):
        news["item_count"] = len(news["items"])


def fit_prompt(render: Callable[[Dict[str, Any]], str], context: Dict[str, Any], max_output_tokens: int,
               system_prompt_chars: int = 0) -> Tuple[str, List[str]]:
    """Render the prompt, trimming `context` in place until it fits. Returns the prompt and what was trimmed."""
    budget = char_budget(max_output_tokens, system_prompt_chars)
    prompt = render(context)
    trimmed: List[str] = []
    brief_made_room = False  # the brief is shortened once before news goes, not again for each item
    while len(prompt) > budget:
        dropped = _drop_diagnostics(context)
        if dropped:
            trimmed.append(dropped)
            prompt = render(context)
            continue
        for path, end, keep in DROPPABLE:
            items = _at(context, path)
            if isinstance(items, list) and len(items) > keep:
                if path == NEWS_ITEMS and not brief_made_room:
                    brief_made_room = True
                    if _shorten_brief(context):
                        trimmed.append(".".join(BRIEF))
                        break
                items.pop(end)
                trimmed.append(".".join(path))
                if path == ("memory_context", "items"):
                    _resummarize_memory(context)
                _count_news_left(context)
                break
        else:
            if _shorten_brief(context):
                trimmed.append(".".join(BRIEF))
            elif _drop_earlier_lookup(context):
                trimmed.append(EARLIER_LOOKUP)
            elif _drop_earlier_owner_questions(context):
                trimmed.append(EARLIER_OWNER_QUESTIONS)
            elif _shorten_earlier_owner_answers(context):
                trimmed.append(EARLIER_OWNER_ANSWERS)
            elif _shorten_latest_round(context):
                trimmed.append(LATEST_ROUND)
            elif _shorten_latest_lookup(context):
                trimmed.append(LATEST_LOOKUP)
            else:
                break  # nothing left to trim; the server will say so
        prompt = render(context)
    return prompt, trimmed


__all__ = ["CONTEXT_TOKENS", "char_budget", "fit_prompt"]
