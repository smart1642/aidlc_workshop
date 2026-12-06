"""`evaluate` node (09 9.1 · 9.2, D-102, Q12): type code checks, the LLM judge and the
re-search loop on the fake corpus with a scripted model."""

from __future__ import annotations

from typing import Any

from agent.evaluate import EVALUATE_SCHEMA, code_check, judge, research, run_evaluate
from agent.evidence import build_evidence
from agent.state import RequestState
from rqa_common.errors import ThrottledError
from rqa_common.models import StaticModels
from tests.unit.agent.conftest import (
    CV_ART5,
    CV_FDA,
    CV_NEW,
    CV_OLD,
    ScriptLLM,
    corpus_tools,
    new_state,
    plan,
    returned,
)

Q = "제12조의2 중대한 일탈 보고 기준"
CFG = StaticModels().get("evaluate")


def _state(*cvids: str, score: float = 0.5, **over: Any) -> RequestState:
    tools, _, _ = corpus_tools()
    over.setdefault("plan", plan(Q))
    state = new_state(Q, **over)
    state.returned = returned(*[(c, "search_clauses", None, score) for c in cvids])
    build_evidence(state, tools)
    return state


def _trace(source: str = "rerank", fallback: bool = False) -> dict[str, Any]:
    return {"by": "llm", "score_source": [source], "rerank_fallback": fallback, "queries": []}


def verdict(sufficient: bool, missing: list[str] | None = None, followup: str | None = None,
            reason: str | None = None) -> dict[str, Any]:  # fmt: skip
    return {
        "sufficient": sufficient,
        "missing": missing or [],
        "followup_query": followup,
        "reason": reason,
    }


# --- code checks (9.2) --------------------------------------------------------------------------


def test_clause_search_with_kb_scores_skips_the_tau_check() -> None:
    state = _state(CV_NEW, score=0.01)
    state.search_trace = [_trace("kb")]
    check = code_check(state)
    assert check.passed
    assert check.to_llm
    assert check.log()["skipped"] is True


def test_clause_search_rerank_score_against_tau() -> None:
    low = _state(CV_NEW, score=0.1)
    low.search_trace = [_trace()]
    check = code_check(low)
    assert (check.passed, check.reason, check.to_llm) == (False, "no_evidence", False)
    high = _state(CV_NEW, score=0.9)
    high.search_trace = [_trace()]
    assert code_check(high).passed
    fallback = _state(CV_NEW, score=0.1)
    fallback.search_trace = [_trace(fallback=True)]
    assert code_check(fallback).passed  # rerank fell back: KB order, no tau (D-062)


def test_agency_compare_needs_one_clause_per_agency() -> None:
    p = plan(Q, question_type="agency_compare")
    p["filters"]["agency"] = ["MFDS", "FDA"]
    state = _state(CV_NEW, plan=p)
    check = code_check(state)
    assert (check.passed, check.reason, check.missing_agencies) == (False, "no_evidence", ["FDA"])
    both = _state(CV_NEW, CV_FDA, plan=p)
    assert code_check(both).passed


def test_revision_history_needs_two_versions() -> None:
    p = plan(Q, question_type="revision_history")
    one = _state(CV_NEW, plan=p)
    assert (code_check(one).passed, code_check(one).reason) == (False, "version_not_found")
    two = _state(CV_NEW, CV_OLD, plan=p)
    assert code_check(two).passed
    steps = _state(CV_NEW, plan=p)
    steps.revision_steps = [
        {"clause_ver_id": CV_NEW, "clause_key": "MFDS/MFDS-GMP-REG/제12조의2"},
        {"clause_ver_id": CV_OLD, "clause_key": "MFDS/MFDS-GMP-REG/제12조의2"},
    ]
    assert code_check(steps).passed


def test_time_query_needs_a_final_version_valid_at_as_of() -> None:
    state = _state(CV_NEW, as_of_source="question", as_of="2022-03-31")
    assert (code_check(state).rule, code_check(state).reason) == ("as_of", "version_not_found")
    ok = _state(CV_OLD, as_of_source="question", as_of="2022-03-31")
    ok.search_trace = [_trace("kb")]
    assert code_check(ok).passed


def test_impact_waits_for_compare_versions() -> None:
    state = _state(CV_ART5, plan=plan(Q, question_type="impact"))
    assert (code_check(state).passed, code_check(state).reason) == (False, "no_evidence")


# --- judge and re-search -----------------------------------------------------------------------


def test_judge_sends_excerpts_and_counts_one_call() -> None:
    state = _state(CV_NEW)
    llm = ScriptLLM(evaluate=[verdict(True)])
    out = judge(state, llm, CFG)
    assert out == verdict(True)
    assert state.budget.llm_calls == 1
    text = llm.texts("evaluate")[0]
    assert CV_NEW in text
    assert '"question_type": "clause_search"' in text
    assert state.prompt_versions["evaluate"] == "evaluate@1"
    assert set(EVALUATE_SCHEMA["required"]) == set(out)


def test_judge_keeps_the_compose_calls_and_survives_errors() -> None:
    state = _state(CV_NEW)
    state.budget.llm_calls = state.budget.limits.max_llm_calls - 2
    llm = ScriptLLM()
    assert judge(state, llm, CFG) is None
    assert llm.calls == []
    broken = _state(CV_NEW)
    assert judge(broken, ScriptLLM(evaluate=[ThrottledError("slow")]), CFG) is None
    bad = _state(CV_NEW)
    assert judge(bad, ScriptLLM(evaluate=[{"sufficient": "yes"}]), CFG) is None  # schema


def test_research_adds_candidates_without_a_model_call() -> None:
    tools, _, kb = corpus_tools()
    state = _state(CV_NEW)
    state.used = [CV_NEW]
    before = state.budget.llm_calls
    assert research(state, tools, "청정 구역 점검 결과 기록")
    assert state.budget.llm_calls == before
    assert state.budget.tool_calls == 0  # apart from the router's 5 tool calls
    assert CV_ART5 in state.returned
    assert CV_ART5 in state.used
    assert CV_ART5 in {e["clause_ver_id"] for e in state.evidence}
    assert state.tool_log[-1].by == "code"
    assert state.research[-1]["new"]
    assert kb.calls  # the same tool code (search_clauses impl)


def test_research_stops_on_a_used_query_and_on_the_budget() -> None:
    tools, _, _ = corpus_tools()
    state = _state(CV_NEW)
    assert not research(state, tools, Q)  # the plan's own query
    assert state.research[-1]["skipped"] == "same_query"
    assert not research(state, tools, "   ")
    assert research(state, tools, "청정 구역")
    assert research(state, tools, "품질 점검 분기")
    assert not research(state, tools, "세 번째 검색")
    assert state.research[-1]["skipped"] == "budget"


def test_two_judges_two_research_and_no_judge_after_the_last() -> None:
    tools, _, _ = corpus_tools()
    state = _state(CV_NEW)
    state.search_trace = [_trace("kb")]
    llm = ScriptLLM(
        evaluate=[
            verdict(False, ["청정 구역 점검"], followup="청정 구역 점검 기록"),
            verdict(False, ["다른 것"], followup="무시되는 검색어"),
            verdict(True),  # never asked: no judge after the last re-search (D-102)
        ]
    )
    check = run_evaluate(state, llm, CFG, tools)
    assert check.passed
    assert [n for n, _ in llm.calls] == ["evaluate", "evaluate"]
    done = [r["query"] for r in state.research if not r.get("skipped")]
    assert done == ["청정 구역 점검 기록", "청정 구역 점검"]  # second from the first missing[]
    assert len(llm.queues["evaluate"]) == 1
    assert state.budget.llm_calls == 2


def test_sufficient_first_judge_means_no_research() -> None:
    tools, _, _ = corpus_tools()
    state = _state(CV_NEW)
    llm = ScriptLLM(evaluate=[verdict(True)])
    run_evaluate(state, llm, CFG, tools)
    assert state.research == []
    assert state.reason_hint is None


def test_repeated_followup_ends_the_loop_and_keeps_the_reason() -> None:
    tools, _, _ = corpus_tools()
    state = _state(CV_NEW)
    llm = ScriptLLM(evaluate=[verdict(False, ["x"], followup=Q, reason="no_evidence")])
    run_evaluate(state, llm, CFG, tools)
    assert len(llm.calls) == 1
    assert state.research == [{"query": Q, "skipped": "same_query"}]
    assert state.reason_hint == "no_evidence"


def test_missing_agency_is_researched_by_code_then_checked_again() -> None:
    tools, _, _ = corpus_tools()
    p = plan("equipment 점검 기록", question_type="agency_compare")
    p["filters"]["agency"] = ["MFDS", "FDA"]
    state = _state(CV_ART5, plan=p)
    llm = ScriptLLM(evaluate=[verdict(True)])
    check = run_evaluate(state, llm, CFG, tools)
    assert check.passed
    assert state.research[0]["agency"] == "FDA"
    assert CV_FDA in {e["clause_ver_id"] for e in state.evidence}
    assert [e["rule"] for e in state.evaluations if e["by"] == "code"] == ["agency_compare"] * 2


def test_failed_check_without_a_remedy_sets_the_reason_and_skips_the_judge() -> None:
    tools, _, _ = corpus_tools()
    state = _state(CV_NEW, plan=plan(Q, question_type="revision_history"))
    state.returned.pop(CV_OLD, None)
    llm = ScriptLLM()
    check = run_evaluate(state, llm, CFG, tools)
    assert not check.passed
    assert state.reason_hint == "version_not_found"
    assert llm.calls == []
