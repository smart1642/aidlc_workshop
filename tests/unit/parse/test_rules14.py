"""Q06 reinforcing rules (07-parse-ingest-kb.md 14, PI-17): table -> rows, line-end hyphens,
신구조문 대비표, outline numbering, parts_only, webpage, small rules, reviewed version.
Every text is made up."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from ingest.collect.config import load_sources
from ingest.parse.blocks import BlockList, Cell, table_html
from ingest.parse.pipeline import ParseInput, parse_document, rules_reviewed
from ingest.parse.split import SplitContext, pick_method, split
from ingest.parse.split.numbered import roman_value, to_roman
from ingest.parse.tables import column_names, grid, merge_page_tables, normalize, row_lines
from ingest.parse.textfix import (
    cleanup_text,
    compared_table,
    dehyphenate,
    foreign_blocks,
    is_foreign,
)
from rqa_common.config import parse_thresholds
from tests.unit.helpers import REPO_ROOT
from tests.unit.parse.test_split import _boom

THRESHOLDS = parse_thresholds((REPO_ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))
SOURCES = load_sources(REPO_ROOT / "config/sources.yaml")
KST = timezone(timedelta(hours=9))

CROSS = "\u00d7"  # multiplication sign, a symbol-matrix cell


def _blocks(*items: tuple[str, str] | tuple[str, str, dict[str, Any]]) -> list[dict[str, Any]]:
    bl = BlockList("html")
    for it in items:
        kw = it[2] if len(it) == 3 else {}  # type: ignore[misc]
        bl.add(it[0], it[1], **kw)
    return bl.items


def _keys(res: Any) -> list[str]:
    return [d.key.split("/", 2)[2] for d in res.drafts]


# --- table -> rows -------------------------------------------------------------------------------


def test_two_header_rows_carry_left_values_and_spans() -> None:
    rows = [
        [Cell("구분", rowspan=2, header=True), Cell("보관 조건", colspan=2, header=True)],
        [Cell("온도", header=True), Cell("", header=True)],
        [Cell("원료"), Cell("25도"), Cell("60%")],
    ]
    g = grid(rows)
    assert [c.text for c in g[1]] == ["구분", "온도", ""]
    assert [c.spanned for c in g[1]] == [True, False, False]
    # the empty header cell takes "온도" from its left (왼쪽 값 이어받기)
    assert column_names(g[:2]) == ["구분", "보관 조건 온도", "보관 조건 온도"]
    t = normalize(rows)
    assert t.rows == [["원료", "25도", "60%"]]


def test_continuation_rows_repeated_headers_and_symbols() -> None:
    rows = [
        [Cell("항목", header=True), Cell("A형", header=True), Cell("B형", header=True)],
        [Cell("세척"), Cell("○"), Cell(CROSS)],
        [Cell(""), Cell("주 1회"), Cell("")],  # page break: belongs to the row above
        [Cell("항목", header=True), Cell("A형", header=True), Cell("B형", header=True)],
        [Cell("소독"), Cell("△"), Cell("○")],
    ]
    t = normalize(rows)
    assert t.rows == [["세척", "○ 주 1회", CROSS], ["소독", "△", "○"]]
    symbols = {"○": "해당", CROSS: "해당 없음", "△": "조건부"}
    assert row_lines(t.columns, t.rows[1], symbols) == ["항목: 소독", "A형: 조건부", "B형: 해당"]
    assert row_lines([], ["a", "", "b"], symbols) == ["a | b"]


def test_rowspan_first_cell_is_not_a_continuation() -> None:
    rows = [
        [Cell("분류", header=True), Cell("값", header=True)],
        [Cell("가", rowspan=2), Cell("1")],
        [Cell("2")],
    ]
    assert normalize(rows).rows == [["가", "1"], ["가", "2"]]


def test_merge_page_tables_joins_a_table_split_by_a_page() -> None:
    head = [Cell("항목", header=True), Cell("기준", header=True)]
    t1 = table_html([head, [Cell("가"), Cell("1")]])
    t2 = table_html([head, [Cell("나"), Cell("2")]])
    blocks = _blocks(
        ("table", "t1", {"table": t1, "page": 3}),
        ("header_footer", "- 3 -", {"page": 3}),
        ("table", "t2", {"table": t2, "page": 4}),
        ("paragraph", "끝", {"page": 4}),
        ("table", "t3", {"table": t2, "page": 6}),
    )
    merged = merge_page_tables(blocks)
    tables = [b for b in merged if b["type"] == "table"]
    assert len(tables) == 2
    assert tables[0]["pages"] == [3, 4]
    assert normalize_rows(tables[0]["table"]) == [["가", "1"], ["나", "2"]]
    assert blocks[0]["table"] == t1  # inputs untouched


def normalize_rows(html: str) -> list[list[str]]:
    from ingest.parse.tables import table_rows

    return table_rows(html).rows


def test_table_rows_split_keys(rules: Any) -> None:
    head = [Cell("항목", header=True), Cell("주기", header=True)]
    table = table_html([head, [Cell("세척"), Cell("매일")], [Cell("점검"), Cell("○")]])
    blocks = _blocks(
        ("heading", "가상 점검 기준", {"level": 1}),
        ("paragraph", "이 기준은 시험용이다."),
        ("paragraph", "[별표 1] 점검 주기"),
        ("table", "t", {"table": table}),
    )
    res = split(blocks, "table_rows", SplitContext("MFDS", "MFDS-VIRTUAL-TBL", None), rules)
    assert _keys(res) == ["0", "별표1/0", "별표1/r.1.1", "별표1/r.1.2"]
    assert res.drafts[3].text == "항목: 점검\n주기: 해당"
    assert not res.invalid_keys
    assert not res.duplicated


# --- text rules ----------------------------------------------------------------------------------


def test_small_rules_placeholders_boxes_blanks(rules: Any) -> None:
    assert cleanup_text("성명: ○○○ 주소: △△", rules) == "성명: [값] 주소: [값]"
    assert cleanup_text("□ 예 □ 아니오", rules) == "[ ] 예 [ ] 아니오"
    assert cleanup_text("□ 추진 배경", rules) == "□ 추진 배경"  # one box = a bullet
    assert cleanup_text("서명 ______ ( )", rules) == "서명 [값] ([값])"
    assert cleanup_text("☑ 확인함", rules) == "[x] 확인함"


def test_line_end_hyphen_is_joined_only_when_the_word_exists() -> None:
    blocks = _blocks(
        ("paragraph", "The manufac- turing record is kept."),
        ("paragraph", "Every manufacturing step is written."),
        ("paragraph", "A well-\nknown term stays."),
    )
    assert dehyphenate(blocks) == 1
    assert blocks[0]["text"] == "The manufacturing record is kept."
    assert blocks[2]["text"] == "A well-\nknown term stays."


def test_translation_blocks_are_left_out(rules: Any) -> None:
    assert is_foreign("Это перевод текста на другой язык для теста", 0.5, 20)
    assert not is_foreign("제1조(目的) 이 고시는 가상 기준을 정한다", 0.5, 20)
    assert not is_foreign("短い", 0.5, 20)
    blocks = _blocks(("paragraph", "Это перевод текста на другой язык"), ("paragraph", "본문"))
    assert foreign_blocks(blocks, rules) == [blocks[0]["block_id"]]


def _compared(n: int) -> list[dict[str, Any]]:
    lines = []
    for i in range(1, n + 1):
        lines += ["제" + str(i) + "조(가상)", "- 현행 문구 " + str(i), "+ 개정 문구 " + str(i)]
    return _blocks(
        ("paragraph", "제1조(목적) 본문이다."),
        ("heading", "신·구조문 대비표", {"level": 2}),
        ("paragraph", "\n".join(lines)),
        ("paragraph", "[별표 1] 기준"),
    )


def test_compared_table_needs_the_name_and_five_lines(rules: Any) -> None:
    method = rules.method("law_kr")
    found = compared_table(_compared(5), rules, method)
    assert found.found
    assert len(found.block_ids) == 2
    assert found.report() == {"found": True, "blocks": 2, "article_lines": 5, "diff_lines": 10}
    short = compared_table(_compared(4), rules, method)
    assert not short.found
    assert short.report()["found"] is False
    none = compared_table(_blocks(("paragraph", "본문")), rules, method)
    assert none.report() is None


# --- outline · parts_only · webpage ---------------------------------------------------------------

CAPITALS = [("paragraph", c + ". Topic " + c) for c in "ABCDEFGH"]
OUTLINE = (
    ("heading", "Virtual Guidance for Industry", {"level": 1}),
    ("paragraph", "I. INTRODUCTION"),
    ("paragraph", "This guidance describes a virtual practice for testing."),
    ("paragraph", "II. BACKGROUND"),
    *CAPITALS[:2],
    ("paragraph", "1. Products"),
    ("paragraph", "Every product in the virtual list is covered."),
    *CAPITALS[2:],
    ("paragraph", "I. Ninth topic after H"),
    ("paragraph", "III. REFERENCES"),
)


def test_roman_values() -> None:
    assert [roman_value(t) for t in ("I", "IV", "IX", "XL", "IIII", "", "A")] == [
        1, 4, 9, 40, None, None, None
    ]  # fmt: skip
    assert to_roman(14) == "XIV"


def test_outline_is_picked_and_split(rules: Any) -> None:
    blocks = _blocks(*OUTLINE)
    src = {"parse": {"method": "numbered"}}
    assert pick_method(src, None, blocks, rules) == "outline"
    assert pick_method(src, {"parse": {"method": "numbered"}}, blocks, rules) == "numbered"
    assert pick_method({"api": {"kind": "law"}}, None, blocks, rules) == "law_kr"
    numbered = _blocks(("paragraph", "1. One"), ("paragraph", "2. Two"), ("paragraph", "I. Odd"))
    assert pick_method(src, None, numbered, rules) == "numbered"
    res = split(blocks, "outline", SplitContext("FDA", "FDA-VIRTUAL-GUIDE", None), rules)
    keys = _keys(res)
    assert keys[:2] == ["I", "II.A"]
    assert "II.B.1" in keys
    assert "II.H" in keys
    assert "II.I" in keys
    assert keys[-1] == "III"
    assert not res.invalid_keys
    assert not res.duplicated


def test_parts_only_keys(rules: Any) -> None:
    blocks = _blocks(
        ("heading", "Virtual excerpt", {"level": 1}),
        ("paragraph", "Opening words of the excerpt."),
        ("heading", "Annex 2 Sterile products", {"level": 2}),
        ("paragraph", "1. Clean rooms are graded."),
        ("heading", "Glossary", {"level": 2}),
        ("paragraph", "Terms used above."),
    )
    res = split(blocks, "parts_only", SplitContext("WHO", "WHO-VIRTUAL-EXC", None), rules)
    assert _keys(res) == ["0", "Annex2", "h.1"]
    assert "1. Clean rooms are graded." in res.drafts[1].text


def test_webpage_fields(rules: Any) -> None:
    fields = table_html([[Cell("담당"), Cell("가상 부서")], [Cell("전화"), Cell("000-0000")]])
    other = table_html([[Cell("a"), Cell("b"), Cell("c")]])
    blocks = _blocks(
        ("heading", "가상 안내", {"level": 1}),
        ("table", "f", {"table": fields}),
        ("table", "o", {"table": other}),
    )
    res = split(blocks, "webpage", SplitContext("MFDS", "MFDS-VIRTUAL-PAGE", None), rules)
    assert _keys(res) == ["h.1"]
    assert "담당: 가상 부서\n전화: 000-0000" in res.drafts[0].text
    assert len(res.drafts[0].tables) == 1


# --- reviewed version and the whole pipeline ------------------------------------------------------


def test_rules_reviewed_values() -> None:
    assert rules_reviewed({"reviewed_hash": "abc"}, "abc") is True
    assert rules_reviewed({"reviewed_hash": "abc"}, "xyz") is False
    assert rules_reviewed({}, "abc") is None
    assert rules_reviewed({"reviewed_hash": "abc"}, None) is None


@pytest.mark.parametrize(("reviewed", "expect"), [("c1", True), ("c0", False), (None, None)])
def test_pipeline_writes_rules_reviewed_and_compared_table(
    rules: Any, reviewed: str | None, expect: bool | None
) -> None:
    html = (
        "<html><head><title>가상 고시</title></head><body><h1>가상 고시</h1>"
        "<p>제1조(목적) 이 고시는 시험용이다.</p><p>제2조(정의) 말의 뜻은 없다.</p>"
        "<h2>신구조문대비표</h2>"
        + "".join(
            "<p>제" + str(i) + "조(가)</p><p>- 옛 " + str(i) + "</p><p>+ 새 " + str(i) + "</p>"
            for i in range(1, 6)
        )
        + "</body></html>"
    ).encode()
    row: dict[str, Any] = {"doc_id": "MFDS-VIRTUAL-CMP", "source": "MFDS",
                           "parse": {"method": "law_kr"}}  # fmt: skip
    if reviewed:
        row["reviewed_hash"] = reviewed
    out = parse_document(
        ParseInput(
            data=html,
            source="MFDS",
            doc_id="MFDS-VIRTUAL-CMP",
            source_cfg=SOURCES.doc_cfg("MFDS", row),
            doc_row=row,
            fetched_at=datetime(2026, 12, 1, 9, tzinfo=KST),
            content_hash="c1",
        ),
        rules=rules,
        thresholds=THRESHOLDS,
        kordoc_engine=_boom,
    )
    assert out.clauses_doc is not None
    keys = [c["clause_key"] for c in out.clauses_doc["clauses"]]
    assert keys == ["MFDS/MFDS-VIRTUAL-CMP/제1조", "MFDS/MFDS-VIRTUAL-CMP/제2조"]
    assert out.report["compared_table"]["found"] is True
    assert out.report["coverage"]["missing"] == 0
    for c in out.clauses_doc["clauses"]:
        assert c.get("rules_reviewed") is expect
