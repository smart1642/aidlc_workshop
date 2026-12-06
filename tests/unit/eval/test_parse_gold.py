"""eval/parse_gold.py: parse golden format and comparison functions (12-eval.md 1.3 · 9.1)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import parse_gold as PG
from rqa_common.config import thresholds
from rqa_common.errors import InvalidError
from tests.unit.helpers import REPO_ROOT

K = "MFDS/FAKE-DOC/"
GOLD = {
    "clauses": [
        {
            "clause_key": K + "제1조",
            "start_text": "이 고시는 가짜 예시이다.",
            "n_tables": 0,
            "merged_cells": False,
            "text_sha": "s1",
        },
        {
            "clause_key": K + "제2조",
            "start_text": "용어의  뜻은 다음과 같다",
            "n_tables": 0,
            "merged_cells": False,
        },
        {
            "clause_key": K + "제3조",
            "start_text": "제조업자는 기록을 보관한다",
            "n_tables": 1,
            "merged_cells": True,
            "text_sha": "s3",
        },
    ],
    "scan_pages": [],
    "status": "draft",
}
PRED = [
    {"clause_key": K + "제1조", "text": "이 고시는 가짜 예시이다. 끝.", "text_sha": "s1"},
    {"clause_key": K + "제2조", "text": "용어의 뜻은 다음과 같다. 1. 가짜"},  # spaces normalized
    {"clause_key": K + "제3조", "text": "다른 시작 문장", "text_sha": "other"},
    {"clause_key": K + "제4조", "text": "정답에 없는 조항"},
]
LIMITS = {
    k: thresholds()["parse.gold." + k]
    for k in ("boundary_f1_min", "count_tolerance", "body_match_min")
}


def test_hand_computed_case() -> None:
    r = PG.compare_case(GOLD, PRED)
    assert r["boundary"] == {"hits": 2, "precision": 0.5, "recall": 0.6667, "f1": 0.5714}
    assert r["count_error"] == pytest.approx(0.3333)
    assert r["missing"] == []
    assert r["body_match"] == 0.5
    problems = PG.case_problems(r, LIMITS)
    assert problems == [
        "boundary f1 0.5714 < 0.95",
        "clause count error 0.3333 > 0.02",
        "body match 0.5 < 0.98",
    ]


def test_perfect_and_empty_cases() -> None:
    perfect = [
        {
            "clause_key": c["clause_key"],
            "text": c["start_text"] + " 본문",
            "text_sha": c.get("text_sha"),
        }
        for c in GOLD["clauses"]
    ]
    r = PG.compare_case(GOLD, perfect)
    assert r["boundary"]["f1"] == 1.0
    assert r["count_error"] == 0.0
    assert PG.case_problems(r, LIMITS) == []
    none = PG.compare_case(GOLD, [])
    assert none["boundary"] == {"hits": 0, "precision": None, "recall": 0.0, "f1": None}
    assert none["missing"] == [c["clause_key"] for c in GOLD["clauses"]]
    assert "missing clause keys" in PG.case_problems(none, LIMITS)[-1]
    empty = PG.compare_case({"clauses": []}, PRED)
    assert empty["count_error"] is None
    assert empty["body_match"] is None
    assert PG.compare_case(GOLD, PRED[2:3])["boundary"]["f1"] == 0.0


def test_load_expected(tmp_path: Path) -> None:
    template = REPO_ROOT / "tests" / "golden" / "parse" / "template" / "expected.yaml"
    data = PG.load_expected(template, REPO_ROOT)
    assert data["status"] == "draft"
    (tmp_path / "bad.yaml").write_text(
        "clauses: [{clause_key: 1}]\nstatus: done\n", encoding="utf-8"
    )
    with pytest.raises(InvalidError):
        PG.load_expected("bad.yaml", tmp_path)
    (tmp_path / "broken.yaml").write_text("clauses: [", encoding="utf-8")
    with pytest.raises(InvalidError, match="cannot read"):
        PG.load_expected("broken.yaml", tmp_path)
