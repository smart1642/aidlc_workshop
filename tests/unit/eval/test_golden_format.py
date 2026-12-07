"""Golden set formats (agent-docs/design/12-eval.md 1, 15-test-strategy.md 4.8 "골든셋 형식")."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

import yaml

from eval import golden as G
from rqa_common.errors import ForbiddenError, InvalidError
from tests.unit.helpers import REPO_ROOT

GOLDEN = REPO_ROOT / "tests" / "golden"


def _item(**kw: object) -> dict[str, object]:
    base: dict[str, object] = json.loads((GOLDEN / "qa" / "template.jsonl").read_text("utf-8"))
    base.update(kw)
    return base


def test_templates_pass_their_schema() -> None:
    qa = G.load_qa(GOLDEN / "qa" / "template.jsonl", REPO_ROOT)
    assert len(qa.rows) == 1
    assert qa.rows[0]["status"] == "draft"
    assert G.qa_format_problems(qa.rows[0]) == []
    dates = G.load_dates(GOLDEN / "dates" / "template.csv", REPO_ROOT)
    assert len(dates.rows) == 1
    assert G.dates_format_problems(dates.rows[0]) == []
    parse = yaml.safe_load((GOLDEN / "parse" / "template" / "expected.yaml").read_text("utf-8"))
    assert G.schema_errors("parse", parse) == []


def test_qa_format_catches_bad_values() -> None:
    bad = _item(type="opinion", split="train", status="final", qid="X1")
    problems = G.qa_format_problems(bad)
    assert any(p.startswith("type") for p in problems)
    assert any(p.startswith("split") for p in problems)
    assert any(p.startswith("status") for p in problems)
    assert any(p.startswith("qid") for p in problems)


def test_qa_excerpt_limits_and_locator_rules() -> None:
    long_quote = {"doc": "D", "clause_key": None, "page": None, "quote": "x" * 301}
    many = [{"doc": "D", "clause_key": "k", "page": None, "quote": "q"}] * 4
    problems = G.qa_format_problems(_item(gold=[long_quote]))
    assert any(p.startswith("gold/0/quote") for p in problems)
    assert any(p.startswith("gold") for p in G.qa_format_problems(_item(gold=many)))
    meta = {"doc": "D", "clause_key": "A/D/1", "page": None, "quote": "q", "locator": "doc_meta"}
    assert "gold: doc_meta gold has a clause_key" in G.qa_format_problems(_item(gold=[meta]))
    na = _item(type="no_answer")
    assert "gold: a no_answer item has no gold" in G.qa_format_problems(na)
    assert "as_of: not a calendar date" in G.qa_format_problems(_item(as_of="2026-02-30"))


def test_dates_format_calendar_and_skip_fields() -> None:
    row = G.load_dates(GOLDEN / "dates" / "template.csv", REPO_ROOT).rows[0]
    row = {**row, "skip_fields": "", "enacted_date": "2026-02-30", "revised_date": "2026-03"}
    problems = G.dates_format_problems(row)
    assert "enacted_date: not YYYY-MM-DD (2026-02-30)" in problems
    assert "revised_date: not YYYY-MM-DD (2026-03)" in problems
    row["skip_fields"] = "enacted_date;revised_date"
    assert G.dates_format_problems(row) == []
    row["annotator"] = "someone"
    assert any(p.startswith("annotator") for p in G.dates_format_problems(row))


def test_parse_qa_jsonl_yaml_and_errors() -> None:
    line = json.dumps(_item(), ensure_ascii=False)
    assert G.parse_qa((line + "\n\n" + line).encode()) == [_item(), _item()]
    assert G.parse_qa(yaml.safe_dump([_item()]).encode(), "g.yaml") == [_item()]
    with pytest.raises(InvalidError, match="without BOM"):
        G.parse_qa(b"\xef\xbb\xbf" + line.encode())
    with pytest.raises(InvalidError, match="not JSON"):
        G.parse_qa(b"{oops")
    with pytest.raises(InvalidError, match="list of items"):
        G.parse_qa(b"a: 1", "g.yml")
    with pytest.raises(InvalidError, match="not an object"):
        G.parse_qa(b"[1, 2]\n")


def test_dates_missing_columns_and_bom(tmp_path: Path) -> None:
    f = tmp_path / "d.csv"
    f.write_bytes(b"\xef\xbb\xbfsite_code,url\nPUB-EMA-001,u\n")
    with pytest.raises(InvalidError, match="misses columns"):
        G.load_dates(f, tmp_path)


def test_golden_sha_and_inside(tmp_path: Path) -> None:
    f = tmp_path / "g.jsonl"
    f.write_text(json.dumps(_item()) + "\n", encoding="utf-8")
    first = G.load_qa("g.jsonl", tmp_path).sha
    assert len(first) == 12
    f.write_text(json.dumps(_item(qid="G01")) + "\n", encoding="utf-8")
    assert G.load_qa("g.jsonl", tmp_path).sha != first
    with pytest.raises(ForbiddenError):
        G.inside("../outside.jsonl", tmp_path)


def test_select_split() -> None:
    items = [_item(qid="G01"), _item(qid="G02", split="test")]
    assert [i["qid"] for i in G.select_split(items, "test")] == ["G02"]
    assert len(G.select_split(items, "all")) == 2
    with pytest.raises(InvalidError):
        G.select_split(items, "train")
