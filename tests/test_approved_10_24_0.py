"""10.24.0: review proposals 56, 53, 52, 49, 58 and 54, approved by the owner on 11 Dec 2026 ("The first six").
Example data only; no model is called and no window opens.
"""
from __future__ import annotations

import json

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.voting import orchestrator as orchestrator_module
from core.voting.orchestrator import VotingOrchestrator, carry_earlier_sources, supplied_by_source

EARLIER = "decision:abc123def456"
PASSAGE = ("Earlier vote: Should the team label the spare cables? Verdict: APPROVE. Labelling is cheap, quick and "
           "easy to undo.")
QUOTE = "Labelling is cheap, quick and easy to undo"


# ---- 56: a source given in an earlier round stays citable after a trimmed prompt ----------------------------------

class _CitingRuntime:
    """Real-model voters (no mock backend), all approving; RATIONALIS cites the earlier vote in every round."""

    def __init__(self, quote=QUOTE):
        self.config = type("Config", (), {"backend": "msty"})()
        self.quote = quote
        self.prompts = []

    def send_to_agent(self, agent_id, prompt, context):
        self.prompts.append((context["deliberation"]["round"], agent_id, prompt))
        evidence = [{"source": "proposal", "detail": "The proposal states the plan."}]
        if agent_id == RATIONALIS:
            evidence.append({"source": EARLIER, "detail": "An earlier vote approved the same kind of plan.",
                             "quote": self.quote})
        argument = {"claim": f"{agent_id} approves.", "evidence": evidence, "assumptions": ["The plan is as stated."],
                    "strongest_objection": "It costs a little time.", "change_condition": "A real cost appears."}
        rounds = context["deliberation"]["previous_rounds"]
        peers = []
        if rounds:
            latest = rounds[-1]
            peers = [{"peer": peer, "round": latest["round"], "claim": item["argument"]["claim"],
                      "stance": "support", "reason": "We agree."}
                     for peer, item in latest["assessments"].items() if peer != agent_id]
        return ("VOTE: APPROVE\nCONFIDENCE: 0.9\nEVIDENCE_QUALITY: 0.7\nCRITICAL_RISK: false\n"
                "RATIONALE: Cheap and reversible.\nRISKS: none\nCONDITIONS: none\n"
                f"ARGUMENT: {json.dumps(argument)}\nPEER_RESPONSES: {json.dumps(peers)}\n"
                "REVIEW_REQUIRED: false\nREVIEW_REASON: \nVOTE_CHANGE_REASON: \nUNRESOLVED_DISAGREEMENTS: []\n")


def _trim_from_round_two(render, context, max_output_tokens, system_prompt_chars=0):
    """As the night votes of 10 and 11 Dec: from round 2 on the earlier votes no longer fit."""
    if context["deliberation"]["round"] >= 2:
        context["memory_context"]["items"] = []
        return render(context), ["memory_context.items"]
    return render(context), []


def _vote(monkeypatch, runtime):
    events = []
    monkeypatch.setattr(orchestrator_module, "fit_prompt", _trim_from_round_two)
    monkeypatch.setattr(orchestrator_module, "log_event", lambda name, payload, **k: events.append((name, payload)))
    memory = {"prior_decisions_used": 1, "summary": "One earlier vote.",
              "items": [{"session_id": "abc123def456", "source": EARLIER, "text": PASSAGE}]}
    orchestrator = VotingOrchestrator(DEFAULT_NODES, runtime)
    votes = orchestrator.cast_votes("Should the team label the drawer of spare cables?", "s56", "military",
                                    memory_context=memory, include_enrichment=False)
    return orchestrator, votes, events


def test_56_a_voter_may_cite_an_earlier_vote_its_trimmed_prompt_left_out(monkeypatch):
    runtime = _CitingRuntime()
    orchestrator, votes, events = _vote(monkeypatch, runtime)
    assert orchestrator.complete
    assert not any(vote.validation_errors for vote in votes.values())
    assert sorted({number for number, _, _ in runtime.prompts}) == [1, 2, 3]
    kept = [payload for name, payload in events if name == "earlier_sources_kept"]
    assert kept and all(item["sources"] == [EARLIER] for item in kept)
    # Since 10.49.4 the others get to read the passage again from round 2 on, because RATIONALIS cited it.
    assert {item["agent_id"] for item in kept} == {RATIONALIS}
    from_peers = [payload for name, payload in events if name == "peer_sources_kept"]
    assert {(item["agent_id"], *item["readable"]) for item in from_peers} == {(AETERNUM, EARLIER), (BELLATOR, EARLIER)}
    late = [prompt for number, agent, prompt in runtime.prompts if number >= 2 and agent == RATIONALIS]
    assert late and all(PASSAGE not in prompt for prompt in late)  # still left out of the prompt itself


def test_56_without_the_fix_the_vote_stops_after_round_one(monkeypatch):
    monkeypatch.setattr(orchestrator_module, "carry_earlier_sources", lambda context, earlier: [])
    orchestrator, votes, _ = _vote(monkeypatch, _CitingRuntime())
    assert not orchestrator.complete
    assert any("argument evidence source not supplied" in vote.validation_errors for vote in votes.values())


def test_56_a_wrong_quote_of_an_earlier_source_is_still_refused(monkeypatch):
    orchestrator, votes, _ = _vote(monkeypatch, _CitingRuntime(quote="Labelling the cables was rejected as costly"))
    assert not orchestrator.complete
    assert votes[RATIONALIS].validation_errors


def test_56_only_the_voters_own_earlier_sources_are_kept():
    context = {"evidence_passages": [{"source": "proposal", "text": "P", "kind": "assertion"}]}
    context["evidence_source_ids"] = ["proposal"]
    earlier = {EARLIER: [{"source": EARLIER, "text": PASSAGE, "kind": "reference"}], "https://example.test/x": []}
    assert carry_earlier_sources(context, earlier) == [EARLIER, "https://example.test/x"]
    assert {EARLIER, "https://example.test/x"} <= set(context["evidence_source_ids"])
    assert context["earlier_round_sources"] == [{"source": "https://example.test/x"}]
    assert any(record["source"] == EARLIER and record["text"] == PASSAGE for record in context["evidence_passages"])
    assert carry_earlier_sources(context, {}) == []


def test_56_a_source_still_in_the_prompt_is_not_added_twice():
    record = {"source": EARLIER, "text": PASSAGE, "kind": "reference"}
    context = {"evidence_passages": [record], "evidence_source_ids": ["proposal", EARLIER]}
    assert carry_earlier_sources(context, {EARLIER: [dict(record)]}) == []
    assert context["evidence_passages"] == [record]
    assert supplied_by_source(context) == {EARLIER: [record]}


def test_56_a_passage_shortened_since_keeps_the_fuller_text_the_voter_saw():
    full = {"source": "owner_answer_1", "text": "The cables are in the grey drawer under the desk.", "kind": "reference"}
    short = {"source": "owner_answer_1", "text": "The cables are in [shortened to fit]", "kind": "reference"}
    context = {"evidence_passages": [short], "evidence_source_ids": ["proposal", "owner_answer_1"]}
    assert carry_earlier_sources(context, {"owner_answer_1": [full]}) == []  # still in the prompt, so not "kept"
    assert full in context["evidence_passages"] and short in context["evidence_passages"]


# ---- 53: a decimal comma ---------------------------------------------------------------------------------------------

def test_53_a_decimal_comma_is_read_as_its_value():
    from core.voting.parser import parse_unit_float
    assert parse_unit_float("0,85") == 0.85
    assert parse_unit_float("0,85 (high)") == 0.85
    assert parse_unit_float("85,5%") == 0.855
    assert parse_unit_float("1,0") == 1.0
    assert parse_unit_float("0.85") == 0.85 and parse_unit_float("0.9, high") == 0.9  # a comma after a number is fine


def test_53_other_numbers_with_a_comma_are_refused():
    from core.voting.parser import parse_unit_float
    assert parse_unit_float("0,85 or 0,9") is None
    assert parse_unit_float("1,000.5") is None
    assert parse_unit_float("1,5") is None  # above 1, like 1.5


def test_53_a_vote_with_a_decimal_comma_keeps_its_confidence():
    from core.voting.parser import parse_vote
    runtime = _CitingRuntime()
    context = {"deliberation": {"phase": "assessment", "round": 1, "previous_rounds": []},
               "evidence_passages": [{"source": "proposal", "text": "P", "kind": "assertion"}]}
    raw = runtime.send_to_agent(BELLATOR, "", context).replace("CONFIDENCE: 0.9", "CONFIDENCE: 0,85")
    raw = raw.replace("EVIDENCE_QUALITY: 0.7", "EVIDENCE_QUALITY: 0,6")
    vote = parse_vote(raw, DEFAULT_NODES[BELLATOR], 1.0, "msty", context)
    assert vote.confidence == 0.85 and vote.evidence_quality == 0.6
    assert not any("confidence" in error or "evidence_quality" in error for error in vote.validation_errors)


# ---- 52: long answers from the owner ---------------------------------------------------------------------------------

def _answers(count=3, chars=4_000):
    return [{"source": f"owner_answer_{n}", "text": f"Answer {n}. " + "word " * (chars // 5), "after_round": 2 + n,
             "questions": [{"agent_id": RATIONALIS, "question": f"Question {n}?"}]} for n in range(1, count + 1)]


def test_52_earlier_answers_lose_their_questions_then_are_shortened_and_the_latest_stays_whole(monkeypatch):
    from core.prompting import fit
    context = {"owner_answers": _answers()}
    latest = dict(context["owner_answers"][-1])
    monkeypatch.setattr(fit, "char_budget", lambda *a: 6_000)
    _, trimmed = fit.fit_prompt(str, context, 900)
    assert trimmed[:2] == [fit.EARLIER_OWNER_QUESTIONS, fit.EARLIER_OWNER_ANSWERS]
    earlier = context["owner_answers"][:-1]
    assert all("questions" not in entry for entry in earlier)
    assert all(entry["shortened_to_fit"] and len(entry["text"]) <= fit.OWNER_ANSWER_CHARS + 20 for entry in earlier)
    assert context["owner_answers"][-1] == latest  # the latest answer and its questions are kept whole


def test_52_the_fitting_ends_when_nothing_more_can_be_cut(monkeypatch):
    from core.prompting import fit
    context = {"owner_answers": _answers(count=2)}
    monkeypatch.setattr(fit, "char_budget", lambda *a: 10)
    prompt, trimmed = fit.fit_prompt(str, context, 900)
    assert trimmed == [fit.EARLIER_OWNER_QUESTIONS, fit.EARLIER_OWNER_ANSWERS]
    assert len(context["owner_answers"][-1]["text"]) > 4_000 - 20


def test_52_the_saved_record_keeps_every_answer_whole(monkeypatch):
    from core.voting.rules import ConsensusRules
    from tests.test_traceable_arguments_and_review import _ScriptedRuntime
    answer = "The drawer is grey and holds about forty cables. " * 60
    monkeypatch.setattr(orchestrator_module, "owner_questions",
                        lambda votes: [{"agent_id": RATIONALIS, "question": "Which drawer?"}])
    orchestrator = VotingOrchestrator(DEFAULT_NODES, _ScriptedRuntime(agree_from=6))
    orchestrator.cast_votes("Buy a kettle", "s52", "military", include_enrichment=False,
                            consensus_check=ConsensusRules(consensus_reruns=2).consensus_reached, extra_rounds=2,
                            ask_owner=lambda questions: answer)
    assert len(orchestrator.owner_answers) == 2
    assert all(entry["text"] == " ".join(answer.split())[:4_000] for entry in orchestrator.owner_answers)


# ---- 49: an earlier vote is printed once, as a passage holding its whole summary ---------------------------------------

def test_49_an_earlier_votes_passage_holds_a_whole_summary():
    from core.memory.retrieval import DECISION_PASSAGE_CHARS, decision_passage
    summary = "The voters agreed that labelling is cheap. " * 15  # about 650 characters, like a real vote
    item = {"proposal": "Label the cables?", "verdict": "APPROVE", "summary": summary}
    assert DECISION_PASSAGE_CHARS == 1000
    assert decision_passage(item).endswith(summary.strip())


def test_49_the_prompt_shows_an_earlier_vote_only_as_its_passage():
    from core.prompting.assembler import IN_EVIDENCE_PASSAGES, _printed_once
    item = {"session_id": "abc", "source": "decision:abc", "verdict": "APPROVE", "proposal": "Label the cables?",
            "summary": "Cheap and easy to undo.", "text": "Earlier vote: Label the cables? Verdict: APPROVE. Cheap and easy to undo."}
    context = {"memory_context": {"items": [item]},
               "evidence_passages": [{"source": "decision:abc", "text": item["text"], "kind": "reference"}]}
    shown = _printed_once(context)["memory_context"]["items"][0]
    assert shown == {"session_id": "abc", "source": "decision:abc", "verdict": "APPROVE", "text": IN_EVIDENCE_PASSAGES}
    assert context["memory_context"]["items"][0] == item  # the context itself is unchanged


def test_49_an_earlier_vote_without_its_passage_is_shown_whole():
    from core.prompting.assembler import _printed_once
    item = {"session_id": "abc", "source": "decision:abc", "proposal": "Label?", "summary": "Cheap.", "text": "T"}
    context = {"memory_context": {"items": [item]}, "evidence_passages": []}
    assert _printed_once(context)["memory_context"]["items"][0] == item


# ---- 54: the start-up memory warning measures the voters ------------------------------------------------------------

def _measured(monkeypatch, overrides, routes=()):
    from config.runtime import RuntimeConfig
    from integrations.mcp import tribunal_job
    from integrations.msty import api
    gib = 2**30
    sizes = {"deepseek.gguf": 18 * gib, "yi.gguf": 20 * gib, "mixtral.gguf": 26 * gib, "hermes.gguf": 40 * gib}
    monkeypatch.setattr(api, "resolve_provider_base_url", lambda config: "http://router")
    monkeypatch.setattr(api, "model_file_sizes", lambda url: sizes)
    monkeypatch.setattr(api, "loaded_models", lambda url: ["yi.gguf"])
    monkeypatch.setattr("core.llm.online.routes_for", lambda agent: ["online"] if agent in routes else [])
    config = RuntimeConfig(agent_model_overrides=overrides, backups_same_maker_only=True)
    voters, _, _ = tribunal_job.voter_models(config=config)
    from tools import boot
    need = boot.BootProviderCheck.memory_need({"provider": {"base_url": "http://router"}}, None, config)
    return voters, need


VOTERS = {RATIONALIS: "deepseek.gguf", AETERNUM: "yi.gguf", BELLATOR: "mixtral.gguf"}


def test_54_arbiter_is_not_measured(monkeypatch):
    voters, need = _measured(monkeypatch, {**VOTERS, "ARBITER": "hermes.gguf"})
    assert "ARBITER" not in voters
    assert need["agent"] == BELLATOR and need["needed_mb"] < 40 * 1024  # not ARBITER's 40 GB example model
    assert need["resident_mb"] == 20 * 1024  # the voters' server unloads what it holds before each voter


def test_54_a_voter_on_an_online_model_is_not_measured(monkeypatch):
    voters, need = _measured(monkeypatch, VOTERS, routes=(BELLATOR,))
    assert BELLATOR not in voters and need["agent"] == AETERNUM


def test_54_no_local_voter_means_no_warning(monkeypatch):
    _, need = _measured(monkeypatch, VOTERS, routes=(BELLATOR, AETERNUM, RATIONALIS))
    assert need is None


def test_54_the_boot_and_the_phone_weigh_the_same_voter(monkeypatch):
    from integrations.mcp import tribunal_job
    voters, need = _measured(monkeypatch, {**VOTERS, "ARBITER": "hermes.gguf"})
    agent, size = tribunal_job.smallest_need(voters)
    assert need["agent"] == agent


# ---- 58: one memory of earlier votes for the desktop and the phone ---------------------------------------------------

def test_58_the_desktop_program_uses_the_repositorys_records(tmp_path):
    from core.paths import resolve_shared_root
    (tmp_path / "_ARBITER").mkdir()
    (tmp_path / "dist").mkdir()
    assert resolve_shared_root(tmp_path / "dist") == tmp_path
    assert resolve_shared_root(tmp_path) == tmp_path
    lonely = tmp_path / "elsewhere" / "dist"
    lonely.mkdir(parents=True)
    assert resolve_shared_root(lonely) == lonely  # no repository beside it: its own folder


def test_58_records_and_the_vote_lock_follow_one_rule(tmp_path):
    from core import paths, vote_lock
    (tmp_path / "_ARBITER").mkdir()
    assert vote_lock.shared_root(tmp_path / "dist") == paths.resolve_shared_root(tmp_path / "dist") == tmp_path
    assert paths.SHARED_ARBITER_DIR == paths.resolve_shared_root(paths.SYSTEM_ROOT) / "_ARBITER"


def test_58_history_session_memory_and_outcomes_sit_together():
    import os
    from core import paths
    from core.memory import outcomes
    store = paths.DECISION_STORE_DIR
    assert paths.HISTORY_PATH.parent == store and paths.SESSION_MEMORY_PATH.parent == store / "memory"
    assert outcomes.OUTCOMES_PATH.parent == paths.SESSION_MEMORY_PATH.parent
    # Test runs keep their own folder; without it the records are the shared folder's.
    assert store == (paths.Path(os.environ["CONSENSUS_TEST_DECISION_DIR"]) if os.environ.get("CONSENSUS_TEST_DECISION_DIR")
                     else paths.SHARED_ARBITER_DIR)


def test_58_settings_stay_beside_each_program():
    from core import paths
    assert paths.OPERATOR_CONFIG_PATH == paths.ARBITER_DIR / "genesis_config.json"
