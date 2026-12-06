"""LLM grading: parsing, one retry, error counting, the prompt lock (12-eval.md 5, 15 4.8)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import judge as J
from rqa_common.adapters.fake import FakeLLM
from rqa_common.errors import ConfigError, ThrottledError

OK = {"correctness": 2, "groundedness": 1, "unsupported_claims": [], "rationale": "fine"}
ITEM = {
    "type": "clause_search",
    "q_ko": "질문",
    "q_en": "Q",
    "reference_answer": "답",
    "gold": [{"quote": "지체 없이"}],
}
ACTUAL = {"answer": "지체 없이 보고 [1].", "citations": [{"clause_ver_id": "x"}]}


def test_parse_grade_accepts_only_the_schema() -> None:
    assert J.parse_grade({**OK, "_usage": {}, "_stop_reason": "tool_use"}) == OK
    assert J.parse_grade({**OK, "correctness": 1.5}) is None
    assert J.parse_grade({**OK, "correctness": 3}) is None
    assert J.parse_grade({**OK, "groundedness": True}) is None
    assert J.parse_grade({**OK, "extra": 1}) is None
    assert J.parse_grade({k: v for k, v in OK.items() if k != "rationale"}) is None
    assert J.parse_grade({**OK, "rationale": "x" * 201}) is None
    assert J.parse_grade({**OK, "unsupported_claims": [1]}) is None
    assert J.parse_grade({**OK, "_stop_reason": "max_tokens"}) is None
    assert J.parse_grade("not json") is None


def test_grade_ok_and_input_shape() -> None:
    llm = FakeLLM().script("grader", OK)
    judge = J.Judge(llm, max_tokens=500)
    grade = judge.grade(ITEM, ACTUAL, ["x" * 5000], lang="ko")
    assert grade == J.Grade(scores=OK, attempts=1)
    call = llm.calls[0]
    body = json.loads(call.args["messages"][0]["content"][0]["text"])
    assert body["question"] == "질문"
    assert body["gold_quotes"] == ["지체 없이"]
    assert len(body["cited_texts"][0]) == J.CITED_MAX_CHARS
    assert call.args["schema"] == J.SCHEMA
    assert "temperature" not in json.dumps(call.args)
    assert J.grader_input(ITEM, ACTUAL, [], "en")["question"] == "Q"


def test_broken_result_is_retried_once_then_counted() -> None:
    llm = FakeLLM().script("grader", {**OK, "correctness": 7}, OK)
    assert J.Judge(llm).grade(ITEM, ACTUAL, []).attempts == 2
    llm = FakeLLM().script("grader", {"oops": 1}, {"oops": 2}, OK)
    grade = J.Judge(llm).grade(ITEM, ACTUAL, [])
    assert grade.scores is None
    assert grade.error == "schema"
    assert len(llm.calls) == 2


def test_llm_error_counts_as_judge_error() -> None:
    class Throttled:
        def structured(self, *a: Any, **k: Any) -> dict[str, Any]:
            raise ThrottledError("slow down")

    grade = J.Judge(Throttled()).grade(ITEM, ACTUAL, [])  # type: ignore[arg-type]
    assert grade.scores is None
    assert grade.error == "THROTTLED"


def test_needs_model_and_error_rate() -> None:
    assert J.needs_model(ITEM, ACTUAL)
    assert not J.needs_model({"type": "no_answer"}, ACTUAL)
    assert not J.needs_model(ITEM, {"cannot_answer": True})
    assert not J.needs_model(ITEM, {"error": "time_limit"})
    assert J.error_rate_ok(1, 10, 0.1)
    assert not J.error_rate_ok(2, 10, 0.1)
    assert J.error_rate_ok(0, 0, 0.1)


def test_prompt_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prompt = J.load_prompt()
    assert prompt.version == "grader@1"
    assert not prompt.text.startswith("<!--")
    assert "correctness" in prompt.text
    (tmp_path / "grader.md").write_text("<!-- x -->\nchanged\n", encoding="utf-8")
    (tmp_path / "versions.lock").write_text(
        json.dumps({"grader.md": {"version": "grader@1", "sha256": "sha256:0"}}), "utf-8"
    )
    monkeypatch.setattr(J, "PROMPT_DIR", tmp_path)
    J.load_prompt.cache_clear()
    try:
        with pytest.raises(ConfigError, match="changed without a new version"):
            J.load_prompt()
    finally:
        J.load_prompt.cache_clear()


def test_rule_grader() -> None:
    fake = J.RuleGrader()
    judge = J.Judge(fake)
    assert judge.grade(ITEM, ACTUAL, ["지체 없이 보고한다"]).scores["groundedness"] == 2
    assert judge.grade(ITEM, {"answer": "다른 답"}, []).scores == {
        "correctness": 1,
        "groundedness": 0,
        "unsupported_claims": [],
        "rationale": "rule-based fake grader",
    }
    assert judge.grade(ITEM, ACTUAL, ["무관한 글"]).scores["groundedness"] == 1
    with pytest.raises(ConfigError):
        fake.converse("grader", [])
