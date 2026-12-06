"""The Q16 report (12-eval.md 9.1, D-145 · D-146): graph and log metrics on hand-made rows,
language / type slices, the 4-cell rule, Wilson intervals, and the CLI over two fake runs."""

from __future__ import annotations

import io
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import report, run_qa
from rqa_common.errors import ConfigError
from tests.unit.helpers import REPO_ROOT

FIX = REPO_ROOT / "tests" / "unit" / "fixtures"
C = "MFDS/MFDS-GMP-REG/"
RUN_KO = "eval-qa-20260101T000000Z-abcdef1"
RUN_EN = "eval-qa-20260101T000001Z-abcdef1"


def _scores(**kw: Any) -> dict[str, Any]:
    base = {"answerable": True, "clause": True, "r5_strict": False, "r5_lenient": False}
    return {**base, **kw}


def _row(qid: str, q_type: str, actual: dict[str, Any], **kw: Any) -> dict[str, Any]:
    return {
        "q_id": qid,
        "q_type": q_type,
        "actual": actual,
        "scores": kw.pop("scores", _scores()),
        "router_ok": None,
        "all_agencies_cited": kw.pop("agencies", None),
        "passed": False,
    }


ROWS = [
    _row(
        "G01",
        "agency_compare",
        {
            "cited_paths": {
                C + "제1조@2021-03-01": [{"tool": "revision_chain"}],
                C + "제2조@2021-03-01": [{"tool": "search_clauses"}, {"tool": "revision_chain"}],
            },
            "tool_chars": {"search_clauses": 300, "revision_chain": 100},
            "tool_calls": [
                {"tool": "search_clauses", "by": "llm", "status": "ok", "n_items": 3},
                {"tool": "revision_chain", "by": "llm", "status": "ok", "n_items": 0},
            ],
            "n_tool_calls": 2,
        },
        scores=_scores(gold_cited=True),
        agencies=True,
    ),
    _row(
        "G02",
        "agency_compare",
        {
            "cited_paths": {C + "제3조@2021-03-01": [{"tool": "search_clauses"}]},
            "tool_chars": {"search_clauses": 200},
            "tool_calls": [
                {"tool": "search_clauses", "by": "llm", "status": "ok", "n_items": 0},
                {"tool": "get_clause", "by": "llm", "status": "error", "n_items": None},
            ],
            "n_tool_calls": 2,
            "rerank_calls": 2,
            "rerank_fallbacks": 1,
        },
        scores=_scores(gold_cited=False),
        agencies=False,
    ),
    # an error row and a no_answer row: outside the graph and log metrics
    _row("G03", "clause_search", {"error": "timeout", "tool_calls": [{"tool": "x"}]}),
    _row(
        "G04",
        "no_answer",
        {"cannot_answer": True, "tool_calls": [{"tool": "search_clauses", "status": "ok"}]},
        scores={"answerable": False, "clause": False, "cannot_answer": True},
    ),
]
GOLD = {"G01": {"as_of": "2023-01-01"}, "G02": {"as_of": "2022-01-01"}, "G03": {"as_of": None}}


def test_graph_metrics_hand_computed() -> None:
    g = report.graph_metrics(ROWS)
    # 3 citations, one first brought by a graph tool
    assert g["graph_cite_rate"] == pytest.approx(0.3333)
    # SUPERSEDES on a cited path in 1 of the 2 items with paths
    assert g["relation_use"] == {"SUPERSEDES": 0.5}
    # (100 / 400 + 0 / 200) / 2
    assert g["explore_token_ratio"] == 0.125
    assert g["graph_zero_rate"] == {"label:SUPERSEDES": 1.0, "tool:revision_chain": 1.0}
    assert g["denominators"] == {"citations": 3, "items_with_paths": 2, "items_with_tool_chars": 2}


def test_graph_metrics_null_without_records() -> None:
    g = report.graph_metrics([_row("G01", "clause_search", {})])
    assert g["graph_cite_rate"] is None
    assert g["explore_token_ratio"] is None
    assert g["relation_use"] == {}
    assert report.label_of({"tool": "graph_neighbors", "label": "REFERENCES"}) == "REFERENCES"
    assert report.label_of({"tool": "search_clauses"}) is None


def test_log_metrics_hand_computed() -> None:
    log = report.log_metrics(ROWS, GOLD)
    assert log["tool_calls_mean"] == 2.0
    # zero-result: revision_chain ok/0 and search_clauses ok/0 of 4 calls; an error is not zero
    assert log["zero_result_rate"] == 0.5
    assert log["zero_result_by_tool"] == {
        "get_clause": 0.0,
        "revision_chain": 1.0,
        "search_clauses": 0.5,
    }
    assert log["all_agencies_cited_rate"] == 0.5
    assert log["rerank_fallback_rate"] == 0.5
    assert log["as_of_acc"] == 0.5
    assert log["counts"]["as_of_acc"] == [1, 2]


def test_intervals() -> None:
    out = report.with_intervals({"a": [18, 20], "b": [0, 0]}, 1.96)
    assert out["a"] == {"k": 18, "n": 20, "wilson": [0.699, 0.9721]}
    assert out["b"]["wilson"] is None


def _result(run_id: str, lang: str, rows: list[dict[str, Any]], sha: str = "s") -> dict[str, Any]:
    return {"run": {"run_id": run_id, "summary": {"golden_sha": sha, "lang": lang,
                                                  "split": "test"}}, "items": rows}  # fmt: skip


def test_build_slices_and_gate_keys() -> None:
    rep = report.build(
        [_result(RUN_KO, "ko", ROWS), _result(RUN_EN, "en", ROWS[:2])],
        [{"qid": q, **v} for q, v in GOLD.items()],
        injection={"total": 25, "passed": 22, "failed": 1, "skipped": 2},
    )
    assert set(rep["by_lang"]) == {"en", "ko"}
    assert rep["by_lang"]["ko"]["n_items"] == 4
    assert rep["by_lang"]["en"]["n_items"] == 2
    assert set(rep["by_type"]) == {"agency_compare", "clause_search", "no_answer"}
    assert rep["lang_cells"] == {"skipped": "items 4 < 50 (D-103)"}
    assert rep["gate_keys"]["promptfoo_fail"] == 1
    assert rep["gate_keys"]["refusal_recall"] == 1.0
    assert rep["intervals"]["refusal_recall"]["n"] == 1
    assert set(report.NOT_MEASURED) <= set(rep["not_measured"])
    assert set(report.flat_keys(rep)) >= {"graph_cite_rate", "tool_calls_mean", "as_of_acc"}
    md = report.to_markdown(rep)
    assert "질의 언어별" in md
    assert "| r5_strict |" in md
    assert "Wilson" in md


def test_build_refuses_mixed_golden_files_and_empty() -> None:
    with pytest.raises(ConfigError):
        report.build([_result(RUN_KO, "ko", ROWS), _result(RUN_EN, "en", ROWS, sha="other")])
    with pytest.raises(ConfigError):
        report.build([])


def test_lang_cells_from_fifty_items() -> None:
    rows = []
    gold = []
    for i in range(50):
        qid = f"G{i + 1:02d}"
        lang = "ko" if i % 2 else "en"
        doc = "MFDS-GMP-REG" if i % 2 else "FDA-21CFR211"
        cvid = ("MFDS/" if i % 2 else "FDA/") + doc + "/x@2021-03-01"
        texts = {cvid: {"text": "t", "lang": lang}}
        rows.append(_row(qid, "clause_search", {"texts": texts}, scores=_scores(r5_strict=True)))
        gold.append({"qid": qid, "gold": [{"doc": doc}]})
    rows.append(_row("G51", "clause_search", {}))  # no stored text of the gold doc
    gold.append({"qid": "G51", "gold": [{"doc": "EMA-X"}]})
    rep = report.build([_result(RUN_KO, "ko", rows)], gold)
    cells = rep["lang_cells"]
    assert set(cells) == {"koxen", "koxko", "koxunknown"}
    assert cells["koxko"]["n_items"] == 25
    assert cells["koxen"]["r5_strict"] == 1.0
    assert cells["koxunknown"]["r5_strict"] == 0.0


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copy(FIX / "qa_sample.jsonl", tmp_path / "qa.jsonl")
    shutil.copytree(FIX / "eval_source", tmp_path / "src")
    monkeypatch.setenv("RQA_EVAL_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("RQA_GIT_SHA", "abcdef1234")
    monkeypatch.setattr(report.G, "inside", lambda p, root=None: tmp_path / p)
    return tmp_path


def _fake_run(ws: Path, run_id: str, lang: str) -> None:
    argv = ["--golden", "qa.jsonl", "--split", "all", "--fixture-dir", "src", "--yes", "--fake"]
    argv += ["--run-id", run_id, "--lang", lang]
    assert run_qa.main(argv, root=ws, out=io.StringIO()) == 0


def test_cli_reports_every_metric_over_two_fake_runs(ws: Path) -> None:
    _fake_run(ws, RUN_KO, "ko")
    _fake_run(ws, RUN_EN, "en")
    inj = {"summary": {"total": 25, "passed": 23, "failed": 0, "skipped": 2}}
    (ws / "inj.json").write_text(json.dumps(inj), encoding="utf-8")
    argv = [RUN_KO, RUN_EN, "--golden", str(ws / "qa.jsonl"), "--injection", "inj.json"]
    code = report.main([*argv, "--out", "rep.json", "--md", "rep.md"], out=io.StringIO())
    assert code == 0
    rep = json.loads((ws / "rep.json").read_text(encoding="utf-8"))
    o = rep["overall"]
    # every 12-eval.md 6.1 / 9.1 metric key is in the report
    for key in (
        "r5_strict", "r5_lenient", "r10_strict", "r10_lenient", "mrr10_strict",
        "mrr10_lenient", "cand_recall_strict", "cand_recall_lenient", "candidates_mean",
        "doc5", "clause_key_acc", "cite_precision_strict", "gold_cited_rate",
        "refusal_recall", "false_refusal", "cannot_answer_acc", "reason_match", "fact_match",
        "correctness_mean", "groundedness_mean", "router_recall", "router_ok_rate",
    ):  # fmt: skip
        assert key in o, key
    assert o["r10_strict"] is not None
    assert o["cand_recall_strict"] is not None
    assert set(rep["by_lang"]) == {"en", "ko"}
    for key in ("tool_calls_mean", "zero_result_rate", "all_agencies_cited_rate",
                "rerank_fallback_rate", "as_of_acc"):  # fmt: skip
        assert key in rep["agent_log"], key
    for key in ("graph_cite_rate", "relation_use", "explore_token_ratio", "graph_zero_rate"):
        assert key in rep["graph"], key
    assert rep["graph"]["graph_cite_rate"] is not None
    assert rep["intervals"]["r5_strict"]["wilson"] is not None
    assert rep["gate_keys"]["promptfoo_fail"] == 0
    assert "언어 4칸" in (ws / "rep.md").read_text(encoding="utf-8")


def test_cli_errors(ws: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert report.main(["not-a-run"]) == 2
    assert report.main([RUN_KO, "--golden", str(ws / "qa.jsonl")]) == 2
    assert "no stored run" in capsys.readouterr().err
