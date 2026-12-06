"""One call of a tool in the handler order of 09-retrieval-agent.md 3.5.

drop unknown argument keys -> `check_limits` (the Cedar limits once more, Q13) -> input schema
(INVALID) -> the impl (forced filters are inside) -> size cut when the result goes to an LLM ->
envelope. `RqaError` becomes an error envelope with its code; any other exception becomes
UNAVAILABLE (`rqa_common.envelope.wrap`). Every entry point calls `call_tool`: the in-process
wrapper (agent/tools_local.py), the Lambda handlers (tools/{search,graph}/handler.py) and the
local MCP server (tools/mcp_server.py).

`check_limits` is the second line of defence behind Cedar P3 · P4 · P5 (09 10, 12 layer 2):
`graph_neighbors.depth > 2`, `search_clauses.top_k > 10` and `search_clauses.kb = compare` are
INVALID here whatever the caller's role (`kb = compare` stays INVALID until R07, D-059; the
`claims` argument is the seam R07 uses for the dev / admin / machine-client exception).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from rqa_common.envelope import Envelope, wrap
from rqa_common.errors import InvalidError
from tools import spec as tool_spec
from tools.common import ToolDeps
from tools.graph import explore
from tools.graph.impl import revision_chain
from tools.search import versions
from tools.search.impl import get_clause, read_clause, search_clauses

Impl = Callable[[ToolDeps, Mapping[str, Any]], dict[str, Any]]


def _search(deps: ToolDeps, args: Mapping[str, Any], for_llm: bool) -> dict[str, Any]:
    result = search_clauses(deps, args)
    if for_llm:
        result = tool_spec.truncate("search_clauses", result, "items", int(args.get("offset") or 0))
    return result


def _get(deps: ToolDeps, args: Mapping[str, Any], for_llm: bool) -> dict[str, Any]:
    if not for_llm:
        return get_clause(deps, args)
    probe = read_clause(deps, args)
    clause = probe.get("clause")
    if clause is None:
        return get_clause(deps, args)
    rest = {**probe, "clause": {**clause, "text": "", "text_html": None}}
    return get_clause(deps, args, max_chars=tool_spec.text_chars("get_clause", rest))


def _chain(deps: ToolDeps, args: Mapping[str, Any], for_llm: bool) -> dict[str, Any]:
    result = revision_chain(deps, args)
    if for_llm:
        result = tool_spec.truncate("revision_chain", result, "steps", int(args.get("offset") or 0))
    return result


def _listed(name: str, impl: Impl, list_key: str | None) -> Any:
    """A Q13 tool: the impl, then (for an LLM) the size cut of `list_key`."""

    def run(deps: ToolDeps, args: Mapping[str, Any], for_llm: bool) -> dict[str, Any]:
        result = impl(deps, args)
        if for_llm and list_key is not None:
            result = tool_spec.truncate(name, result, list_key, int(args.get("offset") or 0))
            if name == "graph_neighbors":
                result = explore.prune_neighbors(result)
        return result

    return run


IMPLS: dict[str, Callable[[ToolDeps, Mapping[str, Any], bool], dict[str, Any]]] = {
    "search_clauses": _search,
    "get_clause": _get,
    "revision_chain": _chain,
    "get_revision_history": _listed(
        "get_revision_history", versions.get_revision_history, "versions"
    ),
    "compare_versions": _listed("compare_versions", versions.compare_versions, "changes"),
    "list_sources": _listed("list_sources", versions.list_sources, "sources"),
    "describe_graph": _listed("describe_graph", explore.describe_graph, None),
    "find_anchor": _listed("find_anchor", explore.find_anchor, "candidates"),
    "graph_neighbors": _listed("graph_neighbors", explore.graph_neighbors, "edges"),
    "traverse": _listed("traverse", explore.traverse, "paths"),
}
# Cedar P3 · P4 limits, checked again here (09 3.5 `check_limits`).
MAX_DEPTH = 2
MAX_TOP_K = 10
MAIN_KB = "main"


def _over(value: Any, limit: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > limit


def check_limits(
    name: str, args: Mapping[str, Any], claims: Mapping[str, Any] | None = None
) -> None:
    """The Cedar limits once more (INVALID, hint = field). `claims` is unused until R07."""
    del claims  # R07: kb = compare for dev / admin / machine clients (Cedar P5)
    if name == "graph_neighbors" and _over(args.get("depth"), MAX_DEPTH):
        raise InvalidError("graph_neighbors depth is 2 at most", hint="depth는 2 이하")
    if name == "search_clauses":
        if _over(args.get("top_k"), MAX_TOP_K):
            raise InvalidError("top_k is 10 at most", hint="top_k는 10 이하")
        if args.get("kb") not in (None, MAIN_KB):
            raise InvalidError("kb must be main until R07", hint="kb: main")


def prepare_args(
    name: str, args: Mapping[str, Any], claims: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Unknown keys dropped, the limits, then the input schema (InvalidError)."""
    clean = tool_spec.drop_unknown(name, args)
    check_limits(name, clean, claims)
    tool_spec.check_args(name, clean)
    return clean


@wrap
def _run(
    name: str,
    args: Mapping[str, Any],
    deps: ToolDeps,
    for_llm: bool,
    claims: Mapping[str, Any] | None,
) -> dict[str, Any]:
    tool_spec.spec(name)  # unknown tool -> INVALID
    clean = prepare_args(name, args, claims)
    return IMPLS[name](deps, clean, for_llm)


def call_tool(
    name: str,
    args: Mapping[str, Any],
    deps: ToolDeps,
    *,
    for_llm: bool = True,
    claims: Mapping[str, Any] | None = None,
) -> Envelope:
    """Envelope of one tool call. `for_llm=False` skips the size cut (code paths). `claims` =
    the caller's token claims when the entry point has them (Gateway Lambda, MCP server)."""
    return _run(name, args, deps, for_llm, claims)
