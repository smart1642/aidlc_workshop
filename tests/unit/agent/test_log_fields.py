"""Q18 AG-17: filled log fields of app.query_log and the agent EMF lines (09 8.3, D-155)."""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from agent import log_fields, query_log
from agent.service import answer
from agent.state import ToolCallLog
from rqa_common.logging import RqaLogger
from tests.unit.agent.conftest import (
    CV_ART5,
    CV_NEW,
    CV_OLD,
    QUERY_ID,
    fixed_wiring,
    make_request,
    new_state,
    plan,
    returned,
)


def _final(*cvids: str, cannot: bool = False, reason: str | None = None) -> dict[str, Any]:
    return {
        "type": "final",
        "answer": "답 [1]",
        "citations": [{"n": i + 1, "clause_ver_id": c} for i, c in enumerate(cvids)],
        "cannot_answer": cannot,
        "cannot_answer_reason": reason,
    }


def _lines(out: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(x) for x in out.getvalue().splitlines()]


def test_first_id_reads_items_steps_and_clause() -> None:
    assert log_fields.first_id({"items": [{"clause_ver_id": "a"}, {"clause_ver_id": "b"}]}) == "a"
    assert log_fields.first_id({"steps": [{"clause_ver_id": "s"}]}) == "s"
    assert log_fields.first_id({"clause": {"clause_ver_id": "c"}}) == "c"
    assert log_fields.first_id({"items": []}) is None
    assert log_fields.first_id({"nearest_prior": {"x": 1}}) is None


def test_tools_field_has_why_result_limit_and_fallback() -> None:
    state = new_state()
    state.tool_log = [
        ToolCallLog("search_clauses", {"query": "q"}, "llm", "ok", None, 3, "router", CV_NEW),
        ToolCallLog("get_clause", {"clause_ver_id": CV_NEW}, "code", "ok", None, 1, "evidence"),
        ToolCallLog("search_clauses", {"query": "q"}, "code", "ok", None, 0, "research"),
    ]
    state.budget.hit = "tool_calls"
    state.search_trace = [{"rerank_fallback": False}, {"rerank_fallback": True}]
    field = log_fields.tools_field(state)
    assert field["limit_hit"] == "tool_calls"
    assert field["rerank_fallback"] is True
    first = field["calls"][0]
    assert first["tool_why"] == "router"
    assert first["tool_result"] == {"rows": 3, "top": CV_NEW}
    assert "why" not in first
    assert "top" not in first
    assert [c["tool_why"] for c in field["calls"]] == ["router", "evidence", "research"]


def test_intent_field_values_and_reasons() -> None:
    state = new_state(
        plan=plan(
            "q", clause_refs=["제12조의2"], filters={"agency": ["MFDS"], "include_draft": False}
        ),
        time_unresolved=True,
        as_of_source="default",
    )
    intent = log_fields.intent_field(state)
    assert intent["ids"] == ["제12조의2"]
    assert intent["need"] == "clause_search"
    assert intent["source"] == ["MFDS"]
    assert intent["askback"] is True
    assert intent["reason"] is None
    assert intent["as_of_source"] == "default"  # 1st-phase keys kept
    assert log_fields.intent_field(new_state(plan_failed=True))["reason"] == "plan_failed"
    oos = new_state(plan=plan("q", question_type="out_of_scope", out_of_scope=True))
    assert log_fields.intent_field(oos)["reason"] == "out_of_scope"
    empty = log_fields.intent_field(new_state())
    assert empty["ids"] == []
    assert empty["source"] == []


def test_answer_basis_classes_one_per_citation() -> None:
    state = new_state(
        returned=returned(
            (CV_NEW, "search_clauses", None, 0.9),
            (CV_OLD, "revision_chain", None, 1.0),
            (CV_ART5, "related_clauses", None, 0.5),  # a graph tool (Q13 names)
        ),
        answer_basis={"uncited_ratio": 0.25, "numeric_mismatch": 0},
    )
    state.returned[CV_OLD].add("search_clauses", None, 0.4)
    state.final = _final(CV_NEW, CV_OLD, CV_ART5, "X/unknown/1@2020-01-01")
    state.end_event = state.final
    basis = log_fields.answer_basis_field(state)
    assert basis["clause"] == 2  # CV_NEW + a citation with no path
    assert basis["revision"] == 1
    assert basis["graph_edge"] == 1
    assert basis["inferred"] is True
    assert basis["uncited_ratio"] == 0.25  # 1st-phase checks kept


def test_answer_basis_without_a_final_answer() -> None:
    state = new_state()
    state.end_event = {"type": "abort", "reason": "timeout"}
    basis = log_fields.answer_basis_field(state)
    assert basis == {"clause": 0, "graph_edge": 0, "revision": 0, "inferred": False}


def test_tokens_split_by_node() -> None:
    state = new_state()
    state.budget.count_llm({"inputTokens": 100, "outputTokens": 10}, "query")
    state.budget.count_llm({"inputTokens": 50, "outputTokens": 5}, "router")
    state.budget.count_llm({"inputTokens": 20, "outputTokens": 2}, "evaluate")
    state.budget.count_llm({"inputTokens": 300, "outputTokens": 30}, "compose")
    state.budget.count_llm({"inputTokens": 1, "outputTokens": 1})  # no node -> other
    state.budget.count_llm(None, "router")  # no usage: counted call, no tokens
    assert log_fields.tokens_field(state) == {
        "in": 471,
        "out": 48,
        "explore": 187,
        "write": 330,
    }
    assert state.budget.llm_calls == 6
    assert state.budget.tokens_by_node["other"] == 2


def test_emit_metrics_lines() -> None:
    out = io.StringIO()
    state = new_state()
    state.tool_log = [ToolCallLog("search_clauses", {}, "llm", "ok", None, 0, "router")]
    state.budget.tool_calls = 1
    state.final = _final(cannot=True, reason="no_evidence")
    state.end_event = state.final
    log_fields.emit_metrics(state, RqaLogger("agent", stream=out))
    lines = _lines(out)
    assert len(lines) == 3
    main, latency, cannot = lines
    assert main["service"] == "agent"
    assert main["requests"] == 1.0
    assert main["zero_result_calls"] == 1.0
    assert main["_aws"]["CloudWatchMetrics"][0]["Namespace"] == "RQA"
    assert latency["_aws"]["CloudWatchMetrics"][0]["Metrics"] == [
        {"Name": "latency_ms", "Unit": "Milliseconds"}
    ]
    assert cannot["reason"] == "no_evidence"
    assert cannot["_aws"]["CloudWatchMetrics"][0]["Dimensions"] == [["reason"]]


def test_emit_metrics_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    out = io.StringIO()
    state = new_state()

    def broken(*_: Any, **__: Any) -> None:
        raise ValueError("boom")

    logger = RqaLogger("agent", stream=out)
    monkeypatch.setattr(logger, "metrics", broken)
    log_fields.emit_metrics(state, logger)
    (line,) = _lines(out)
    assert line["event"] == "agent_metrics_failed"


def test_service_row_has_the_filled_fields(capsys: pytest.CaptureFixture[str]) -> None:
    wiring, sql, _ = fixed_wiring()
    question = "제12조의2에 따른 중대한 일탈 보고 기준은?"
    state = answer(make_request(question), wiring, lambda e: None)
    (row,) = sql.inserted
    assert row["id"] == QUERY_ID
    calls = row["tools"]["calls"]
    assert calls
    assert all("tool_why" in c and "tool_result" in c for c in calls)
    assert {"limit_hit", "rerank_fallback"} <= set(row["tools"])
    assert {"ids", "need", "source", "askback", "reason"} <= set(row["intent"])
    assert {"clause", "graph_edge", "revision", "inferred"} <= set(row["answer_basis"])
    assert set(row["tokens"]) == {"in", "out", "explore", "write"}
    tokens = row["tokens"]
    assert tokens["explore"] + tokens["write"] <= tokens["in"] + tokens["out"]
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    assert any(x.get("event") == "metrics" and x.get("requests") == 1.0 for x in lines)
    assert query_log.row(state, {})["tools"] == row["tools"]
