from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict

from config.agents import AGENT_PROFILES
from config.names import AETERNUM, BELLATOR, LEGACY_ROLE_TO_AGENT_ID, RATIONALIS
from core.models import NodeIdentity


DEFAULT_NODES: Dict[str, NodeIdentity] = {
    BELLATOR: NodeIdentity(
        role="Growth",
        codename=BELLATOR,
        core_name="Growth Core",
        monolith_name=BELLATOR,
        symbol="B",
        model=AGENT_PROFILES[BELLATOR].model_preference,
        temperature=0.6,
        # Room to finish a full answer: 900 tokens cut BELLATOR off in the 9.23.0 test vote (owner, 28 Nov 2026).
        max_output_tokens=1600,
        top_p=0.95,
        top_k=60,
        min_p=0.02,
        mission="growth, opportunity, momentum, decisive action, the risks worth taking, and threats in the field",
        prompt=(
            AGENT_PROFILES[BELLATOR].system_prompt
        ),
    ),
    AETERNUM: NodeIdentity(
        role="Finance",
        codename=AETERNUM,
        core_name="Finance Core",
        monolith_name=AETERNUM,
        symbol="A",
        model=AGENT_PROFILES[AETERNUM].model_preference,
        temperature=0.3,
        max_output_tokens=1800,
        top_p=0.9,
        min_p=0.05,
        repeat_penalty=1.05,
        mission="long-horizon value, compounding costs and returns, opportunity cost, durability, historical precedent",
        prompt=(
            AGENT_PROFILES[AETERNUM].system_prompt
        ),
    ),
    RATIONALIS: NodeIdentity(
        role="Logic",
        codename=RATIONALIS,
        core_name="Logic Core",
        monolith_name=RATIONALIS,
        symbol="R",
        model=AGENT_PROFILES[RATIONALIS].model_preference,
        temperature=0.2,
        max_output_tokens=1600,
        top_p=0.8,
        top_k=20,
        min_p=0.05,
        mission="strategy, planning, sequencing, contingencies, contradictions, hidden assumptions, risks and security exposure",
        prompt=(
            AGENT_PROFILES[RATIONALIS].system_prompt
        ),
    ),
}


def apply_node_overrides(
    nodes: Dict[str, NodeIdentity],
    overrides: Dict[str, Dict[str, Any]],
) -> Dict[str, NodeIdentity]:
    configured = dict(nodes)
    allowed = {
        "role",
        "codename",
        "core_name",
        "monolith_name",
        "symbol",
        "model",
        "temperature",
        "max_output_tokens",
        "top_p",
        "top_k",
        "min_p",
        "repeat_penalty",
        "mission",
        "prompt",
    }

    for key, patch in overrides.items():
        normalized_key = LEGACY_ROLE_TO_AGENT_ID.get(key.upper(), key.upper())
        if normalized_key not in configured:
            continue
        clean_patch = {
            field_name: value
            for field_name, value in patch.items()
            if field_name in allowed
        }
        configured[normalized_key] = replace(configured[normalized_key], **clean_patch)
    return configured


def _has_model(patch: Any) -> bool:
    return isinstance(patch, dict) and isinstance(patch.get("model"), str) and bool(patch["model"].strip())


def voter_model(config: Any, agent_id: str, default: str = "") -> str:
    """A voter's effective model, one rule for the vote and every check (proposal 55 of the 9 Dec review, owner
    13 Dec 2026: "Don't ask me unless it's very major"): its node setting's model, else its `agent_model_overrides`
    entry, else `default`. Before, the vote read the first and the model, memory and phone voter checks the second,
    so after a hand edit the checks could measure a model that never voted. The settings commands keep both equal."""
    node_overrides = getattr(config, "node_overrides", None) or {}
    for key, patch in node_overrides.items() if isinstance(node_overrides, dict) else []:
        if LEGACY_ROLE_TO_AGENT_ID.get(str(key).upper(), str(key).upper()) == agent_id and _has_model(patch):
            return patch["model"]
    overrides = getattr(config, "agent_model_overrides", None) or {}
    model = overrides.get(agent_id) if isinstance(overrides, dict) else None
    return model if isinstance(model, str) and model.strip() else default


def configured_nodes(config: Any, nodes: Dict[str, NodeIdentity] | None = None) -> Dict[str, NodeIdentity]:
    """The nodes with the config's node settings applied and each voter's model chosen by voter_model."""
    node_overrides = getattr(config, "node_overrides", None)
    configured = apply_node_overrides(DEFAULT_NODES if nodes is None else nodes,
                                      node_overrides if isinstance(node_overrides, dict) else {})
    return {key: replace(node, model=voter_model(config, key, node.model)) for key, node in configured.items()}
