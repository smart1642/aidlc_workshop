"""The P06 driver: query -> as_of -> router -> evidence -> compose -> verify -> final
(09-retrieval-agent.md 1.1 · 5.2 · 6, D-054 · D-056 · D-058 · D-092).

`run(request, deps, emit)` emits the SSE events of 05-contracts.md 5 in the order of 09 6 and
returns the state; exactly one end event (`final`, `abort` or `error`). The cannot_answer ladder
of 5.2 (P06 rows) is `decide_reason`. Q12 replaces this driver with a Strands Graph; the node
functions stay.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agent import prompts
from agent.evidence import build_evidence
from agent.nodes import IMPACT_NOTE, run_compose, run_query
from agent.router import RETRYABLE_CODES, run_router
from agent.sanitize import answer_lang, new_suffix
from agent.state import Budget, Emit, Limits, Request, RequestState, ToolCallLog
from agent.tools_local import LocalTools
from agent.verify import code_checks, verify
from rqa_common.dates import has_date_expression, resolve_as_of, today_kst
from rqa_common.errors import RqaError
from rqa_common.logging import get_logger, log_context
from rqa_common.ports import LLM

_log = get_logger("agent.flow")
DETAIL_TOOLS = "tool_unavailable"
DETAIL_INTERNAL = "internal"


class Abort(Exception):
    """A time limit was reached: end with `abort{time_limit}`."""


@dataclass
class AgentDeps:
    llm: LLM
    tools: LocalTools
    models: Any  # rqa_common.models.ModelStore or StaticModels
    clock: Callable[[], float] | None = None
    today: Callable[[], Any] = today_kst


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
    resolved = resolve_as_of(state.request.as_of, plan_as_of, today=deps.today())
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
            "search_clauses", {"query": query[:200]}, "code", env["status"], None, len(items)
        )
    )
    return items


def decide_reason(state: RequestState, deps: AgentDeps) -> tuple[str, list[dict[str, Any]]]:
    """(cannot_answer_reason, candidates) for an answer without evidence or citations (5.2)."""
    if state.refused:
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


def _skip(state: RequestState, *nodes: str) -> None:
    for node in nodes:
        state.stage(node, "skip")


def _compose_and_verify(state: RequestState, deps: AgentDeps) -> None:
    cfg = deps.models.get("compose")
    deleted: list[dict[str, Any]] = []
    for attempt in range(2):
        if not state.budget.can_compose():
            raise Abort()
        state.stage("compose", "start")
        run_compose(state, deps.llm, cfg, deleted if attempt else None)
        state.stage("compose", "done")
        _check_time(state)
        state.stage("verify", "start")
        if state.compose is None:
            state.stage("verify", "done")
            if state.refused:
                _cannot(state, "guardrail", [])
            else:
                reason, cands = decide_reason(state, deps)
                _cannot(state, reason if reason != "budget_exceeded" else "no_evidence", cands)
            return
        result = verify(
            state.compose,
            state.returned,
            state.evidence_cache,
            include_draft=state.include_draft,
            today=state.today,
            recomposed=attempt > 0,
            edge_low=state.budget.limits.edge_low_confidence,
        )
        state.stage("verify", "done")
        if result.need_recompose:
            deleted = result.dropped
            continue
        if result.cannot_answer:
            reason, cands = decide_reason(state, deps)
            if reason == "budget_exceeded":
                reason = "no_evidence"
            _cannot(state, reason, cands)
            return
        answer = result.answer
        if (state.plan or {}).get("impact_downgraded"):
            answer = answer.rstrip() + "\n" + IMPACT_NOTE[answer_lang(state.request.question)]
        state.answer_basis.update(
            code_checks(answer, result.citations, state.evidence_cache, state.revision_steps)
        )
        low = (
            (
                result.confidence is not None
                and result.confidence < state.budget.limits.low_evidence_max
            )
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
        return


def run(request: Request, deps: AgentDeps, emit: Emit) -> RequestState:
    limits = Limits.from_thresholds()
    budget = Budget(limits, clock=deps.clock) if deps.clock else Budget(limits)
    state = RequestState(request=request, emit=emit, budget=budget, suffix=new_suffix())
    state.today = deps.today().isoformat()
    with log_context(query_id=request.query_id, trace_id=request.trace_id):
        try:
            _run(state, deps)
        except Abort:
            state.end_event = {"type": "abort", "reason": "time_limit"}
        except RqaError as e:
            state.end_event = {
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
            state.end_event = {
                "type": "error",
                "code": "UNAVAILABLE",
                "retryable": False,
                "message": "요청을 처리하지 못했습니다.",
                "detail": DETAIL_INTERNAL,
            }
        if state.end_event is None and state.final is not None:
            state.end_event = state.final
        if state.end_event is not None:
            emit(state.end_event)
    return state


def _run(state: RequestState, deps: AgentDeps) -> None:
    state.stage("query", "start")
    _query_step(state, deps)
    plan = state.plan or {}
    if plan.get("question_type") == "impact":
        plan["question_type"] = "clause_search"  # Q12 adds impact (D-102)
        plan["impact_downgraded"] = True
    state.emit(_meta(state))
    state.stage("query", "done")
    _check_time(state)
    if state.refused:
        _skip(state, "router", "compose", "verify")
        _cannot(state, "guardrail", [])
        return
    if plan.get("out_of_scope") or plan.get("question_type") == "out_of_scope":
        _skip(state, "router", "compose", "verify")
        _cannot(state, "out_of_scope", [])
        return
    state.stage("router", "start")
    run_router(state, deps.llm, deps.tools, deps.models.get("router").max_tokens or 4000)
    state.stage("router", "done", tool_calls=state.budget.tool_calls)
    _check_time(state)
    build_evidence(state, deps.tools)
    if not state.evidence:
        _skip(state, "compose", "verify")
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
        return
    _compose_and_verify(state, deps)
