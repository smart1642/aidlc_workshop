"""Cedar P1~P5 of the Gateway `rqa-gw` (09-retrieval-agent.md 10, Q13 AG-10, D-059).

One statement per policy (CDK `Policy` takes one). Actions are
`AgentCore::Action::"<target>___<tool>"` for the 10 read tools of tools/gateway_tools.json
(the allow list); the resource is the Gateway.

- P1 permit: a user whose token carries `rqa_role` in user · reviewer · admin · dev.
- P2 permit: a registered machine client (`client_id`); left out when there is none.
- P3 forbid: `graph_neighbors` with `depth > 2`.
- P4 forbid: `search_clauses` with `top_k > 10`.
- P5 forbid: `search_clauses` with `kb == "compare"` unless dev · admin · a machine client. The tool
  still refuses `kb = compare` until R07 (D-059); this is the policy slot R07 · R19 use.

TODO(확인 필요, H-42): the principal type `AgentCore::OAuthUser`, tag access to claims and
`context.input` follow the received 09 §12 example; the deploy check confirms them against the
policy engine (validation mode FAIL_ON_ANY_FINDINGS stops a deploy that does not match).
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from rqa_cdk.models import REPO_ROOT

TOOLS_FILE = REPO_ROOT / "tools" / "gateway_tools.json"
ROLES = ("user", "reviewer", "admin", "dev")
COMPARE_ROLES = ("admin", "dev")
MAX_DEPTH = 2
MAX_TOP_K = 10
GW_SEP = "___"


def tool_actions() -> list[str]:
    """`<target>___<tool>` of every tool in file order."""
    data = json.loads(TOOLS_FILE.read_text(encoding="utf-8"))
    return [str(t["target"]) + GW_SEP + str(t["name"]) for t in data["tools"]]


def _action(full: str) -> str:
    return 'AgentCore::Action::"' + full + '"'


def _strings(values: Sequence[str]) -> str:
    return "[" + ", ".join(json.dumps(v) for v in values) + "]"


def _tag_in(tag: str, values: Sequence[str]) -> str:
    return (
        "(principal.hasTag("
        + json.dumps(tag)
        + ") && "
        + _strings(values)
        + ".contains(principal.getTag("
        + json.dumps(tag)
        + ")))"
    )


def _one(tool: str) -> str:
    for full in tool_actions():
        if full.endswith(GW_SEP + tool):
            return _action(full)
    raise ValueError("no tool " + tool + " in " + str(TOOLS_FILE))


def policies(gateway_arn: str, machine_clients: Sequence[str] = ()) -> dict[str, str]:
    """{P1..P5: one Cedar statement}. `gateway_arn` may be a CDK token."""
    resource = 'resource == AgentCore::Gateway::"' + gateway_arn + '"'
    actions = "action in [" + ", ".join(_action(a) for a in tool_actions()) + "]"
    user = "principal is AgentCore::OAuthUser"
    out = {
        "P1": "permit(" + user + ", " + actions + ", " + resource + ")\n"
        "when { " + _tag_in("rqa_role", ROLES) + " };",
    }
    if machine_clients:
        out["P2"] = (
            "permit(" + user + ", " + actions + ", " + resource + ")\n"
            "when { " + _tag_in("client_id", machine_clients) + " };"
        )
    neighbors, search = _one("graph_neighbors"), _one("search_clauses")
    out["P3"] = (
        "forbid(principal, action == " + neighbors + ", " + resource + ")\n"
        "when { context has input && context.input has depth && context.input.depth > "
        + str(MAX_DEPTH)
        + " };"
    )
    out["P4"] = (
        "forbid(principal, action == " + search + ", " + resource + ")\n"
        "when { context has input && context.input has top_k && context.input.top_k > "
        + str(MAX_TOP_K)
        + " };"
    )
    allowed = _tag_in("rqa_role", COMPARE_ROLES)
    if machine_clients:
        allowed += " || " + _tag_in("client_id", machine_clients)
    out["P5"] = (
        "forbid(principal, action == " + search + ", " + resource + ")\n"
        'when { context has input && context.input has kb && context.input.kb == "compare" }\n'
        "unless { " + allowed + " };"
    )
    return out
