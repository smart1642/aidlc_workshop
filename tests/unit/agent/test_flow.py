"""The P06 driver end to end on the fake corpus (09 1.1 · 5.2 · 6): event order, end events,
the cannot_answer ladder, and the SSE fixtures in contracts/examples/sse/."""

from __future__ import annotations

import itertools
import json
import os
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from agent import events as sse
from agent.flow import decide_reason, run
from agent.service import answer
from rqa_common.errors import UnavailableError
from tests.unit.agent.conftest import (
    CV_NEW,
    CV_OLD,
    QUERY_ID,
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

SSE_DIR = REPO_ROOT / "contracts" / "examples" / "sse"
SCHEMA = json.loads((REPO_ROOT / "contracts" / "sse_events.schema.json").read_text("utf-8"))
COMPOSE = json.loads((REPO_ROOT / "contracts" / "compose_output.schema.json").read_text("utf-8"))
OK_ORDER = [
    ("stage", "query", "start"),
    ("meta", None, None),
    ("stage", "query", "done"),
    ("stage", "router", "start"),
    ("stage", "router", "done"),
    ("stage", "evaluate", "start"),
    ("stage", "evaluate", "done"),
    ("stage", "compose", "start"),
    ("stage", "compose", "done"),
    ("stage", "verify", "start"),
    ("stage", "verify", "done"),
    ("final", None, None),
]


def _shape(events: list[dict[str, Any]]) -> list[tuple[Any, Any, Any]]:
    return [(e["type"], e.get("node"), e.get("status")) for e in events]


def _ask(question: str, as_of: str | None = None, **kw: Any) -> list[dict[str, Any]]:
    wiring, _, _ = fixed_wiring(**kw)
    out: list[dict[str, Any]] = []
    run(make_request(question, as_of), wiring.deps, out.append)
    return out


def _check_schema(events: list[dict[str, Any]]) -> None:
    validator = jsonschema.Draft202012Validator(SCHEMA)
    for event in events:
        errors = list(validator.iter_errors(event))
        assert not errors, (event["type"], errors[0].message)


class StepClock:
    """Monotonic clock that moves `step` seconds per reading."""

    def __init__(self, step: float) -> None:
        self.counter = itertools.count()
        self.step = step

    def __call__(self) -> float:
        return next(self.counter) * self.step


class BrokenSql:
    """A Sql whose every read fails as a retryable outage."""

    def query(self, sql: str, params: Any = None) -> Any:
        raise UnavailableError("database is resuming")

    def execute(self, sql: str, params: Any = None) -> int:
        raise UnavailableError("database is resuming")


def _broken_case() -> list[dict[str, Any]]:
    wiring, _, _ = fixed_wiring()
    wiring.deps.tools.deps.sql = BrokenSql()  # type: ignore[assignment]
    out: list[dict[str, Any]] = []
    run(make_request("제12조의2에 따른 중대한 일탈 보고 기준은?"), wiring.deps, out.append)
    return out


CASES = {
    "ok": lambda: _ask("제12조의2에 따른 중대한 일탈 보고 기준은?"),
    "out_of_scope": lambda: _ask("오늘 서울 날씨 어때?"),
    "no_evidence": lambda: _ask("우주선 연료 탱크 용접 규격"),
    "abort": lambda: _ask("제12조의2에 따른 중대한 일탈 보고 기준은?", clock=StepClock(30.0)),
    "error": _broken_case,
}


def test_ok_order_and_final_contract() -> None:
    events = _ask("제12조의2에 따른 중대한 일탈 보고 기준은?")
    assert _shape(events) == OK_ORDER
    _check_schema(events)
    final = events[-1]
    assert final["cannot_answer"] is False
    assert [c["clause_ver_id"] for c in final["citations"]] == [CV_NEW]
    assert final["citations"][0]["valid_to"] == "9999-12-31"
    body = {k: v for k, v in final.items() if k not in ("type", "confidence", "low_evidence")}
    body["schema_version"] = "1.0"
    body.pop("candidates")
    jsonschema.validate(body, COMPOSE)
    assert events[1]["as_of_source"] == "default"
    assert events[4]["tool_calls"] >= 1


def test_out_of_scope_skips_four_nodes() -> None:
    events = _ask("오늘 서울 날씨 어때?")
    stages = [(e["node"], e.get("status")) for e in events if e["type"] == "stage"][2:]
    assert stages == [(n, "skip") for n in ("router", "evaluate", "compose", "verify")]
    assert events[-1]["cannot_answer_reason"] == "out_of_scope"
    _check_schema(events)


def test_no_evidence_without_hits() -> None:
    events = _ask("우주선 연료 탱크 용접 규격")
    assert events[-1]["cannot_answer_reason"] == "no_evidence"
    assert ("stage", "compose", "skip") in _shape(events)


def test_question_date_picks_the_old_version() -> None:
    events = _ask("2022년 3월 기준 제12조의2 중대한 일탈 보고 기준은?")
    meta = events[1]
    assert meta["as_of_source"] == "question"
    assert meta["as_of"] == "2022-03-31"
    final = events[-1]
    assert [c["clause_ver_id"] for c in final["citations"]] == [CV_OLD]


def test_request_as_of_wins_over_the_question() -> None:
    events = _ask("제12조의2 중대한 일탈 보고 기준은?", as_of="2022-01-15")
    assert events[1]["as_of_source"] == "request"
    assert events[-1]["citations"][0]["clause_ver_id"] == CV_OLD


def test_version_not_found_before_any_version() -> None:
    events = _ask("2015년 제12조의2 중대한 일탈 보고 기준은?")
    final = events[-1]
    assert final["cannot_answer_reason"] == "version_not_found"
    assert final["candidates"]
    _check_schema(events)


def test_revision_question_cites_both_versions() -> None:
    events = _ask("제12조의2 중대한 일탈 보고 기준의 개정 이력은?")
    ids = {c["clause_ver_id"] for c in events[-1]["citations"]}
    assert ids == {CV_NEW, CV_OLD}


def test_abort_has_one_end_event() -> None:
    events = _ask("제12조의2에 따른 중대한 일탈 보고 기준은?", clock=StepClock(30.0))
    assert events[-1] == {"type": "abort", "reason": "time_limit"}
    assert sum(1 for e in events if e["type"] in sse.END_TYPES) == 1


def test_retryable_tool_error_ends_with_error_event() -> None:
    events = _broken_case()
    end = events[-1]
    assert end["type"] == "error"
    assert end["retryable"] is True
    assert end["detail"] == "tool_unavailable"
    _check_schema(events)


def test_unexpected_exception_becomes_internal_error() -> None:
    llm = ScriptLLM(query=[ValueError("boom")] * 3)
    deps = script_deps(llm)
    deps.models = None  # deps.models.get fails inside the flow
    out: list[dict[str, Any]] = []
    run(make_request("질문입니다"), deps, out.append)
    assert out[-1]["type"] == "error"
    assert out[-1]["detail"] == "internal"
    assert out[-1]["retryable"] is False


def test_refused_plan_ends_with_guardrail() -> None:
    llm = ScriptLLM(query=[{"_stop_reason": "refusal"}])
    out: list[dict[str, Any]] = []
    run(make_request("위험한 질문"), script_deps(llm), out.append)
    assert out[-1]["cannot_answer_reason"] == "guardrail"
    assert [e["status"] for e in out if e["type"] == "stage"][-3:] == ["skip"] * 3


def test_impact_question_is_downgraded_with_a_note() -> None:
    q = "제5조 청정 구역 점검 변경의 영향은?"
    llm = ScriptLLM(
        query=[plan(q, question_type="impact")],
        router=[
            tool_use("search_clauses", {"query": "청정 구역 점검"}),
            end_turn('{"used": ["MFDS/MFDS-GMP-REG/제5조@2021-03-01"]}'),
        ],
        compose=[
            {
                "answer": "청정 구역은 정기적으로 점검합니다 [1].",
                "citations": [
                    {
                        "n": 1,
                        "clause_ver_id": "MFDS/MFDS-GMP-REG/제5조@2021-03-01",
                        "quote": "제조소의 청정 구역은 정기적으로 점검하고",
                    }
                ],
                "cannot_answer": False,
                "cannot_answer_reason": None,
            }
        ],
    )
    out: list[dict[str, Any]] = []
    run(make_request(q), script_deps(llm, first_phase_tools()), out.append)
    final = out[-1]
    assert final["question_type"] == "clause_search"
    assert final["answer"].endswith("영향도 분석은 아직 지원하지 않습니다.")


def test_decide_reason_ladder() -> None:
    llm = ScriptLLM()
    deps = script_deps(llm)
    state = new_state(refused=True)
    assert decide_reason(state, deps) == ("guardrail", [])
    state = new_state(as_of_source="question", as_of="2015-12-31")
    state.nearest_prior = [{"clause_ver_id": CV_OLD}]
    reason, cands = decide_reason(state, deps)
    assert reason == "version_not_found"
    assert cands[0]["clause_ver_id"] == CV_OLD
    state = new_state()
    state.budget.hit = "tool_calls"
    assert decide_reason(state, deps)[0] == "budget_exceeded"
    assert decide_reason(new_state(), deps)[0] == "no_evidence"


def test_service_writes_query_log_and_one_log_line(capsys: pytest.CaptureFixture[str]) -> None:
    wiring, sql, _ = fixed_wiring()
    out: list[dict[str, Any]] = []
    state = answer(make_request("제12조의2에 따른 중대한 일탈 보고 기준은?"), wiring, out.append)
    assert state.end_event is out[-1]
    assert len(sql.inserted) == 1
    row = sql.inserted[0]
    assert row["id"] == QUERY_ID
    assert row["citations"]["items"][0]["clause_ver_id"] == CV_NEW
    assert set(row["model_cfg"]) == {"query", "router", "evaluate", "compose"}
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    assert [x for x in lines if x.get("event") == "request"]


def _render(name: str) -> str:
    events = CASES[name]()
    return "".join(sse.frame(e) for e in events)


@pytest.mark.parametrize("name", sorted(CASES))
def test_sse_fixtures_match(name: str) -> None:
    path: Path = SSE_DIR / (name + ".txt")
    text = _render(name)
    if os.environ.get("RQA_REGEN_SSE"):
        path.write_text(text, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == text
    parsed = sse.parse(text)
    assert sum(1 for e in parsed if e["type"] in sse.END_TYPES) == 1
    assert parsed[-1]["type"] in sse.END_TYPES


def test_parse_rejects_a_mismatched_event_name() -> None:
    with pytest.raises(ValueError, match="differ"):
        sse.parse('event: final\ndata: {"type": "meta"}\n\n')
    assert sse.parse(": ping\n\n") == []
