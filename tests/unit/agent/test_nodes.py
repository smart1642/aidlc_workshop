"""query / compose nodes (09 1.1 steps 1 · 7, 4, 7, D-096): schema checks, one re-ask, refusal,
filter values from config only, code-filled compose fields."""

from __future__ import annotations

from typing import Any

from agent.nodes import (
    allowed_values,
    clean_plan,
    compose_messages,
    fallback_plan,
    fill_compose,
    plan_model_schema,
    run_compose,
    run_query,
)
from rqa_common.errors import UnavailableError
from rqa_common.models import StaticModels
from tests.unit.agent.conftest import CV_ART5, ScriptLLM, new_state, plan

CFG = StaticModels().get("query")
RECORD = {
    "clause_key": "MFDS/MFDS-GMP-REG/제5조",
    "version_id": "2021-03-01",
    "valid_from": "2021-03-01",
    "valid_to": "9999-12-31",
    "doc_status": "final",
    "source_url": "https://example.org/a",
    "trust": "web_official",
    "agency": "MFDS",
    "section_path": ["제5조(청정 구역)"],
    "text": "제조소의 청정 구역은 정기적으로 점검하고 그 결과를 기록하여 보관하여야 한다.",
}
GOOD = {
    "answer": "정기 점검합니다 [1].",
    "citations": [{"n": 1, "clause_ver_id": CV_ART5, "quote": "청정 구역은 정기적으로 점검하고"}],
    "cannot_answer": False,
    "cannot_answer_reason": None,
}


def _with_evidence() -> Any:
    state = new_state("청정 구역 점검", plan=plan("청정 구역 점검"))
    state.evidence_cache[CV_ART5] = RECORD
    state.evidence.append({"clause_ver_id": CV_ART5, "record": RECORD, "body": RECORD["text"]})
    return state


def test_query_plan_is_cleaned_and_versioned() -> None:
    raw = plan(
        "q", filters={"agency": ["MFDS", "NOPE"], "doc_type": ["zzz"], "include_draft": False}
    )
    llm = ScriptLLM(query=[{**raw, "_usage": {"inputTokens": 5, "outputTokens": 2}}])
    state = run_query(new_state("q"), llm, CFG)
    assert state.plan["schema_version"] == "1.0"
    assert state.plan["filters"]["agency"] == ["MFDS"]
    assert state.plan["filters"]["doc_type"] is None
    assert state.budget.tokens_in == 5
    assert state.prompt_versions["query"] == "query@2"


def test_query_schema_violation_is_asked_again_then_falls_back() -> None:
    llm = ScriptLLM(query=[{"question_type": "nope"}, UnavailableError("down")])
    state = run_query(new_state("제5조 기준"), llm, CFG)
    assert state.plan_failed
    assert state.plan == fallback_plan("제5조 기준")
    assert state.plan["clause_refs"] == ["제5조"]
    assert len(llm.calls) == 2


def test_query_max_tokens_then_success() -> None:
    llm = ScriptLLM(query=[{"_stop_reason": "max_tokens"}, plan("q")])
    state = run_query(new_state("q"), llm, CFG)
    assert not state.plan_failed
    assert state.budget.llm_calls == 2


def test_query_refusal_stops_at_once() -> None:
    llm = ScriptLLM(query=[{"_stop_reason": "refusal"}, plan("q")])
    state = run_query(new_state("q"), llm, CFG)
    assert state.refused
    assert len(llm.calls) == 1


def test_clean_plan_out_of_scope_both_ways() -> None:
    assert clean_plan(plan("q", out_of_scope=True))["question_type"] == "out_of_scope"
    assert clean_plan(plan("q", question_type="out_of_scope"))["out_of_scope"] is True
    sub = clean_plan(plan("q", sub_questions=[{"text": "a", "agency": "XX"}]))
    assert sub["sub_questions"][0]["agency"] is None


def test_plan_schema_and_allowed_values() -> None:
    schema = plan_model_schema()
    assert "schema_version" not in schema["properties"]
    assert "$id" not in schema
    agencies, types = allowed_values()
    assert "MFDS" in agencies
    assert "regulation" in types


def test_compose_fills_code_fields() -> None:
    state = _with_evidence()
    llm = ScriptLLM(compose=[GOOD])
    run_compose(state, llm, CFG)
    out = state.compose
    assert out["prompt_version"] == "compose@1"
    assert out["question_type"] == "clause_search"
    assert out["citations"][0]["version_id"] == "2021-03-01"
    assert out["citations"][0]["source_url"] == "https://example.org/a"


def test_compose_repeated_n_and_schema_break_are_asked_again() -> None:
    state = _with_evidence()
    dup = {**GOOD, "citations": GOOD["citations"] * 2}
    llm = ScriptLLM(compose=[dup, GOOD])
    run_compose(state, llm, CFG)
    assert state.compose is not None
    assert len(llm.calls) == 2
    state = _with_evidence()
    llm = ScriptLLM(compose=[{"answer": 1}, {"answer": 2}])
    run_compose(state, llm, CFG)
    assert state.compose is None


def test_compose_refusal_and_budget() -> None:
    state = _with_evidence()
    run_compose(state, ScriptLLM(compose=[{"_stop_reason": "refusal"}]), CFG)
    assert state.refused
    assert state.compose is None
    state = _with_evidence()
    state.budget.llm_calls = state.budget.limits.max_llm_calls
    llm = ScriptLLM()
    run_compose(state, llm, CFG)
    assert llm.calls == []
    assert state.budget.hit == "llm_calls"


def test_compose_messages_hold_evidence_and_deleted_citations() -> None:
    state = _with_evidence()
    text = compose_messages(state, [{"n": 2, "clause_ver_id": "x", "why": "quote"}])[0]["content"][
        0
    ]["text"]
    assert '<evidence-abcd1234 id="' + CV_ART5 + '" trust="web_official">' in text
    assert "valid_to: 9999-12-31" in text
    assert "section_path: 제5조(청정 구역)" in text
    assert '"why": "quote"' in text
    assert '"answer_lang": "ko"' in text


def test_fill_compose_rejects_a_contract_break() -> None:
    state = _with_evidence()
    bad = {**GOOD, "cannot_answer_reason": "made_up"}
    assert fill_compose(state, bad, "compose@1") is None
    state.plan = {**state.plan, "question_type": "unknown_type"}
    assert fill_compose(state, GOOD, "compose@1") is None
    state = _with_evidence()
    assert fill_compose(state, GOOD, "compose@1") is not None
