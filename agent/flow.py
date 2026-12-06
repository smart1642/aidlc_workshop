"""The request flow: 6 node functions run by the Strands Graph of `agent/graph.py`
(09-retrieval-agent.md 1.1 · 5.2 · 6 · 9 · 11, D-053 · D-054 · D-056 · D-058 · D-092, Q12 · Q14).

(G1 + Memory) query -> as_of -> router (+ evidence) -> evaluate (+ re-search) -> compose ->
verify (+ G2) -> final -> review. `run(request, deps, emit)` emits the SSE events of
05-contracts.md 5 in the order of 09 6 and returns the state; exactly one end event (`final`,
`abort` or `error`). `final` goes out from `verify` (or the first node that settles the answer)
before `review` runs. A node whose request is already settled sends `stage{skip}`; `review`
has no stage event (stage keeps 5 values). The cannot_answer ladder of 5.2 is `decide_reason`.
Q14: Guardrails G1 / G2 are `agent/guard.py` (G1 at the start of `query`, G2 inside `verify`),
Memory is `agent/memory.py` (read in `query` only, written by `agent/service.py` after the end
event).
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent import prompts, review
from agent.evaluate import run_evaluate
from agent.evidence import build_evidence
from agent.graph import run_graph
from agent.guard import check_input, check_output
from agent.memory import inherit_filters, load_turn, memory_as_of
from agent.nodes import IMPACT_NOTE, run_compose, run_query
from agent.router import RETRYABLE_CODES, run_router
from agent.sanitize import answer_lang, new_suffix
from agent.state import Budget, Emit, Limits, Request, RequestState, ToolCallLog
from agent.tools_local import LocalTools
from agent.verify import code_checks, verify
from rqa_common.dates import has_date_expression, resolve_as_of, today_kst
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger, log_context
from rqa_common.ports import LLM, Guardrail, Memory, Sql

_log = get_logger("agent.flow")
DETAIL_TOOLS = "tool_unavailable"
DETAIL_INTERNAL = "internal"


class Abort(Exception):
    """A limit was reached: end with `abort{reason}` (`time_limit`; Q12 also `llm_calls` and
    `token_budget`, D-058)."""

    def __init__(self, reason: str = "time_limit") -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class AgentDeps:
    llm: LLM
    tools: LocalTools
    models: Any  # rqa_common.models.ModelStore or StaticModels
    clock: Callable[[], float] | None = None
    today: Callable[[], Any] = today_kst
    review_sql: Sql | None = None  # logwriter account for review.item (Q12, D-053)
    guard: Guardrail | None = None  # Q14 Guardrails G1 / G2 (None = feature off)
    memory: Memory | None = None  # Q14 AgentCore Memory (None = feature off)
    memory_clients: frozenset[str] = frozenset()  # token client_ids that use Memory (D-084)


def _check_time(state: RequestState) -> None:
    if state.budget.timed_out():
        raise Abort()


def _meta(state: RequestState) -> dict[str, Any]:
    filters = (state.plan or {}).get("filters") or {}
    return {
        "type": "meta",
        "schema_version": "1.1",
        "query_id": state.request.query_id,
        "as_of": state.as_of,
        "as_of_source": state.as_of_source,
        "version_basis": None,
        "filters": {
            "agency": filters.get("agency"),
            "doc_type": filters.get("doc_type"),
            "include_draft": bool(filters.get("include_draft")),
        },
    }


def _query_step(state: RequestState, deps: AgentDeps) -> None:
    cfg = deps.models.get("query")
    load_turn(state, deps.memory, deps.memory_clients)  # the only Memory read (11.2)
    run_query(state, deps.llm, cfg)
    plan_as_of = ((state.plan or {}).get("filters") or {}).get("as_of")
    if (
        not state.plan_failed
        and not plan_as_of
        and not state.request.as_of
        and has_date_expression(state.request.question)
    ):
        run_query(state, deps.llm, cfg, attempts=1)  # code guard: one more try (1.3)
        plan_as_of = ((state.plan or {}).get("filters") or {}).get("as_of")
        state.time_unresolved = not plan_as_of
    remembered = None
    if state.memory_turn:
        inherit_filters(state)
        # a date written in this question is never replaced by the previous turn's (GR-28)
        if not has_date_expression(state.request.question):
            remembered = memory_as_of(state)
    resolved = resolve_as_of(state.request.as_of, plan_as_of, remembered, today=deps.today())
    state.as_of, state.as_of_source = resolved.as_of, resolved.source


def _today_search(state: RequestState, deps: AgentDeps) -> list[dict[str, Any]]:
    """Rank 4 check: does the question find something today? (one code lookup)."""
    if state.budget.code_calls >= state.budget.limits.max_code_calls:
        return []
    state.budget.code_calls += 1
    queries = (state.plan or {}).get("queries") or {}
    query = str(queries.get(answer_lang(state.request.question)) or state.request.question)
    env = deps.tools.call_full("search_clauses", {"query": query, "top_k": 3})
    items = (env.get("result") or {}).get("items") or [] if env["status"] == "ok" else []
    state.tool_log.append(
        ToolCallLog(
            "search_clauses",
            {"query": query[:200]},
            "code",
            env["status"],
            None,
            len(items),
            why="today_check",
            top=items[0].get("clause_ver_id") if items else None,
        )
    )
    return items


def decide_reason(state: RequestState, deps: AgentDeps) -> tuple[str, list[dict[str, Any]]]:
    """(cannot_answer_reason, candidates) for an answer without evidence or citations (5.2)."""
    if state.refused or state.guard_blocked:
        return "guardrail", []
    candidates: list[dict[str, Any]] = []
    if state.as_of_source != "default":
        today_items = _today_search(state, deps) if not state.nearest_prior else []
        if state.nearest_prior or today_items:
            for p in state.nearest_prior:
                candidates.append({"clause_ver_id": p["clause_ver_id"], "title": None})
            for item in today_items:
                candidates.append(
                    {
                        "clause_ver_id": item["clause_ver_id"],
                        "title": str(item["clause_key"]).rsplit("/", 1)[-1],
                    }
                )
            return "version_not_found", candidates[:3]
    if not state.evidence and state.budget.hit:
        return "budget_exceeded", _left_over(state)
    return "no_evidence", _left_over(state)


def _left_over(state: RequestState, cited: set[str] | None = None) -> list[dict[str, Any]]:
    cited = cited or set()
    ranked = sorted(
        (c for c in state.returned if c not in cited), key=lambda c: -state.returned[c].best_score
    )
    out = []
    for cvid in ranked[:3]:
        record = state.evidence_cache.get(cvid) or {}
        path = record.get("section_path") or []
        title = path[-1] if path else state.returned[cvid].title
        out.append({"clause_ver_id": cvid, "title": title})
    return out


def _cannot(state: RequestState, reason: str, candidates: list[dict[str, Any]]) -> None:
    state.final = {
        "type": "final",
        "answer": "",
        "citations": [],
        "confidence": None,
        "low_evidence": False,
        "cannot_answer": True,
        "cannot_answer_reason": reason,
        "candidates": candidates,
        "question_type": state.question_type,
        "prompt_version": prompts.load("compose").version,
    }


def _done(state: RequestState) -> bool:
    """The request already has its answer or end event: later nodes only send `skip`."""
    return state.final is not None or state.end_event is not None


def _emit_end(state: RequestState) -> None:
    if state.end_emitted:
        return
    if state.end_event is None and state.final is not None:
        state.end_event = state.final
    if state.end_event is not None:
        state.end_emitted = True
        state.emit(state.end_event)


def _check_tokens(state: RequestState) -> None:
    if state.budget.tokens_over():
        state.budget.hit = state.budget.hit or "token_budget"
        raise Abort("token_budget")


# --- the 6 nodes (09 9.1); each is `(state, deps) -> None` and runs inside agent/graph.py -----


def query_node(state: RequestState, deps: AgentDeps) -> None:
    state.stage("query", "start")
    if check_input(state, deps.guard):  # Guardrails G1 before any model call (5.2 rank 1)
        resolved = resolve_as_of(state.request.as_of, None, today=deps.today())
        state.as_of, state.as_of_source = resolved.as_of, resolved.source
        state.emit(_meta(state))
        state.stage("query", "done")
        _cannot(state, "guardrail", [])
        return
    _query_step(state, deps)
    plan = state.plan or {}
    if plan.get("question_type") == "impact" and "compare_versions" not in deps.tools.names():
        plan["question_type"] = "clause_search"  # until compare_versions exists (Q13, D-133)
        plan["impact_downgraded"] = True
    state.emit(_meta(state))
    state.stage("query", "done")
    _check_time(state)
    if state.refused:
        _cannot(state, "guardrail", [])
    elif plan.get("out_of_scope") or plan.get("question_type") == "out_of_scope":
        _cannot(state, "out_of_scope", [])


def router_node(state: RequestState, deps: AgentDeps) -> None:
    """Router agent, then the evidence step (code, no stage event, 09 1.1 step 5)."""
    if _done(state):
        state.stage("router", "skip")
        return
    _check_tokens(state)
    state.stage("router", "start")
    run_router(state, deps.llm, deps.tools, deps.models.get("router").max_tokens or 4000)
    state.stage("router", "done", tool_calls=state.budget.tool_calls)
    _check_time(state)
    build_evidence(state, deps.tools)
    if state.evidence:
        return
    retryable = [e for e in state.tool_errors if e.get("retryable")]
    if retryable:
        code = str(retryable[0].get("code") or "UNAVAILABLE")
        code = code if code in RETRYABLE_CODES else "UNAVAILABLE"
        state.end_event = {
            "type": "error",
            "code": code,
            "retryable": True,
            "message": "잠시 후 다시 시도해 주세요.",
            "detail": DETAIL_TOOLS,
        }
        return
    reason, cands = decide_reason(state, deps)
    _cannot(state, reason, cands)


def evaluate_node(state: RequestState, deps: AgentDeps) -> None:
    """Type code check -> LLM judge -> re-search (agent/evaluate.py)."""
    if _done(state):
        state.stage("evaluate", "skip")
        return
    _check_tokens(state)
    state.stage("evaluate", "start")
    check = run_evaluate(state, deps.llm, deps.models.get("evaluate"), deps.tools)
    state.stage("evaluate", "done")
    _check_time(state)
    if not check.passed:  # a type rule is not met even after the re-search: no compose
        hint = check.reason or "no_evidence"
        reason, cands = decide_reason(state, deps)
        _cannot(state, hint, cands if reason == hint else _left_over(state))


def compose_node(state: RequestState, deps: AgentDeps) -> None:
    if _done(state):
        state.stage("compose", "skip")
        return
    _check_tokens(state)
    if not state.budget.can_compose():
        raise Abort()
    if state.budget.llm_calls >= state.budget.limits.max_llm_calls:
        state.budget.hit = state.budget.hit or "llm_calls"
        raise Abort("llm_calls")  # compose cannot start (D-058)
    state.recompose = False
    state.stage("compose", "start")
    deleted = state.deleted if state.compose_attempts else None
    run_compose(state, deps.llm, deps.models.get("compose"), deleted)
    state.compose_attempts += 1
    state.stage("compose", "done")
    _check_time(state)


def verify_node(state: RequestState, deps: AgentDeps) -> None:
    if _done(state):
        state.stage("verify", "skip")
        return
    state.stage("verify", "start")
    if state.compose is None:
        state.stage("verify", "done")
        if state.refused:
            _cannot(state, "guardrail", [])
        else:
            reason, cands = decide_reason(state, deps)
            _cannot(state, reason if reason != "budget_exceeded" else "no_evidence", cands)
        _emit_end(state)
        return
    recomposed = state.compose_attempts > 1
    result = verify(
        state.compose,
        state.returned,
        state.evidence_cache,
        include_draft=state.include_draft,
        today=state.today,
        recomposed=recomposed,
        edge_low=state.budget.limits.edge_low_confidence,
    )
    if result.need_recompose and not recomposed:
        state.stage("verify", "done")
        state.deleted = result.dropped
        state.recompose = True  # graph edge verify -> compose (once)
        return
    if result.cannot_answer or result.need_recompose:
        state.stage("verify", "done")
        reason, cands = decide_reason(state, deps)
        if reason == "budget_exceeded":
            reason = "no_evidence"
        _cannot(state, reason, cands)
        _emit_end(state)
        return
    answer = result.answer
    if (state.plan or {}).get("impact_downgraded"):
        answer = answer.rstrip() + "\n" + IMPACT_NOTE[answer_lang(state.request.question)]
    blocked = check_output(state, deps.guard, answer, result.citations)  # Guardrails G2 (rank 7)
    state.stage("verify", "done")
    if blocked:
        _cannot(state, "guardrail", [])
        _emit_end(state)
        return
    state.answer_basis.update(
        code_checks(answer, result.citations, state.evidence_cache, state.revision_steps)
    )
    low = (
        (result.confidence is not None and result.confidence < state.budget.limits.low_evidence_max)
        or bool(state.tool_errors)
        or state.time_unresolved
        or result.low_edge
    )
    state.final = {
        "type": "final",
        "answer": answer,
        "citations": result.citations,
        "confidence": result.confidence,
        "low_evidence": low,
        "cannot_answer": False,
        "cannot_answer_reason": None,
        "candidates": [],
        "question_type": state.question_type,
        "prompt_version": prompts.load("compose").version,
    }
    _emit_end(state)


def review_node(state: RequestState, deps: AgentDeps) -> None:
    """After `final` is sent: review.item rows (no stage event; never changes the answer)."""
    _emit_end(state)
    try:
        state.review_ids = review.write(deps.review_sql, state)
    except Exception as e:  # review.write already logs its own failures
        _log.event("review_failed", level="WARN", error_type=type(e).__name__)


NODES = {
    "query": query_node,
    "router": router_node,
    "evaluate": evaluate_node,
    "compose": compose_node,
    "verify": verify_node,
    "review": review_node,
}


def run(request: Request, deps: AgentDeps, emit: Emit) -> RequestState:
    limits = Limits.from_thresholds()
    budget = Budget(limits, clock=deps.clock) if deps.clock else Budget(limits)
    state = RequestState(request=request, emit=emit, budget=budget, suffix=new_suffix())
    state.today = deps.today().isoformat()
    with log_context(query_id=request.query_id, trace_id=request.trace_id):
        end: dict[str, Any] | None = None
        try:
            ctx = run_graph(state, deps, NODES)
            if not state.end_emitted and state.end_event is None and state.final is None:
                # the graph stopped on its own limits (node executions / execution timeout)
                _log.event("graph_stopped", level="WARN", order=ctx.order)
                raise Abort() if state.budget.timed_out() else RuntimeError("graph stopped")
        except Abort as a:
            end = {"type": "abort", "reason": a.reason}
        except RqaError as e:
            end = {
                "type": "error",
                "code": e.code.value,
                "retryable": e.retryable,
                "message": "잠시 후 다시 시도해 주세요."
                if e.retryable
                else "요청을 처리하지 못했습니다.",
                "detail": e.hint or e.code.value.lower(),
            }
        except Exception as e:  # never leave the stream without an end event
            _log.event(
                "error",
                level="ERROR",
                error_code="UNAVAILABLE",
                error_type=type(e).__name__,
                error="".join(traceback.format_exception_only(type(e), e)).strip()[:500],
            )
            end = {
                "type": "error",
                "code": "UNAVAILABLE",
                "retryable": False,
                "message": "요청을 처리하지 못했습니다.",
                "detail": DETAIL_INTERNAL,
            }
        if end is not None and not state.end_emitted:
            state.end_event = end
        _emit_end(state)
    return state
