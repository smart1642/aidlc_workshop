"""eval.rerank_compare: r@5 before / after rerank and the rerank_fallback ratio on fake data
(Q11 evidence path, D-132). No model, KB or AWS call."""

from __future__ import annotations

import io
import json
import sys
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from agent.retrieve import retrieve_for_plan
from eval import rerank_compare as RC
from rqa_common.adapters.fake import FakeRerank, FakeSql, FakeVectorSearch
from tests.unit.helpers import REPO_ROOT
from tests.unit.tools.rows import clause_row
from tools.common import ToolDeps
from tools.run import call_tool

SAMPLE = REPO_ROOT / "tests" / "unit" / "fixtures" / "qa_sample.jsonl"
Q = "청정 구역의 미립자 기준"
# six documents, the gold one last in KB order: only rerank brings it into the top 5
ROWS = [
    clause_row("2024-08-01", key="EMA/DOC-" + str(n) + "/4.1", doc_id="DOC-" + str(n), source="EMA")
    for n in range(6)
]
TEXT = {r["clause_ver_id"]: "문서 " + r["doc_id"] + " 본문" for r in ROWS}
GOLD_CVID = ROWS[5]["clause_ver_id"]
TEXT[GOLD_CVID] = "청정 구역의 미립자 기준은 등급별로 정한다"


class StubAgent:
    """The parts of eval.run_qa.LocalAgent that compare() uses, over fake ports."""

    def __init__(self) -> None:
        hits = [
            {
                "text": TEXT[r["clause_ver_id"]],
                "score": 0.9 - n * 0.1,
                "metadata": {"clause_ver_id": r["clause_ver_id"], "piece_no": 1},
            }
            for n, r in enumerate(ROWS)
        ]
        sql = (
            FakeSql()
            .on_query(r"lifecycle' = 'withdrawn'", [])
            .on_query(r"clause_ver_id = ANY\(:ids", ROWS)
        )
        deps = ToolDeps(
            sql=sql, kb=FakeVectorSearch().script(None, hits), today=lambda: date(2026, 12, 6)
        )
        self.wiring = SimpleNamespace(deps=SimpleNamespace(tools=SimpleNamespace(deps=deps)))
        self.deps = deps

    def plan(self, question: str, as_of: str | None) -> dict[str, Any]:
        if question == "boom":
            from rqa_common.errors import ThrottledError

            raise ThrottledError("slow")
        return {"queries": {"ko": question}, "sub_questions": [{"text": question}], "filters": {}}

    def retrieve(
        self, plan: Mapping[str, Any], as_of: str | None, top_k: int, *, call: Any = None
    ) -> tuple[list[str], dict[str, Any]]:
        def plain(name: str, args: Mapping[str, Any]) -> dict[str, Any]:
            return call_tool(name, args, self.deps, for_llm=False)

        items = retrieve_for_plan(plan, {}, call=call or plain, rrf_k=60, top_k=top_k)
        return [str(i["clause_ver_id"]) for i in items[:top_k]], {}

    def clause_text(self, cvid: str) -> dict[str, Any] | None:
        return {"text": TEXT[cvid]} if cvid in TEXT else None


def _item(qid: str = "R01", question: str = Q) -> dict[str, Any]:
    return {
        "qid": qid,
        "type": "clause_search",
        "q_ko": question,
        "q_en": "particle limits",
        "gold": [{"doc": "DOC-5", "quote": "미립자 기준은 등급별로", "locator": "clause"}],
        "status": "verified",
        "split": "dev",
    }


def test_rerank_lifts_r5_and_records_the_candidates() -> None:
    agent = StubAgent()
    rerank = FakeRerank().script({GOLD_CVID: 0.97})
    result = RC.compare(agent, [_item()], rerank)
    s = result.summary()
    assert (s["r5_before"], s["r5_after"], s["r5_delta"]) == (0.0, 1.0, 1.0)
    assert s["candidate_recall"] == 1.0  # the gold was among the 6 candidates before rerank
    assert s["candidates_mean"] == 6
    assert (s["rerank_calls"], s["rerank_fallbacks"], s["rerank_fallback_ratio"]) == (1, 0, 0.0)
    row = result.rows[0]
    assert GOLD_CVID not in row.before
    assert row.after[0] == GOLD_CVID
    assert agent.deps.rerank is None  # restored after the run


def test_fallback_ratio_and_item_errors() -> None:
    agent = StubAgent()
    rerank = RC.OverlapRerank(fail_every=2)
    items = [_item("R01"), _item("R02", "다른 질문"), _item("R03", "boom")]
    result = RC.compare(agent, items, rerank)
    s = result.summary()
    assert (s["n_items"], s["n_errors"]) == (2, 1)
    assert (s["rerank_calls"], s["rerank_fallbacks"], s["rerank_fallback_ratio"]) == (2, 1, 0.5)
    assert result.rows[1].after == result.rows[1].before  # fallback: KB order
    assert result.rows[2].error == "THROTTLED"
    assert rerank.n_calls == 3  # R01 once, R02 twice (first try + retry)


def test_empty_population_gives_nulls() -> None:
    s = RC.Comparison().summary()
    assert (s["n_items"], s["r5_before"], s["r5_delta"], s["rerank_fallback_ratio"]) == (
        0,
        None,
        None,
        None,
    )


def test_overlap_rerank_scores_word_overlap() -> None:
    rr = RC.OverlapRerank()
    out = rr.top(
        "청정 구역 기준",
        [{"id": "a", "text": "기준 없음"}, {"id": "b", "text": "청정 구역 기준"}],
        2,
    )
    assert [(c["id"], c["score"]) for c in out] == [("b", 1.0), ("a", 0.333333)]
    assert rr.top("", [{"id": "a", "text": "x"}], 1)[0]["score"] == 0.0


def test_scored_items_keep_verified_answerable_clause_items() -> None:
    rows = [
        _item("A"),
        {**_item("B"), "status": "draft"},
        {**_item("C"), "type": "no_answer"},
        {**_item("D"), "gold": [{"doc": "DOC-1", "locator": "doc_meta"}]},
    ]
    assert [i["qid"] for i in RC.scored_items(rows, "all")] == ["A"]


def test_cli_fake_run_on_the_sample(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(REPO_ROOT)
    out = io.StringIO()
    target = tmp_path / "cmp.json"
    monkeypatch.setattr(RC.G, "inside", lambda p, root=None: Path(p))
    code = RC.main(
        ["--golden", str(SAMPLE), "--fake", "--fail-every", "3", "--out", str(target)], out=out
    )
    assert code == 0
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["summary"]["n_items"] >= 5
    assert data["summary"]["rerank_fallbacks"] >= 1
    assert "rerank_fallback" in out.getvalue()
    out = io.StringIO()
    assert RC.main(["--golden", str(SAMPLE), "--fake"], out=out) == 0
    assert '"summary"' in out.getvalue()


def test_cli_usage_errors(capsys: pytest.CaptureFixture[str]) -> None:
    assert RC.main(["--golden", str(SAMPLE), "--fake", "--fail-every", "-1"]) == 2
    assert RC.main(["--golden", "no/such/file.jsonl", "--fake"]) == 2
    assert "rerank_compare" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        RC.main(["--golden", str(SAMPLE)])  # --fake or --aws is required
