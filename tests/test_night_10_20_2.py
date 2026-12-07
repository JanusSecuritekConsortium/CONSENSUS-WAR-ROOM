"""10.20.2: the five minor fixes of the daily review of 7 Dec 2026. Example data only; no model is called and no
window opens.
"""
from __future__ import annotations

import httpx
import pytest

from config.names import AETERNUM, BELLATOR, RATIONALIS
from config.nodes import DEFAULT_NODES
from core.models import NOT_ASKED, FinalVerdict, TribunalResult, Vote, VoteValue
from core.voting.decision_points import _numbers, decision_points


def _approve(*conditions_by_voter):
    votes = {key: Vote(key, DEFAULT_NODES[key].role, VoteValue.APPROVE, .9, "Reasoned", conditions=list(items))
             for key, items in zip((RATIONALIS, AETERNUM, BELLATOR), conditions_by_voter)}
    return TribunalResult("Should the shop keep its audit log?", FinalVerdict.APPROVE, .9, "Approved.", votes, {},
                          True, [], "s1", "military")


# ---- 1: a double negation is not the same as one ----------------------------------------------------------------

def test_do_not_disable_and_disable_differ():
    points = decision_points(_approve(["Do not disable audit logging"], ["Disable audit logging"], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")


def test_never_disable_and_do_not_disable_stay_settled():
    points = decision_points(_approve(["Never disable audit logging"], ["Do not disable audit logging"],
                                      ["Never disable audit logging"]))
    assert len(points["settled"]) == 1 and not points["decide"]


def test_non_binding_and_binding_differ():
    points = decision_points(_approve(["Sign a non-binding contract with the supplier"],
                                      ["Sign a binding contract with the supplier"], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")


# ---- 2: a repeated number counts each time ---------------------------------------------------------------------

def test_repeated_numbers_keep_swapped_thresholds_apart():
    first = "Retry 2 times, pause 5 seconds, cool down 2 seconds"
    second = "Retry 2 times, pause 2 seconds, cool down 5 seconds"
    assert _numbers(first) == ("2", "5", "2") and _numbers(second) == ("2", "2", "5")
    points = decision_points(_approve([first], [second], []))
    assert not points["settled"] and points["decide"][0].startswith("Voters differ:")
    same = decision_points(_approve([first], [first], [first]))
    assert same["settled"] and not same["decide"]


# ---- 3: a time-out on the retry without temperature is the unreachable kind ------------------------------------

@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), httpx.ConnectError("gone")])
def test_retry_without_temperature_times_out_as_unreachable(monkeypatch, error):
    from core.llm import online
    monkeypatch.setenv("CONSENSUS_ONLINE_ENV_FILE", "")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-real-key")
    route = online.parse_route(BELLATOR, "openai:gpt-5")
    calls = []

    def post(url, headers, body, timeout):
        calls.append("temperature" in body)
        if "temperature" in body:
            return httpx.Response(400, json={"error": {"message": "Unsupported value: 'temperature'"}},
                                  request=httpx.Request("POST", url))
        raise error

    with pytest.raises(online.OnlineUnreachable):
        online._call(route, "", "x", 0.2, 900, 5, post)
    assert calls == [True, False]


# ---- 4: a broken answer body on the phone is a lost connection -------------------------------------------------

def test_phone_page_treats_a_broken_body_as_no_connection():
    from integrations.phone.page import PAGE
    assert "try { data = await response.json(); } catch (error) {" in PAGE
    assert "if (response.ok) return {ok: false, status: 0, data: {detail: 'No connection to the PC." in PAGE


# ---- 5: "not asked" voters are not shown as voting -------------------------------------------------------------

def test_not_asked_voter_has_no_model_in_the_summary_and_on_the_phone():
    from integrations.mcp import tribunal_job
    from integrations.phone import server
    result = {"verdict": "NO_CONSENSUS", "votes": {
        RATIONALIS: {"vote": "APPROVE", "confidence": .8, "model": "unsloth/Qwen3.8-27B", "validation_errors": []},
        BELLATOR: {"vote": "ABSTAIN", "confidence": 0.0, "model": "unsloth/Mistral-Small-3.2-24B",
                   "validation_errors": [NOT_ASKED]}}}
    votes = tribunal_job.summary(result)["votes"]
    assert votes[BELLATOR].get("not_asked") is True and "model" not in votes[BELLATOR]
    assert votes[RATIONALIS]["model"] == "unsloth/Qwen3.8-27B" and "not_asked" not in votes[RATIONALIS]
    view = server._view({"ticket": "t1", "status": "finished", "query": "q", "result": {"verdict": "NO_CONSENSUS",
                                                                                       "votes": votes}})
    voters = {item["agent"]: item for item in view["result"]["voters"]}
    assert voters[BELLATOR]["not_asked"] is True and voters[BELLATOR]["model"] == ""
    assert "not_asked" not in voters[RATIONALIS]
    from integrations.phone.page import PAGE
    assert "voter.not_asked ? voter.agent + ': not asked'" in PAGE
