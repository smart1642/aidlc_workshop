"""Split methods, clause_key normalization and key snapshots (07-parse-ingest-kb.md 4 · 5 · 19.2).

Snapshots: `snapshots/clause_keys/{case}.txt` hold the keys of each synthetic fixture, one per
line. A rule change that moves a key shows up as a snapshot diff (rewrite the file on purpose
with `RQA_UPDATE_SNAPSHOTS=1`).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from ingest.parse.adapters import run_adapter
from ingest.parse.blocks import AdapterError, BlockList
from ingest.parse.headers import assign_labels, mark_headers
from ingest.parse.split import SplitContext, SplitResult, choose_method, split
from ingest.parse.split.keys import key_error, make_key, normalize_segment
from ingest.parse.split.law_kr import addendum_identity, own_addendum
from rqa_common.errors import InvalidError
from tests.unit.parse import fixtures as fx

SNAPSHOTS = Path(__file__).parent / "snapshots" / "clause_keys"


def _boom(data: bytes) -> dict[str, Any]:
    raise AdapterError("kordoc", "engine missing in unit tests")


def run(
    data: bytes,
    method: str,
    source: str,
    doc_id: str,
    rules: Any,
    *,
    engine: Any = None,
    **ctx: Any,
) -> SplitResult:
    out = run_adapter(data, kordoc_engine=engine or _boom, scan_min_chars=20)
    mark_headers(out.blocks, min_pages=3)
    if not out.labelled:
        assign_labels(out.blocks, rules.method(method))
    context = SplitContext(source, doc_id, out.title, out.labelled, **ctx)
    return split(out.blocks, method, context, rules)


def law(rules: Any, **ctx: Any) -> SplitResult:
    values = {
        "promulgation_no": "20001",
        "published_at": "2024-01-05",
        "effective_at": "2024-07-01",
    }
    values.update(ctx)
    return run(fx.LAW_XML, "law_kr", "LAW", "LAW-VIRTUAL-ACT", rules, **values)


def _snapshot(case: str, keys: list[str]) -> None:
    path = SNAPSHOTS / (case + ".txt")
    text = "\n".join(keys) + "\n"
    if os.environ.get("RQA_UPDATE_SNAPSHOTS") == "1":
        path.write_text(text, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == text, case


def _by_key(res: SplitResult) -> dict[str, Any]:
    return {d.key: d for d in res.drafts}


# --- methods on the fixtures --------------------------------------------------------------------


def test_law_kr_articles_scopes_and_own_addendum(rules: Any) -> None:
    res = law(rules)
    keys = [d.key for d in res.drafts]
    assert keys == fx.LAW_KEYS
    _snapshot("law_kr", keys)
    assert res.key_stability == "stable"
    assert not res.problems
    assert not res.invalid_keys
    assert res.duplicated == 0
    d = _by_key(res)
    assert d["LAW/LAW-VIRTUAL-ACT/제3조"].is_deleted
    assert not d["LAW/LAW-VIRTUAL-ACT/제3조의2"].is_deleted
    # own 부칙 proviso -> effective_override of the named main-text articles only
    assert d["LAW/LAW-VIRTUAL-ACT/제4조"].effective_override == "2025-01-01"
    assert d["LAW/LAW-VIRTUAL-ACT/제5조"].effective_override == "2025-01-01"
    assert d["LAW/LAW-VIRTUAL-ACT/제1조"].effective_override is None
    assert d["LAW/LAW-VIRTUAL-ACT/부칙/제1조"].section_path[1].startswith("부칙 <제20001호")
    assert d["LAW/LAW-VIRTUAL-ACT/제4조"].section_path[1] == "제2장 제조"
    # the old 부칙 (제17001호) is no clause, its blocks count as coverage.known
    assert res.known_block_ids
    assert not any("17001" in t for dr in res.drafts for t in dr.section_path)


def test_law_kr_old_addendum_matched_by_date_only(rules: Any) -> None:
    res = law(rules, promulgation_no=None)
    assert [d.key for d in res.drafts] == fx.LAW_KEYS


def test_law_kr_unidentified_addendum_goes_to_review(rules: Any) -> None:
    res = law(rules, promulgation_no="99999", published_at="2023-01-01")
    keys = [d.key for d in res.drafts]
    assert ("parse_below", "addendum_unidentified") in res.problems
    assert not any("/부칙/" in k for k in keys)
    assert "LAW/LAW-VIRTUAL-ACT/별표1" in keys
    assert all(not d.effective_override for d in res.drafts)


def test_law_kr_override_before_effective_date_is_not_computed(rules: Any) -> None:
    res = law(rules, effective_at="2025-06-01")
    assert ("effective_parse_fail", "before_effective") in res.problems
    assert all(not d.effective_override for d in res.drafts)


def test_admrul_single_addendum_without_articles(rules: Any) -> None:
    res = run(
        fx.ADMRUL_XML,
        "law_kr",
        "MFDS",
        "MFDS-GMP-REG",
        rules,
        promulgation_no="2024-30",
        published_at="2024-08-01",
    )
    keys = [d.key for d in res.drafts]
    _snapshot("law_kr_admrul", keys)
    assert keys[-1] == "MFDS/MFDS-GMP-REG/부칙"
    assert "MFDS/MFDS-GMP-REG/제12조의2" in keys


def test_numbered_korean_guide(rules: Any) -> None:
    res = run(
        b"PK\x03\x04",
        "numbered",
        "MFDS",
        "MFDS-GMP-GUIDE",
        rules,
        engine=lambda _: fx.kordoc_guide(),
    )
    keys = [d.key for d in res.drafts]
    assert keys == fx.GUIDE_KEYS
    _snapshot("numbered_ko", keys)
    assert res.key_stability == "positional"
    d = _by_key(res)
    # the title-only `1. 일반 사항` is path, not a clause
    assert d["MFDS/MFDS-GMP-GUIDE/1.가"].section_path[1] == "1. 일반 사항"
    assert d["MFDS/MFDS-GMP-GUIDE/2.가"].tables
    assert "[표 1]" in d["MFDS/MFDS-GMP-GUIDE/2.가"].text


def test_numbered_english_pdf_chain_annex_and_stop_heading(rules: Any) -> None:
    res = run(fx.english_pdf(), "numbered", "EMA", "EMA-GMP-CH5", rules)
    keys = [d.key for d in res.drafts]
    assert keys == fx.ENGLISH_KEYS
    _snapshot("numbered_en", keys)
    d = _by_key(res)
    assert "2 hours" in d["EMA/EMA-GMP-CH5/5.2"].text  # a number in a sentence is no boundary
    assert "5.3.1.1" in d["EMA/EMA-GMP-CH5/5.3.1"].text  # deeper than max_depth stays in body
    assert "1. Virtual reference one." in d["EMA/EMA-GMP-CH5/h.1"].text  # after References
    assert all("Virtual Agency" not in dr.text for dr in res.drafts)  # running header dropped


def test_law_cfr_paragraphs_and_roman_i(rules: Any) -> None:
    res = run(fx.CFR_HTML, "law_cfr", "FDA", "21CFR211", rules)
    keys = [d.key for d in res.drafts]
    assert keys == fx.CFR_KEYS
    _snapshot("law_cfr", keys)
    d = _by_key(res)
    assert "(1) Each procedure" in d["FDA/21CFR211/211.100(a)"].text
    assert "(ii)" in d["FDA/21CFR211/211.100(i)"].text  # roman ii after the letter i stays body


def test_whole_is_one_clause(rules: Any) -> None:
    res = run(fx.HTML_PAGE, "whole", "OTH-AU", "AU-NOTICE", rules)
    assert [d.key for d in res.drafts] == ["OTH-AU/AU-NOTICE/h.1"]


def test_unknown_method_fails(rules: Any) -> None:
    with pytest.raises(InvalidError, match="no splitter"):
        split([], "baseline", SplitContext("A", "B", None), rules)


def test_choose_method_order() -> None:
    assert (
        choose_method({"parse": {"method": "numbered"}}, {"parse": {"method": "whole"}}) == "whole"
    )
    assert (
        choose_method({"parse": {"method": "numbered"}, "api": {"kind": "law"}}, {}) == "numbered"
    )
    assert choose_method({"api": {"kind": "admrul"}}, None) == "law_kr"
    assert choose_method({"api": {"kind": "ecfr"}}, None) == "law_cfr"
    assert choose_method({}, None) == "numbered"


# --- clause_key rules 1-6 ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "want"),
    [
        ("12조", "제12조"),  # rule 2: replace
        ("제 12 조", "제12조"),  # rule 2: spaces
        ("제１２조", "제12조"),  # rule 2: NFKC full width
        ("§ 211.68", "211.68"),
        ("①", "c1"),  # rule 1
        ("⑳", "c20"),
        ("1.", "1"),  # rule 3
        ("가.", "가"),
        ("1)", "1)"),
        ("IV", "IV"),  # rule 4: case kept
        ("[별표 1]", "별표1"),
        ("별지 제3호서식", "서식3"),
    ],
)
def test_normalize_segment(rules: Any, raw: str, want: str) -> None:
    assert normalize_segment(raw, rules) == want


def test_invalid_segment_is_not_rewritten(rules: Any) -> None:
    seg = normalize_segment("제1조#", rules)
    assert seg == "제1조#"  # rule 5: no silent rewrite
    assert key_error("LAW", "LAW-1", [seg])
    with pytest.raises(InvalidError):
        make_key("LAW", "LAW-1", [seg])
    assert make_key("LAW", "LAW-1", ["부칙", "제1조"]) == "LAW/LAW-1/부칙/제1조"


def _blocks(*texts: str) -> list[dict[str, Any]]:
    bl = BlockList("html")
    for t in texts:
        bl.add("paragraph", t)
    return bl.items


def test_duplicate_and_invalid_keys_are_counted(rules: Any) -> None:
    blocks = _blocks("제1조(목적) 하나.", "제1조(목적) 둘.", "제2조#(x) 셋.")
    assign_labels(blocks, rules.method("law_kr"))
    res = split(blocks, "law_kr", SplitContext("LAW", "LAW-1", "t"), rules)
    assert res.duplicated == 1
    assert not res.invalid_keys  # `제2조#` is not a label, it stays in 제1조's body
    res = split(blocks, "law_kr", SplitContext("LAW", "LAW 1", "t"), rules)
    assert res.invalid_keys  # rule 6: a doc_id outside the alphabet fails, never rewritten


def test_numbered_skips_and_out_of_chain_numbers(rules: Any) -> None:
    blocks = _blocks("1. 처음 문장이다.", "4. 건너뛴 번호이다.", "9. 사슬 밖 번호이다.")
    assign_labels(blocks, rules.method("numbered"))
    res = split(blocks, "numbered", SplitContext("X", "X-1", "t"), rules)
    assert [d.key for d in res.drafts] == ["X/X-1/1", "X/X-1/4"]
    assert res.skipped == 2
    assert "9. 사슬 밖" in res.drafts[-1].text


def test_addendum_identity_and_own_choice() -> None:
    assert addendum_identity("부칙 <제20592호, 2024. 12. 20.>") == ("20592", "2024-12-20")
    assert addendum_identity("부칙 <2024. 13. 40.>") == (None, None)
    heads = [
        {"block_id": "b1", "text": "부칙 <제1호, 2020. 1. 1.>"},
        {"block_id": "b2", "text": "부칙 <제2호, 2021. 1. 1.>"},
    ]
    ctx = SplitContext("A", "B", None, promulgation_no="제2호")
    assert own_addendum(heads, ctx) == "b2"
    assert own_addendum(heads, SplitContext("A", "B", None)) is None
    two = [*heads, {"block_id": "b3", "text": "부칙 <제2호, 2021. 1. 1.>"}]
    assert own_addendum(two, ctx) is None  # ambiguous


# --- headers ------------------------------------------------------------------------------------


def test_mark_headers_needs_min_pages_and_patterns() -> None:
    bl = BlockList("pdfplumber")
    for page in (1, 2, 3):
        bl.add("paragraph", "Agency page " + str(page), page=page)
        bl.add("paragraph", "Body " + "x" * page + ".", page=page)
    blocks = bl.items
    assert mark_headers([dict(b) for b in blocks], min_pages=4) == 0
    assert mark_headers([dict(b) for b in blocks], min_pages=4, footer_patterns=[r"^Body x\."]) == 1
    copy = [dict(b) for b in blocks]
    assert mark_headers(copy, min_pages=3) == 3
    assert [b["type"] for b in copy].count("header_footer") == 3


def test_law_kr_inline_heading_from_a_file(rules: Any) -> None:
    blocks = _blocks("제1조(목적) 이 규정은 예시이다.", "제2조 삭제 <2020. 1. 1.>", "제3조 제목뿐")
    assign_labels(blocks, rules.method("law_kr"))
    res = split(blocks, "law_kr", SplitContext("LAW", "LAW-1", "가상 규정"), rules)
    first, second, third = res.drafts
    assert first.section_path == ["가상 규정", "제1조(목적)"]
    assert first.text == "이 규정은 예시이다."
    assert second.is_deleted
    assert second.text == "삭제 <2020. 1. 1.>"
    assert third.section_path[-1] == "제3조"
    assert third.text == "제목뿐"
