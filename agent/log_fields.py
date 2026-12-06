"""Q18 AG-17: the filled log fields of `app.query_log` and the agent EMF metrics
(09-retrieval-agent.md 8.3, 03-architecture.md 6.2, D-155).

Every value is made by code from the request state; no model is asked to explain itself.

- `tools` jsonb: `{"calls": [...], "limit_hit", "rerank_fallback"}`. Each call keeps the 1st-phase
  keys and adds `tool_why` (the code path: `router` = the router model chose it, `evidence` =
  evidence read, `research` = evaluate re-search, `today_check` = the cannot-answer check) and
  `tool_result{rows, top}` (rows returned, first `clause_ver_id`).
- `intent`: the 1st-phase keys plus `ids` (clause numbers seen in the question), `need`
  (`question_type`), `source` (agencies asked for), `askback` (the time could not be resolved and
  the default date was used) and `reason` (`plan_failed` / `out_of_scope` / null).
- `answer_basis`: the 1st-phase checks plus `clause` / `graph_edge` / `revision` (citations by the
  path that brought the clause; one class each, graph edge > revision > clause) and `inferred`
  (the answer has sentences without a citation).
- `tokens`: `in` / `out` plus `explore` (query, router, evaluate) and `write` (compose).
- EMF (namespace `RQA`, dimension `service=agent`): `requests`, `tool_calls`, `llm_calls`,
  `tokens_in`, `tokens_out`, `rerank_fallback`, `zero_result_calls`, `latency_ms` (milliseconds)
  and `cannot_answer` (dimension `reason`). The dashboard of `RqaObservability` reads them.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from agent.state import RequestState
from rqa_common.logging import RqaLogger, get_logger

EXPLORE_NODES = ("query", "router", "evaluate")
WRITE_NODES = ("compose",)
REVISION_TOOLS = frozenset({"revision_chain", "compare_versions"})
CLAUSE_TOOLS = frozenset({"search_clauses", "get_clause"})
DIMENSION = {"service": "agent"}
_log = get_logger("agent")


def first_id(result: dict[str, Any]) -> str | None:
    """The first `clause_ver_id` of a tool result (search items, a clause, revision steps)."""
    for key in ("items", "steps"):
        rows = result.get(key)
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            value = rows[0].get("clause_ver_id")
            return str(value) if value else None
    clause = result.get("clause")
    if isinstance(clause, dict) and clause.get("clause_ver_id"):
        return str(clause["clause_ver_id"])
    return None


def rerank_fallback(state: RequestState) -> bool:
    return any(bool(t.get("rerank_fallback")) for t in state.search_trace)


def tools_field(state: RequestState) -> dict[str, Any]:
    calls: list[dict[str, Any]] = []
    for t in state.tool_log:
        row = asdict(t)
        why, top = row.pop("why"), row.pop("top")
        row["tool_why"] = why
        row["tool_result"] = {"rows": t.n_items, "top": top}
        calls.append(row)
    return {
        "calls": calls,
        "limit_hit": state.budget.hit,
        "rerank_fallback": rerank_fallback(state),
    }


def intent_field(state: RequestState) -> dict[str, Any]:
    plan = state.plan or {}
    filters = plan.get("filters") or {}
    reason = None
    if state.plan_failed:
        reason = "plan_failed"
    elif plan.get("out_of_scope") or plan.get("question_type") == "out_of_scope":
        reason = "out_of_scope"
    return {
        "as_of": state.as_of,
        "as_of_source": state.as_of_source,
        "filters": plan.get("filters"),
        "plan_failed": state.plan_failed,
        "ids": list(plan.get("clause_refs") or []),
        "need": plan.get("question_type"),
        "source": list(filters.get("agency") or []),
        "askback": state.time_unresolved,
        "reason": reason,
    }


def basis_counts(state: RequestState, citations: list[dict[str, Any]]) -> dict[str, int]:
    out = {"clause": 0, "graph_edge": 0, "revision": 0}
    for c in citations:
        entry = state.returned.get(str(c.get("clause_ver_id")))
        tools = {p.get("tool") for p in entry.paths} if entry else set()
        if tools - CLAUSE_TOOLS - REVISION_TOOLS:
            out["graph_edge"] += 1
        elif tools & REVISION_TOOLS:
            out["revision"] += 1
        else:
            out["clause"] += 1
    return out


def answer_basis_field(state: RequestState) -> dict[str, Any]:
    final = state.final if (state.end_event or {}).get("type") == "final" else None
    citations = list((final or {}).get("citations") or [])
    basis = dict(state.answer_basis)
    basis.update(basis_counts(state, citations))
    basis["inferred"] = bool(final) and float(basis.get("uncited_ratio") or 0) > 0
    return basis


def tokens_field(state: RequestState) -> dict[str, int]:
    by_node = state.budget.tokens_by_node
    return {
        "in": state.budget.tokens_in,
        "out": state.budget.tokens_out,
        "explore": sum(by_node.get(n, 0) for n in EXPLORE_NODES),
        "write": sum(by_node.get(n, 0) for n in WRITE_NODES),
    }


def emit_metrics(state: RequestState, log: RqaLogger | None = None) -> None:
    """EMF lines of one request; a failure is logged and never changes the answer."""
    logger = log or _log
    try:
        zero = sum(1 for t in state.tool_log if t.status == "ok" and t.n_items == 0)
        logger.metrics(
            {
                "requests": 1,
                "tool_calls": state.budget.tool_calls,
                "llm_calls": state.budget.llm_calls,
                "tokens_in": state.budget.tokens_in,
                "tokens_out": state.budget.tokens_out,
                "rerank_fallback": int(rerank_fallback(state)),
                "zero_result_calls": zero,
            },
            dimensions=DIMENSION,
        )
        logger.metrics(
            {"latency_ms": int(state.budget.elapsed() * 1000)},
            dimensions=DIMENSION,
            unit="Milliseconds",
        )
        end = state.end_event or {}
        final = state.final if end.get("type") == "final" else None
        if final and final.get("cannot_answer"):
            reason = str(final.get("cannot_answer_reason") or "unknown")
            logger.metrics({"cannot_answer": 1}, dimensions={"reason": reason})
    except Exception as e:  # metrics never change the answer (8.3)
        logger.event("agent_metrics_failed", level="WARN", error_type=type(e).__name__)
