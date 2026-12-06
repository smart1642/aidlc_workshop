"""Cedar P1~P5 (rqa_cdk/cedar.py, 09-retrieval-agent.md 10) on the cedarpy policy engine: the
allow / deny matrix of the acceptance check (depth=3 · top_k=11 · kb=compare refused, the roles
allowed) and validation against a schema of the shape the received 09 §12 example assumes.
The real AgentCore schema is checked at deploy (H-42)."""

from __future__ import annotations

import json
from typing import Any

import cedarpy
import pytest

from rqa_cdk import cedar

GW = "arn:aws:bedrock-agentcore:ap-northeast-2:111111111111:gateway/rqa-gw-test"
M2M = "m2m-ci-client"
TEXT = "\n".join(cedar.policies(GW, [M2M]).values())
USERS = {
    "user": {"rqa_role": "user"},
    "reviewer": {"rqa_role": "reviewer"},
    "admin": {"rqa_role": "admin"},
    "dev": {"rqa_role": "dev"},
    "m2m": {"client_id": M2M},
    "norole": {},
    "stranger": {"rqa_role": "guest"},
    "other_client": {"client_id": "someone-else"},
}
ENTITIES = [
    {"uid": {"type": "AgentCore::OAuthUser", "id": k}, "attrs": {}, "parents": [], "tags": v}
    for k, v in USERS.items()
] + [{"uid": {"type": "AgentCore::Gateway", "id": GW}, "attrs": {}, "parents": []}]


def _allowed(who: str, tool: str, args: dict[str, Any], gateway: str = GW) -> bool:
    full = next(a for a in cedar.tool_actions() if a.endswith("___" + tool))
    request = {
        "principal": 'AgentCore::OAuthUser::"' + who + '"',
        "action": 'AgentCore::Action::"' + full + '"',
        "resource": 'AgentCore::Gateway::"' + gateway + '"',
        "context": {"input": args},
    }
    result = cedarpy.is_authorized(request, TEXT, ENTITIES)
    assert result.diagnostics.errors == []
    return result.decision == cedarpy.Decision.Allow


def test_ten_actions_in_file_order() -> None:
    actions = cedar.tool_actions()
    assert len(actions) == 10
    assert actions[0] == "rqa-tools-search___search_clauses"
    assert "rqa-tools-graph___graph_neighbors" in actions


@pytest.mark.parametrize("who", ["user", "reviewer", "admin", "dev", "m2m"])
def test_p1_p2_every_role_and_the_machine_client_may_read(who: str) -> None:
    for tool, args in (
        ("search_clauses", {"query": "일탈", "top_k": 10}),
        ("get_clause", {"clause_ver_id": "MFDS/X/1@2024-01-01"}),
        ("graph_neighbors", {"node_id": "Clause:X@1", "depth": 2}),
        ("list_sources", {}),
    ):
        assert _allowed(who, tool, args), (who, tool)


@pytest.mark.parametrize("who", ["norole", "stranger", "other_client"])
def test_no_role_no_tools(who: str) -> None:
    assert not _allowed(who, "search_clauses", {"query": "일탈"})
    assert not _allowed(who, "describe_graph", {})


def test_other_gateway_is_not_covered() -> None:
    assert not _allowed("admin", "list_sources", {}, gateway=GW + "-other")


@pytest.mark.parametrize("who", ["user", "admin", "m2m"])
def test_p3_p4_limits_hold_for_everyone(who: str) -> None:
    assert not _allowed(who, "graph_neighbors", {"node_id": "Clause:X@1", "depth": 3})
    assert not _allowed(who, "search_clauses", {"query": "일탈", "top_k": 11})


@pytest.mark.parametrize(
    ("who", "allowed"),
    [("user", False), ("reviewer", False), ("admin", True), ("dev", True), ("m2m", True)],
)
def test_p5_compare_kb_only_for_dev_admin_and_machines(who: str, allowed: bool) -> None:
    assert _allowed(who, "search_clauses", {"query": "일탈", "kb": "compare"}) is allowed
    assert _allowed(who, "search_clauses", {"query": "일탈", "kb": "main"})


def test_without_machine_clients_there_is_no_p2() -> None:
    plain = cedar.policies(GW)
    assert sorted(plain) == ["P1", "P3", "P4", "P5"]
    assert "client_id" not in "\n".join(plain.values())


def _schema() -> dict[str, Any]:
    """AgentCore namespace as the received example uses it: OAuthUser with string tags, one
    action per tool whose context `input` has the tool's typed arguments."""
    long_, string = {"type": "Long"}, {"type": "String"}
    inputs: dict[str, dict[str, Any]] = {
        "graph_neighbors": {"node_id": string, "depth": long_},
        "search_clauses": {"query": string, "top_k": long_, "kb": string},
    }
    actions = {}
    for full in cedar.tool_actions():
        tool = full.split("___", 1)[1]
        attrs = {k: {**v, "required": False} for k, v in inputs.get(tool, {}).items()}
        actions[full] = {
            "appliesTo": {
                "principalTypes": ["OAuthUser"],
                "resourceTypes": ["Gateway"],
                "context": {
                    "type": "Record",
                    "attributes": {
                        "input": {"type": "Record", "attributes": attrs, "required": False}
                    },
                },
            }
        }
    return {
        "AgentCore": {
            "entityTypes": {
                "OAuthUser": {"shape": {"type": "Record", "attributes": {}}, "tags": string},
                "Gateway": {"shape": {"type": "Record", "attributes": {}}},
            },
            "actions": actions,
        }
    }


def test_policies_validate_against_the_schema() -> None:
    result = cedarpy.validate_policies(TEXT, json.dumps(_schema()))
    assert result.validation_passed, result.errors


def test_a_broken_policy_fails_validation() -> None:
    broken = TEXT.replace("context.input.depth > 2", 'context.input.depth > "2"')
    assert not cedarpy.validate_policies(broken, json.dumps(_schema())).validation_passed


# --- Q17: the eval job's M2M client `rqa-ci-m2m` (D-168) -----------------------------------------


def test_eval_client_reads_every_tool_within_limits() -> None:
    for full in cedar.tool_actions():
        tool = full.split("___", 1)[1]
        assert _allowed("m2m", tool, {}), tool


def test_m2m_is_refused_when_not_registered() -> None:
    plain = "\n".join(cedar.policies(GW).values())  # oidc_ci off: no machine client
    full = next(a for a in cedar.tool_actions() if a.endswith("___search_clauses"))
    for who in ("m2m", "other_client"):
        request = {
            "principal": 'AgentCore::OAuthUser::"' + who + '"',
            "action": 'AgentCore::Action::"' + full + '"',
            "resource": 'AgentCore::Gateway::"' + GW + '"',
            "context": {"input": {"query": "일탈"}},
        }
        result = cedarpy.is_authorized(request, plain, ENTITIES)
        assert result.decision == cedarpy.Decision.Deny, who
    # a registered user still reads with the same policy set
    assert _allowed("user", "search_clauses", {"query": "일탈"})
