"""One call of a tool in the handler order of 09-retrieval-agent.md 3.5 (P06 subset).

drop unknown argument keys -> input schema (INVALID) -> the impl (limits and forced filters are
inside) -> size cut when the result goes to an LLM -> envelope. `RqaError` becomes an error
envelope with its code; any other exception becomes UNAVAILABLE (`rqa_common.envelope.wrap`).
The Lambda handler and FastMCP (Q13) call `call_tool` too.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from rqa_common.envelope import Envelope, wrap
from tools import spec as tool_spec
from tools.common import ToolDeps
from tools.graph.impl import revision_chain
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


IMPLS: dict[str, Callable[[ToolDeps, Mapping[str, Any], bool], dict[str, Any]]] = {
    "search_clauses": _search,
    "get_clause": _get,
    "revision_chain": _chain,
}


def prepare_args(name: str, args: Mapping[str, Any]) -> dict[str, Any]:
    """Unknown keys dropped, then the input schema (InvalidError)."""
    clean = tool_spec.drop_unknown(name, args)
    tool_spec.check_args(name, clean)
    return clean


@wrap
def _run(name: str, args: Mapping[str, Any], deps: ToolDeps, for_llm: bool) -> dict[str, Any]:
    tool_spec.spec(name)  # unknown tool -> INVALID
    clean = prepare_args(name, args)
    return IMPLS[name](deps, clean, for_llm)


def call_tool(
    name: str, args: Mapping[str, Any], deps: ToolDeps, *, for_llm: bool = True
) -> Envelope:
    """Envelope of one tool call. `for_llm=False` skips the size cut (code paths)."""
    return _run(name, args, deps, for_llm)
