"""Quality checks and report.json (07-parse-ingest-kb.md 6.2 · 7)."""

from __future__ import annotations

from typing import Any

import pytest

from ingest.parse.blocks import BlockList, Cell, table_html
from ingest.parse.headers import assign_labels
from ingest.parse.quality import coverage, evaluate, tokens, words
from ingest.parse.split import SplitContext, SplitResult, split
from rqa_common.config import Thresholds, parse_thresholds
from tests.unit.helpers import CONTRACTS, REPO_ROOT, load_json
from tests.unit.parse import fixtures as fx
from tests.unit.parse.test_split import law, run

jsonschema = pytest.importorskip("jsonschema")
REPORT_SCHEMA = load_json(CONTRACTS / "report.schema.json")


@pytest.fixture(scope="module")
def thresholds() -> Thresholds:
    return parse_thresholds((REPO_ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))


def _eval(res: SplitResult, blocks: list[dict[str, Any]], th: Thresholds, **kw: Any) -> Any:
    q = evaluate(
        doc_id="X-1",
        version_id="2024-01-01",
        parser_version="parse-0.1.0+kordoc-4.25.45+rules-00000000",
        blocks=blocks,
        split_result=res,
        expected_clauses=kw.pop("expected", None),
        thresholds=th,
        **kw,
    )
    errors = [
        e.message for e in jsonschema.Draft202012Validator(REPORT_SCHEMA).iter_errors(q.report)
    ]
    assert not errors, errors
    return q


def _law_kr(texts: list[str], rules: Any) -> tuple[SplitResult, list[dict[str, Any]]]:
    bl = BlockList("html")
    for t in texts:
        bl.add("paragraph", t)
    assign_labels(bl.items, rules.method("law_kr"))
    return split(bl.items, "law_kr", SplitContext("LAW", "LAW-1", "t"), rules), bl.items


def test_words_and_tokens() -> None:
    assert words("제1조(목적) 이 법은, \u2018가상\u2019 약을…") == [
        "제1조목적",
        "이",
        "법은",
        "가상",
        "약을",
    ]
    assert words("\uff21\uff11 \u2014 x") == ["A1", "x"]
    assert tokens("가나다") == 3
    assert tokens("abcde") == 2  # ceil(5 / 4)
    assert tokens("가 abcd") == 2
    assert tokens("") == 0


def test_fixture_reports_are_ok(rules: Any, thresholds: Thresholds) -> None:
    res = law(rules)
    from ingest.parse.adapters import run_adapter

    blocks = run_adapter(fx.LAW_XML).blocks
    q = _eval(res, blocks, thresholds, expected=10)
    assert q.report["verdict"] == "ok", q.problems
    assert q.loadable
    cov = q.report["coverage"]
    assert cov["missing"] == 0
    assert cov["known"] > 0  # the old 부칙
    assert q.report["clause_count"] == 10
    assert q.report["length"]["pieces"] == 10


def test_clause_count_tolerance_and_drop(rules: Any, thresholds: Thresholds) -> None:
    res, blocks = _law_kr(["제1조 하나.", "제2조 둘.", "제3조 셋.", "제4조 넷."], rules)
    q = _eval(res, blocks, thresholds, expected=5)  # 4 vs 5: outside ±10 %
    assert ("parse_below", "clause_count") in q.problems
    assert q.loadable
    q = _eval(res, blocks, thresholds, expected=9)  # below half
    assert ("rules_mismatch", "clause_drop") in q.problems
    assert not q.loadable
    q = _eval(res, blocks, thresholds, expected=4)
    assert q.report["verdict"] == "ok"


def test_zero_clauses_is_a_drop_without_expected(rules: Any, thresholds: Thresholds) -> None:
    q = _eval(SplitResult("law_kr", [], "stable"), [], thresholds)
    assert q.report["review_kinds"] == ["rules_mismatch"]
    assert not q.loadable


def test_numbering_duplicates_and_invalid_keys_fail(rules: Any, thresholds: Thresholds) -> None:
    res, blocks = _law_kr(["제1조 하나.", "제1조 또 하나."], rules)
    q = _eval(res, blocks, thresholds)
    assert ("parse_below", "duplicate_key") in q.problems
    assert q.report["schema_ok"]["clauses"] is False
    assert q.report["numbering"]["duplicated"] == 1
    assert not q.loadable
    res, blocks = _law_kr(["제1조 하나."], rules)
    res.invalid_keys.append("LAW/LAW-1/x#")
    q = _eval(res, blocks, thresholds)
    assert ("parse_below", "invalid_key") in q.problems
    assert not q.loadable


def test_coverage_missing_moved_and_known(rules: Any) -> None:
    bl = BlockList("pdfplumber")
    bl.add("paragraph", "alpha beta", page=1)
    bl.add("paragraph", "gamma", page=2)
    bl.add("header_footer", "running head", page=2)
    bl.add("paragraph", "Draft watermark", page=2)
    res = SplitResult("whole", [], "positional")
    from ingest.parse.split.common import Draft

    d1 = Draft((), "h.1", ["t"], lines=["alpha gamma"], pages=[1])
    res.drafts = [d1]
    cov = coverage(bl.items, res, known_gaps=["^Draft watermark$"], page_min=0.98)
    # page 1 loses beta; page 2 loses gamma, found in a page-1 clause (moved)
    assert cov == {"pages_low": [1, 2], "missing": 2, "moved": 1, "known": 4}


def test_empty_clause_scan_pages_and_table_mismatch(rules: Any, thresholds: Thresholds) -> None:
    from ingest.parse.split.common import Draft

    bad = table_html([[Cell("a"), Cell("b")], [Cell("c")]])
    res = SplitResult(
        "numbered",
        [
            Draft((), "1", ["t", "1."], lines=["[표 1]"], tables=[bad], pages=[1]),
            Draft((), "2", ["t", "2."], lines=[""], pages=[1]),
        ],
        "positional",
    )
    blocks = BlockList("pdfplumber")
    blocks.add("table", "a b c", table=bad)
    q = _eval(res, blocks.items, thresholds, scan_pages=[3], blocks_ok=False)
    kinds = dict(q.problems)
    assert kinds["table_mismatch"] == "row_col_mismatch"
    assert ("parse_below", "empty_clauses") in q.problems
    assert ("parse_below", "scan_pages") in q.problems
    assert ("parse_below", "blocks_schema") in q.problems
    assert q.report["tables"] == {"count": 1, "merged": 0, "row_col_mismatch": 1}
    assert q.report["empty_clauses"] == 1
    assert not q.loadable


def test_split_problems_flow_into_the_report(rules: Any, thresholds: Thresholds) -> None:
    res = run(
        fx.LAW_XML,
        "law_kr",
        "LAW",
        "LAW-VIRTUAL-ACT",
        rules,
        promulgation_no="1",
        published_at="2000-01-01",
    )
    from ingest.parse.adapters import run_adapter

    q = _eval(res, run_adapter(fx.LAW_XML).blocks, thresholds)
    assert ("parse_below", "addendum_unidentified") in q.problems
    assert q.report["verdict"] == "review"
    assert q.loadable  # loaded without 부칙 clauses
