"""10.49.4: the fault found in the night vote of 28 Dec 2026 and the evening review of that day. Every example is made
up; no model is called and no window opens. The window's own answer box is tested in test_gui_owner_questions.py."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from config.runtime import RuntimeConfig
from core.llm import online
from core.models import FinalVerdict
from core.prompting import fit
from core.prompting.assembler import IN_EVIDENCE_PASSAGES, assemble_monolith_prompt
from core.voting import orchestrator as orchestrator_module
from core.voting.decision_points import _full
from core.voting.engine import ConsensusEngine
from core.voting.evidence import audit_evidence, supplied_passages
from core.voting.orchestrator import VotingOrchestrator, peer_passages_to_show
from core.voting.parser import list_items, parse_vote
from core.voting.rules import ConsensusRules
from integrations.msty import runtime as runtime_module
from tests.argument_fixture import argument_fields
from tests.test_noos_multi_threshold_bindings import points
from tests.test_owner_go_ahead_10_29_0 import EARLIER, PASSAGE, QUOTE, _PeerCitingRuntime


# ---- a limit written as a maths code ----------------------------------------------------------------------------

@pytest.mark.parametrize("written, shown", [
    (r"Lead time must be $\le$ 5 days", "Lead time must be ≤ 5 days"),
    (r"Lead time must be \leq 5 days", "Lead time must be ≤ 5 days"),
    (r"Lead time $\ge 5$ days", "Lead time ≥ 5 days"),
    (r"Keep $x \geq 5\%$ free", "Keep x ≥ 5% free"),
    (r"Error \lt 2 and gain $\gt$ 3", "Error < 2 and gain > 3"),
    (r"About $\approx$ 5 units of 2 $\times$ 3", "About ≈ 5 units of 2 × 3"),
    (r"Budget $\le$ $500", "Budget ≤ $500"),
    (r"Pay $5 when the delay is $\le$ 2 days", "Pay $5 when the delay is ≤ 2 days"),
    ("Spend $5 to $10", "Spend $5 to $10"),
    (r"Save it in C:\legal\gears", r"Save it in C:\legal\gears"),
])
def test_maths_codes_read_as_signs_and_money_stays(written, shown):
    assert _full(written) == shown


def test_opposite_limits_in_maths_code_are_for_the_owner():
    low, high = r"Supplier lead time must be $\le$ 5 days", r"Supplier lead time must be $\ge$ 5 days"
    answer = points(low, low, high)
    assert not answer["settled"] and "Voters differ" in answer["decide"][0]
    assert "\\" not in answer["decide"][0] and "≤ 5" in answer["decide"][0] and "≥ 5" in answer["decide"][0]


def test_a_maths_code_agrees_with_the_same_limit_in_words():
    code, words = r"Supplier lead time must be $\le$ 5 days", "Supplier lead time must be at most 5 days"
    answer = points(code, words, code)
    assert len(answer["settled"]) == 1 and not answer["decide"]


# ---- review 1: a minus sign at the start of a condition ---------------------------------------------------------

@pytest.mark.parametrize("written, kept", [
    ("-5 C max", "-5 C max"), ("-$5", "-$5"), ("-.5%", "-.5%"), ("- 5 days", "5 days"), ("-test", "test"),
    ("- Backup first", "Backup first"), ("--- x", "x"), ("- -5 C", "-5 C"), ('-"Pilot" first', '"Pilot" first'),
])
def test_a_minus_sign_stays_and_a_bullet_goes(written, kept):
    assert list_items(f"{written};") == [kept]
    assert list_items(json.dumps([written])) == [kept]


def test_a_dash_alone_is_no_item():
    assert list_items("-") == list_items('["-", " - "]') == []


def test_minus_five_and_five_are_not_settled():
    conditions = [list_items(f"{text} maximum chamber temperature;")[0] for text in ("-5 C", "5 C", "-5 C")]
    assert not points(*conditions)["settled"]


# ---- review 4: "RISKS: none" ------------------------------------------------------------------------------------

def _answer(risks, review="false"):
    text = (f"VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.8\nCRITICAL_RISK: {review}\nRATIONALE: The reasoning\n"
            f"RISKS: {risks}\nCONDITIONS: none" + argument_fields("Fine"))
    return text.replace("REVIEW_REQUIRED: false", f"REVIEW_REQUIRED: {review}")


@pytest.mark.parametrize("written, risks", [
    ("none", []), ('["none"]', []), ("N/A.", []), ("none identified for the pilot", ["none identified for the pilot"]),
    ("A late delivery; none", ["A late delivery"]),
])
def test_none_is_no_risk(written, risks):
    assert parse_vote(_answer(written), DEFAULT_NODES[AETERNUM], 1.0, "made-up").risks == risks


def test_a_review_request_without_a_reason_shows_the_reasoning():
    votes = {key: parse_vote(_answer("none", "true"), DEFAULT_NODES[key], 1.0, "made-up") for key in DEFAULT_NODES
             if key in (RATIONALIS, AETERNUM, BELLATOR)}
    for key, vote in votes.items():
        vote.node_key = key
    result = ConsensusEngine(ConsensusRules(), "military").calculate_result("Paint the shed?", votes, "s1")
    assert result.verdict != FinalVerdict.APPROVE and "The reasoning" in result.reason and ": none" not in result.reason


# ---- review 3: what a cut-off online answer costs ---------------------------------------------------------------

@pytest.fixture
def online_voter(monkeypatch):
    monkeypatch.setattr(runtime_module, "log_event", lambda *a, **kw: None)
    monkeypatch.delenv("CONSENSUS_ONLINE_TOKEN_BUDGET", raising=False)
    runtime = runtime_module.MstyRuntime(RuntimeConfig(base_model="base"))
    session = runtime.session_registry.get_or_create(BELLATOR)
    prompts = []

    def ask(problem, route="deepseek:made-up"):
        def complete(route, system, prompt, **kwargs):
            prompts.append(len(system.encode()) + len(prompt.encode()) + online.MIN_OUTPUT_TOKENS)
            raise online.OnlineModelError(f"{route.label} {problem}")

        monkeypatch.setattr(online, "complete", complete)
        with pytest.raises(online.OnlineModelError) as error:
            runtime._generate_online_response(
                online.parse_route(BELLATOR, route), session, "Prompt",
                {"session_id": "v", "require_real_model": True, "system_prompt": "S", "max_output_tokens": 50}, "base")
        return prompts, runtime._online_tokens.get("v", 0), str(error.value)

    return ask


CUT = "did not finish its answer (length)."


def test_each_cut_off_answer_counts_in_full(online_voter):
    prompts, spent, _ = online_voter(CUT)
    assert len(prompts) == 2 and spent == sum(prompts)


def test_a_second_request_that_no_longer_fits_is_not_sent(online_voter, monkeypatch):
    monkeypatch.setenv("CONSENSUS_ONLINE_TOKEN_BUDGET", str(online.MIN_OUTPUT_TOKENS * 2))
    prompts, spent, error = online_voter(CUT)
    assert len(prompts) == 1 and spent == prompts[0] and "exceeds the remaining" in error


def test_a_lost_connection_costs_nothing(online_voter):
    prompts, spent, _ = online_voter("could not be reached.")
    assert len(prompts) == 1 and spent == 0


def test_a_subscription_route_is_charged_once_per_call(online_voter):
    prompts, spent, _ = online_voter(CUT, "codex-cli:default")
    assert len(prompts) == 2 and spent == sum(prompts)


# ---- a passage another voter cited can be read, not only cited --------------------------------------------------

NEWS = {"source": "https://news.example.test/a", "text": "The port opens on Monday.", "kind": "reference",
        "published_at": "2026-12-20T00:00:00+00:00", "max_age_days": 14.0}


class _Voters(_PeerCitingRuntime):
    def __init__(self):
        super().__init__()
        self.prompts = {}

    def send_to_agent(self, agent_id, prompt, context):
        self.prompts[context["deliberation"]["round"], agent_id] = (prompt, context)
        return super().send_to_agent(agent_id, prompt, context)


def _vote(monkeypatch, trim):
    events = []

    def fitted(render, context, max_output_tokens, system_prompt_chars=0):
        if context["model"] == DEFAULT_NODES[BELLATOR].model:
            trim(context)
        return render(context), []

    monkeypatch.setattr(orchestrator_module, "fit_prompt", fitted)
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, payload, **k: events.append((name, payload)))
    runtime = _Voters()
    orchestrator = VotingOrchestrator(DEFAULT_NODES, runtime)
    orchestrator.cast_votes("Should the team label the drawer of spare cables?", "s", "military", include_enrichment=False,
                            memory_context={"prior_decisions_used": 1, "summary": "One earlier vote.",
                                            "items": [{"session_id": "abc123def456", "source": EARLIER, "text": PASSAGE}]})
    assert orchestrator.complete
    return runtime.prompts, [payload for name, payload in events if name == "peer_sources_kept"]


def _no_earlier_votes(context):
    context["memory_context"]["items"] = []


def test_the_peers_passage_is_in_the_next_rounds_prompt_once(monkeypatch):
    prompts, kept = _vote(monkeypatch, _no_earlier_votes)
    assert PASSAGE not in prompts[1, BELLATOR][0]  # nobody sees what a peer cites in the round still going on
    assert "peer_cited_passages" not in prompts[1, BELLATOR][0]
    assert prompts[2, BELLATOR][0].count(PASSAGE) == 1
    assert [item["readable"] for item in kept if item["agent_id"] == BELLATOR and item["round"] == 2] == [[EARLIER]]


def test_a_voter_that_has_the_passage_gets_no_second_copy(monkeypatch):
    prompts, kept = _vote(monkeypatch, _no_earlier_votes)
    assert prompts[2, AETERNUM][0].count(PASSAGE) == 1
    assert not [item for item in kept if item["agent_id"] == AETERNUM]


def test_a_dropped_passage_stays_citable(monkeypatch):
    def drop_both(context):
        _no_earlier_votes(context)
        context["peer_cited_passages"] = []

    prompts, kept = _vote(monkeypatch, drop_both)  # the vote completes, so BELLATOR's right quote was accepted
    assert PASSAGE not in prompts[2, BELLATOR][0]
    assert [item["readable"] for item in kept if item["agent_id"] == BELLATOR and item["round"] == 2] == [[]]


def test_dates_come_along_and_a_cut_copy_of_a_known_text_does_not():
    own = {"owner_answers": [{"source": "owner_answer_1", "text": "Use the grey drawer under the desk."}]}
    cut = {"source": "owner_answer_1", "text": "Use the grey [shortened to fit]", "kind": "reference"}
    shown = peer_passages_to_show({NEWS["source"]: [NEWS], "owner_answer_1": [cut], "name-only": []}, "Q", own)
    assert shown == [NEWS] and shown[0] is not NEWS
    context = {**own, "peer_cited_passages": shown}
    context["evidence_passages"] = supplied_passages("Q", context)
    assert NEWS in context["evidence_passages"]
    [audit] = audit_evidence({"evidence": [{"source": NEWS["source"]}]}, context)
    assert audit["anchor"] == "missing_quote" and audit["freshness"] != "not_required"


def test_the_prompt_prints_the_text_only_with_the_passages():
    context = {"peer_cited_passages": [dict(NEWS)], "deliberation": {}}
    context["evidence_passages"] = supplied_passages("Q", context)
    prompt = assemble_monolith_prompt(DEFAULT_NODES[BELLATOR], "Q", context)
    assert prompt.count(NEWS["text"]) == 1 and IN_EVIDENCE_PASSAGES in prompt


def test_a_prompt_that_is_too_long_drops_them_after_the_earlier_votes_and_before_a_round():
    limit = fit.char_budget(1600)
    context = {"memory_context": {"items": [{"text": "m" * limit}]}, "peer_cited_passages": [{"text": "p" * limit}],
               "deliberation": {"previous_rounds": [{"round": 1}, {"round": 2}]}}
    prompt, trimmed = fit.fit_prompt(json.dumps, context, 1600)
    assert trimmed == ["memory_context.items", "peer_cited_passages"] and len(prompt) <= limit
    assert len(context["deliberation"]["previous_rounds"]) == 2


def test_with_an_online_voter_no_earlier_vote_reaches_a_prompt(monkeypatch):
    seen = []

    class Runtime(_PeerCitingRuntime):
        def send_to_agent(self, agent_id, prompt, context):
            seen.append(prompt)
            return super().send_to_agent(agent_id, prompt, context).replace(EARLIER, "proposal").replace(QUOTE, "Label the")

    monkeypatch.setattr(online, "routes_for", lambda agent: [SimpleNamespace()])
    monkeypatch.setattr(online, "share_personal_context", lambda: False)
    monkeypatch.setattr(orchestrator_module, "log_event", lambda *a, **k: None)
    VotingOrchestrator(DEFAULT_NODES, Runtime()).cast_votes(
        "Label the drawer?", "s", "military", include_enrichment=False,
        memory_context={"items": [{"session_id": "abc123def456", "source": EARLIER, "text": PASSAGE}]})
    assert len(seen) == 9 and not any(EARLIER in prompt or PASSAGE in prompt for prompt in seen)
