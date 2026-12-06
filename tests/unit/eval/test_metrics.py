"""Metric functions against a hand-computed example (12-eval.md 6.1, 15-test-strategy.md 4.8)."""

from __future__ import annotations

import sys
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import metrics as M
from eval.sources import FixtureSource
from rqa_common.config import thresholds
from tests.unit.helpers import REPO_ROOT

SRC = FixtureSource(REPO_ROOT / "tests" / "unit" / "fixtures" / "eval_source")
K = "MFDS/MFDS-GMP-REG/"
X = K + "제12조의2@2024-08-01"
X_OLD = K + "제12조의2@2021-03-01"
Y = K + "제5조@2021-03-01"
F = "FDA/FDA-21CFR211/211.68@2023-01-01"


def g(doc: str, quote: str, key: str | None = "k", loc: str = "clause") -> dict[str, Any]:
    return {"doc": doc, "clause_key": key, "page": None, "quote": quote, "locator": loc}


def cite(*cvids: str) -> list[dict[str, Any]]:
    return [{"n": n, "clause_ver_id": c, "quote": "q"} for n, c in enumerate(cvids, 1)]


A1 = {"type": "clause_search", "gold": [g("MFDS-GMP-REG", "지체 없이")], "expected_facts": ["3년"]}
A2 = {
    "type": "clause_search",
    "gold": [g("FDA-21CFR211", "routinely calibrated")],
    "alt_gold": [g("MFDS-GMP-REG", "정기적으로 점검")],
}
A3 = {"type": "revision_history", "gold": [g("MFDS-GMP-REG", "머리글", None, "doc_meta")]}
A4 = {"type": "clause_search", "gold": [g("MFDS-GMP-REG", "지체 없이")]}
N1 = {"type": "no_answer", "gold": [], "expected_reason": "no_evidence"}
N2 = {"type": "no_answer", "gold": [], "expected_reason": "out_of_scope"}

ACTUAL = {
    "A1": {"top5": [X, Y], "citations": cite(X, Y), "answer": "기록은 3년간 보관 [1]."},
    "A2": {"top5": [Y], "citations": cite(Y), "answer": "정기 점검 [1]."},
    "A3": {
        "top5": [Y],
        "citations": [],
        "cannot_answer": True,
        "cannot_answer_reason": "no_evidence",
    },
    "A4": {"top5": [X], "citations": cite(X), "error": "timeout"},
    "N1": {"cannot_answer": True, "cannot_answer_reason": "no_evidence"},
    "N2": {"cannot_answer": False, "citations": cite(Y), "answer": "지어낸 답"},
}
GRADES = {"A1": {"correctness": 2, "groundedness": 2}, "A2": {"correctness": 1, "groundedness": 0}}
ITEMS = {"A1": A1, "A2": A2, "A3": A3, "A4": A4, "N1": N1, "N2": N2}


def _scores(grades: dict[str, Any] | None = None) -> dict[str, M.ItemScores]:
    grades = GRADES if grades is None else grades
    return {k: M.score_item(ITEMS[k], ACTUAL[k], SRC.record, grades.get(k)) for k in ITEMS}


def test_hand_computed_run_metrics() -> None:
    m = M.summarize(list(_scores().values()), min_denominator=10)
    assert m["r5_strict"] == pytest.approx(0.3333)
    assert m["r5_lenient"] == pytest.approx(0.6667)
    assert m["r5_all"] == pytest.approx(0.3333)
    assert m["r5_hits"] == 1
    assert m["doc5"] == 0.5
    assert m["cite_precision_strict"] == pytest.approx(0.3333)
    assert m["cite_precision_lenient"] == pytest.approx(0.6667)
    assert m["gold_cited_rate"] == 0.25
    assert m["cannot_answer_acc"] == pytest.approx(0.6667)
    assert m["refusal_recall"] == 0.5
    assert m["false_refusal"] == 0.25
    assert m["reason_match"] == 0.5
    assert m["fact_match"] == 1.0
    assert m["correctness_mean"] == 0.75
    assert m["groundedness_mean"] == 1.0
    assert (m["n_items"], m["n_answerable"], m["n_clause"], m["n_no_answer"]) == (6, 4, 3, 2)
    assert m["denominators"]["r5"] == 3
    assert m["denominators"]["correctness"] == 4
    assert m["reference_only"] is True


def test_item_pass_rules() -> None:
    s = _scores()
    assert {k for k, v in s.items() if M.passed(v)} == {"A1", "N1"}
    assert s["A4"].r5_strict is False
    assert s["A4"].correctness == 0
    assert s["A3"].clause is False
    assert s["A3"].r5_strict is None
    bad_fact = M.score_item({**A1, "expected_facts": ["5년"]}, ACTUAL["A1"], SRC.record)
    assert not M.passed(bad_fact)
    low = M.score_item(A1, ACTUAL["A1"], SRC.record, {"correctness": 0, "groundedness": 2})
    assert not M.passed(low)


def test_no_grade_gives_null_judge_means_and_zero_division_nulls() -> None:
    m = M.summarize(list(_scores({}).values()), min_denominator=1)
    assert m["correctness_mean"] is None
    assert m["groundedness_mean"] is None
    assert m["reference_only"] is False
    empty = M.summarize([], min_denominator=10)
    for key in ("r5_strict", "doc5", "cite_precision_strict", "refusal_recall", "false_refusal"):
        assert empty[key] is None


def test_hit_rules() -> None:
    assert M.hit(X, g("MFDS-GMP-REG", "지체 없이"), SRC.record)
    assert not M.hit(X_OLD, g("MFDS-GMP-REG", "지체 없이"), SRC.record)  # quote not in that version
    assert not M.hit(F, g("MFDS-GMP-REG", "지체 없이"), SRC.record)  # other document
    assert M.hit(F, g("FDA-21CFR211", "anything", None, "doc_meta"), SRC.record)
    assert not M.hit("made-up", g("MFDS-GMP-REG", "지체 없이"), SRC.record)
    assert not M.hit(X, g("", "지체 없이"), SRC.record)
    assert not M.hit(K + "제99조@2024-01-01", g("MFDS-GMP-REG", "지체 없이"), SRC.record)


def test_fact_matching() -> None:
    assert M.fact_in_answer("2024-07-15", "2024. 7. 15. 일부개정")
    assert M.fact_in_answer("2024-07-15", "July 15, 2024")
    assert not M.fact_in_answer("2024-07-15", "2024. 7. 16.")
    assert M.fact_in_answer("15 영업일", "15\u00a0영업일 안에")
    assert not M.fact_in_answer("3회", "두 번")


def test_filter_loss_gr14() -> None:
    item = {**A1, "agency": ["LAW"]}
    lost = M.score_item(item, {**ACTUAL["A1"], "applied_agencies": ["MFDS"]}, SRC.record)
    kept = M.score_item(item, {**ACTUAL["A1"], "applied_agencies": ["LAW", "MFDS"]}, SRC.record)
    assert lost.filter_loss is True
    assert kept.filter_loss is False
    assert M.summarize([lost, kept], min_denominator=1)["filter_loss"] == 0.5


def test_gate_and_delta() -> None:
    gate = {
        "gold_cited_min": thresholds()["eval.gate.gold_cited_min"],
        "refusal_recall_min": thresholds()["eval.gate.refusal_recall_min"],
        "false_refusal_max": thresholds()["eval.gate.false_refusal_max"],
        "r5_hit_drop": thresholds()["eval.gate.r5_hit_drop"],
    }
    ok = {"gold_cited_rate": 0.8, "refusal_recall": 1.0, "false_refusal": 0.1, "r5_hits": 5}
    assert M.gate_check(ok, gate, {"r5_hits": 6}) == []
    bad = {"gold_cited_rate": 0.5, "refusal_recall": None, "false_refusal": 0.3, "r5_hits": 3}
    out = M.gate_check(bad, gate, {"r5_hits": 6})
    assert out == [
        "gold_cited_rate 0.5 < 0.7",
        "refusal_recall is null",
        "false_refusal 0.3 > 0.2",
        "r5_hits dropped by 3",
    ]
    base = {"golden_sha": "abc", "metrics": {"r5_strict": 0.5, "reference_only": True}}
    assert M.delta({"r5_strict": 0.75, "reference_only": False}, base, "abc") == {"r5_strict": 0.25}
    assert M.delta({"r5_strict": 0.75}, base, "other") is None
    assert M.delta({"r5_strict": 0.75}, None, "abc") is None


def test_top_overlap() -> None:
    assert M.top_overlap(["a", "b", "c"], ["b", "c", "d"]) == 0.5
    assert M.top_overlap([], []) is None


def test_router_recall_and_summary() -> None:
    assert M.router_recall(None, ["search_clauses"]) is None
    assert M.router_recall([], ["search_clauses"]) is None
    assert M.router_recall(["search_clauses"], ["search_clauses", "get_clause"]) == 1.0
    assert M.router_recall(["search_clauses", "revision_chain"], ["search_clauses"]) == 0.5
    assert M.router_recall(["revision_chain"], None) == 0.0
    rows = [
        {"scores": {"router_recall": 1.0}, "router_ok": True},
        {"scores": {"router_recall": 0.5}, "router_ok": False},
        {"scores": {"router_recall": None}, "router_ok": None},
    ]
    assert M.router_summary(rows) == {"router_recall": 0.75, "router_ok_rate": 0.5, "router_n": 2}
    assert M.router_summary([]) == {"router_recall": None, "router_ok_rate": None, "router_n": 0}
