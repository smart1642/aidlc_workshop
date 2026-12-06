"""Q12 evidence on the fake corpus (09 9 · 수용 기준, D-058 · D-083 · D-102): the three question
types and a time query get cited answers through the 6-node graph, the no-answer item refuses,
re-search and judge stay within their caps (trace), the new abort reasons, the review node, and
`--record` / `--replay` through the evaluate node."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest

import agent.flow as flow_mod
from agent import cli, review
from agent.flow import Abort, compose_node, run
from agent.service import answer
from agent.state import Limits
from tests.unit.agent.conftest import (
    CV_ART5,
    CV_FDA,
    CV_NEW,
    CV_OLD,
    ScriptLLM,
    end_turn,
    first_phase_tools,
    fixed_wiring,
    make_request,
    new_state,
    plan,
    script_deps,
    tool_use,
)
from tests.unit.helpers import REPO_ROOT

SSE = json.loads((REPO_ROOT / "contracts" / "sse_events.schema.json").read_text("utf-8"))
VALIDATOR = jsonschema.Draft202012Validator(SSE)
SUFFICIENT = {"sufficient": True, "missing": [], "followup_query": None, "reason": None}


def _ask(question: str, as_of: str | None = None) -> tuple[list[dict[str, Any]], Any]:
    wiring, _sql, _ = fixed_wiring()
    out: list[dict[str, Any]] = []
    state = run(make_request(question, as_of), wiring.deps, out.append)
    for event in out:
        assert not list(VALIDATOR.iter_errors(event)), event
    assert sum(1 for e in out if e["type"] in ("final", "abort", "error")) == 1
    return out, state


def _cited(events: list[dict[str, Any]]) -> list[str]:
    final = events[-1]
    assert final["type"] == "final"
    assert final["cannot_answer"] is False
    return [c["clause_ver_id"] for c in final["citations"]]


@pytest.mark.parametrize(
    ("question", "as_of", "qtype", "expected"),
    [
        ("제12조의2에 따른 중대한 일탈 보고 기준은?", None, "clause_search", {CV_NEW}),
        (
            "제12조의2 중대한 일탈 보고 기준의 개정 이력은?",
            None,
            "revision_history",
            {CV_NEW, CV_OLD},
        ),
        ("FDA equipment 점검 기록 기준을 MFDS와 비교", None, "agency_compare", {CV_ART5, CV_FDA}),
        ("2022년 3월 기준 제12조의2 중대한 일탈 보고 기준은?", None, "clause_search", {CV_OLD}),
    ],
    ids=["clause_search", "revision_history", "agency_compare", "time_query"],
)
def test_three_types_and_a_time_query_get_cited_answers(
    question: str, as_of: str | None, qtype: str, expected: set[str]
) -> None:
    events, state = _ask(question, as_of)
    assert set(_cited(events)) == expected
    assert events[-1]["question_type"] == qtype
    nodes = [e["node"] for e in events if e["type"] == "stage" and e["status"] == "start"]
    assert nodes == ["query", "router", "evaluate", "compose", "verify"]
    # trace: judge <= 2 calls, re-search <= 2 and done by code (D-102)
    judges = [e for e in state.evaluations if e["by"] == "llm"]
    assert 1 <= len(judges) <= 2
    assert len([r for r in state.research if not r.get("skipped")]) <= 2
    assert all(t.by == "code" for t in state.tool_log if t.tool == "search_clauses" and
               t.args.get("query") in {r["query"] for r in state.research})  # fmt: skip


def test_no_answer_item_refuses() -> None:
    events, _ = _ask("우주선 연료 탱크 용접 규격")
    assert events[-1]["cannot_answer"] is True
    assert events[-1]["cannot_answer_reason"] == "no_evidence"


def test_research_runs_by_code_and_the_answer_cites_what_it_found() -> None:
    q = "청정 구역 점검 기준"
    llm = ScriptLLM(
        query=[plan(q)],
        router=[
            tool_use("search_clauses", {"query": "중대한 일탈 보고"}),
            end_turn(json.dumps({"used": [CV_NEW]})),
        ],
        evaluate=[
            {
                "sufficient": False,
                "missing": ["청정 구역"],
                "followup_query": "청정 구역 정기 점검",
                "reason": None,
            },
            SUFFICIENT,
        ],
        compose=[
            {
                "answer": "청정 구역은 정기적으로 점검합니다 [1].",
                "citations": [
                    {
                        "n": 1,
                        "clause_ver_id": CV_ART5,
                        "quote": "제조소의 청정 구역은 정기적으로 점검하고",
                    }
                ],
                "cannot_answer": False,
                "cannot_answer_reason": None,
            }
        ],
    )
    out: list[dict[str, Any]] = []
    state = run(make_request(q), script_deps(llm), out.append)
    assert _cited(out) == [CV_ART5]
    assert [n for n, _ in llm.calls] == ["query", "router", "router", "evaluate", "evaluate",
                                         "compose"]  # fmt: skip
    assert state.research[0]["query"] == "청정 구역 정기 점검"
    assert state.budget.tool_calls == 1  # the re-search is not a router tool call
    assert state.budget.llm_calls == 6


def test_token_budget_aborts(monkeypatch: pytest.MonkeyPatch) -> None:
    base = Limits.from_thresholds()
    tight = Limits(**{**base.__dict__, "max_tokens_total": 10})
    monkeypatch.setattr(flow_mod.Limits, "from_thresholds", classmethod(lambda cls, t=None: tight))
    events, state = _ask("제12조의2에 따른 중대한 일탈 보고 기준은?")
    assert events[-1] == {"type": "abort", "reason": "token_budget"}
    assert state.budget.hit == "token_budget"
    assert ("router", "start") not in [(e.get("node"), e.get("status")) for e in events]


def test_compose_without_llm_calls_left_aborts() -> None:
    state = new_state(evidence=[{"clause_ver_id": CV_NEW, "record": {}, "body": "x"}])
    state.budget.llm_calls = state.budget.limits.max_llm_calls
    with pytest.raises(Abort) as info:
        compose_node(state, script_deps(ScriptLLM()))
    assert info.value.reason == "llm_calls"
    assert state.budget.hit == "llm_calls"


def test_graph_limit_without_an_end_becomes_an_internal_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = Limits.from_thresholds()
    tight = Limits(**{**base.__dict__, "max_node_executions": 2})
    monkeypatch.setattr(flow_mod.Limits, "from_thresholds", classmethod(lambda cls, t=None: tight))
    events, _ = _ask("제12조의2에 따른 중대한 일탈 보고 기준은?")
    assert events[-1]["type"] == "error"
    assert events[-1]["detail"] == "internal"


def test_impact_is_downgraded_without_compare_versions() -> None:
    q = "제5조 청정 구역 점검 변경의 영향은?"
    llm = ScriptLLM(
        query=[plan(q, question_type="impact")],
        router=[end_turn('{"used": []}')],
    )
    out: list[dict[str, Any]] = []
    state = run(make_request(q), script_deps(llm, first_phase_tools()), out.append)
    assert state.plan is not None
    assert state.plan["impact_downgraded"] is True
    assert state.question_type == "clause_search"


# --- review node (D-053) -------------------------------------------------------------------------


def _low_edge_chain(monkeypatch: pytest.MonkeyPatch, sql: Any) -> None:
    chain = sql._chain

    def low(p: Any) -> list[dict[str, Any]]:
        rows = chain(p)
        for row in rows:
            if row["edge_confidence"] is not None:
                row["edge_confidence"] = 0.5
        return rows

    monkeypatch.setattr(sql, "_chain", low)


def test_revision_answer_with_a_low_edge_puts_one_review_item(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wiring, sql, _ = fixed_wiring()
    _low_edge_chain(monkeypatch, sql)
    out: list[dict[str, Any]] = []
    request = make_request("제12조의2 중대한 일탈 보고 기준의 개정 이력은?")
    state = answer(request, wiring, out.append)
    assert out[-1]["type"] == "final"
    assert out[-1]["cannot_answer"] is False
    assert len(state.review_ids) == 1
    row = sql.reviews[state.review_ids[0]]
    assert (row["kind"], row["reason"], row["run_id"]) == (
        "revision",
        review.REASON_REVISION,
        "qa-2026-03-01",
    )
    assert row["payload"]["target"] == request.query_id
    assert row["id"] == review.item_id("revision", request.query_id, "qa-2026-03-01")
    # the same (kind, target, reason) again: ON CONFLICT DO NOTHING
    again = run(request, wiring.deps, lambda e: None)
    assert again.review_ids == [row["id"]]
    assert len(sql.reviews) == 1


def test_review_failure_never_changes_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    wiring, sql, _ = fixed_wiring()
    _low_edge_chain(monkeypatch, sql)

    def broken(statement: str, params: Any = None) -> int:
        raise RuntimeError("database is gone")

    monkeypatch.setattr(sql, "execute", broken)
    out: list[dict[str, Any]] = []
    state = run(
        make_request("제12조의2 중대한 일탈 보고 기준의 개정 이력은?"), wiring.deps, out.append
    )
    assert out[-1]["type"] == "final"
    assert out[-1]["cannot_answer"] is False
    assert state.review_ids == []


def test_review_items_rules() -> None:
    state = new_state(plan=plan("q", question_type="impact"))
    state.final = {
        "type": "final",
        "cannot_answer": False,
        "citations": [{"clause_ver_id": CV_ART5}],
    }
    assert review.items(state) == []  # no compare_versions result yet
    state.compare_results = [{"change_class": "editorial"}, {"change_class": "substantive"}]
    rows = review.items(state)
    assert [(r["kind"], r["impact"]) for r in rows] == [("impact", "high")]
    state.final["cannot_answer"] = True
    assert review.items(state) == []
    assert review.write(None, state) == []


# --- record / replay through the evaluate node ---------------------------------------------------


def _cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(argv), out, err)
    return code, out.getvalue(), err.getvalue()


def test_record_then_replay_keeps_the_graph_run(tmp_path: Path) -> None:
    rec = tmp_path / "q12.jsonl"
    question = "FDA equipment 점검 기록 기준을 MFDS와 비교"
    code, out, err = _cli("ask", question, "--fake", "--record", str(rec))
    assert code == 0
    lines = [json.loads(x) for x in rec.read_text("utf-8").splitlines()]
    assert [x["method"] for x in lines if x["port"] == "llm"] == [
        "structured",
        "converse",
        "converse",
        "structured",
        "structured",
    ]  # query, router x2, evaluate, compose
    code2, out2, err2 = _cli("ask", question, "--replay", str(rec))
    assert code2 == 0
    assert json.loads(out2)["citations"] == json.loads(out)["citations"]
    stages = [x for x in err2.splitlines() if x.startswith('{"type": "stage"')]
    assert stages == [x for x in err.splitlines() if x.startswith('{"type": "stage"')]


def test_impact_question_answers_with_compare_versions_and_one_review_item() -> None:
    """Q13 acceptance on the fake wiring: an impact question is no longer downgraded, the router
    calls compare_versions (substantive change 2021 -> 2024) and review gets one `impact` row."""
    wiring, sql, _ = fixed_wiring()
    out: list[dict[str, Any]] = []
    request = make_request("제12조의2 중대한 일탈 보고 기준 개정이 우리 공정에 주는 영향은?")
    state = answer(request, wiring, out.append)
    assert state.plan is not None
    assert state.plan["question_type"] == "impact"
    assert "impact_downgraded" not in state.plan
    tools = [t.tool for t in state.tool_log]
    assert "compare_versions" in tools
    assert any(c["change_class"] == "substantive" for c in state.compare_results)
    assert out[-1]["type"] == "final"
    assert out[-1]["cannot_answer"] is False
    assert len(state.review_ids) == 1
    row = sql.reviews[state.review_ids[0]]
    assert (row["kind"], row["impact"]) == ("impact", "high")
