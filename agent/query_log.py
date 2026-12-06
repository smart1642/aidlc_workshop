"""`app.query_log`: one row per request after the end event (09-retrieval-agent.md 8.3, D-102).

Written with the logwriter account (INSERT only). A failure is logged and never changes the
answer. No tokens, Authorization headers or secrets: `user_sub` is the Cognito sub only.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from agent.state import RequestState
from rqa_common.logging import get_logger
from rqa_common.ports import Sql

INSERT_SQL = """INSERT INTO app.query_log
  (id, session_id, user_sub, q_type, tools, n_tool_calls, n_llm_calls, latency_ms, tokens,
   cannot_answer, cannot_answer_reason, citations, model_cfg, trace_id, question, intent,
   answer_basis, abort_reason)
VALUES
  (:id, :session_id, :user_sub, :q_type, :tools, :n_tool_calls, :n_llm_calls, :latency_ms,
   :tokens, :cannot_answer, :cannot_answer_reason, :citations, :model_cfg, :trace_id, :question,
   :intent, :answer_basis, :abort_reason)"""
_log = get_logger("agent.query_log")


def row(state: RequestState, model_cfg: dict[str, Any]) -> dict[str, Any]:
    end = state.end_event or {}
    final = state.final if end.get("type") == "final" else None
    tools = [asdict(t) for t in state.tool_log]
    error_code = end.get("code") if end.get("type") == "error" else None
    if error_code:
        tools.append({"tool": None, "by": "runtime", "status": "error", "error_code": error_code})
    plan = state.plan or {}
    return {
        "id": state.request.query_id,
        "session_id": state.request.session_id,
        "user_sub": state.request.user_sub,
        "q_type": plan.get("question_type"),
        "tools": {"calls": tools},
        "n_tool_calls": state.budget.tool_calls,
        "n_llm_calls": state.budget.llm_calls,
        "latency_ms": int(state.budget.elapsed() * 1000),
        "tokens": {"in": state.budget.tokens_in, "out": state.budget.tokens_out},
        "cannot_answer": bool(final and final.get("cannot_answer")) if final else None,
        "cannot_answer_reason": final.get("cannot_answer_reason") if final else None,
        "citations": {
            "items": [
                {"n": c["n"], "clause_ver_id": c["clause_ver_id"]}
                for c in (final or {}).get("citations") or []
            ]
        },
        "model_cfg": model_cfg,
        "trace_id": state.request.trace_id,
        "question": state.request.question,
        "intent": {
            "as_of": state.as_of,
            "as_of_source": state.as_of_source,
            "filters": plan.get("filters"),
            "plan_failed": state.plan_failed,
        },
        "answer_basis": dict(state.answer_basis),
        "abort_reason": end.get("reason") if end.get("type") == "abort" else None,
    }


def write(sql: Sql | None, state: RequestState, model_cfg: dict[str, Any]) -> bool:
    if sql is None:
        return False
    try:
        sql.execute(INSERT_SQL, row(state, model_cfg))
    except Exception as e:  # the answer is already out (8.3)
        _log.event("query_log_failed", level="WARN", error_type=type(e).__name__)
        return False
    return True
