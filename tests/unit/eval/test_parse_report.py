"""eval/parse_report.py (07-parse-ingest-kb.md 6.2)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

if sys.version_info < (3, 12):  # noqa: UP036 - ingest.parse needs 3.12; py39 collects tests/unit
    pytest.skip("parse runs on 3.12", allow_module_level=True)

from eval import parse_report
from tests.unit.helpers import REPO_ROOT


def _write(
    root: Path, source: str, doc: str, method: str, keys: list[str] | None, **report: object
) -> None:
    d = root / source / doc / ("a" * 64) / "parse-0.1.0+kordoc-1+rules-00000000"
    d.mkdir(parents=True)
    base = {
        "schema_version": "1.0",
        "doc_id": doc,
        "version_id": "2024-01-01",
        "parser_version": d.name,
        "method": method,
        "clause_count": len(keys or []),
        "expected_clauses": None,
        "coverage": {"missing": 0},
        "length": {"p95_tokens": 12.0},
        "schema_ok": {"blocks": True, "clauses": keys is not None},
        "verdict": "ok",
        "review_kinds": [],
        **report,
    }
    (d / "report.json").write_text(json.dumps(base), encoding="utf-8")
    if keys is not None:
        clauses = {"clauses": [{"clause_key": source + "/" + doc + "/" + k} for k in keys]}
        (d / "clauses.json").write_text(json.dumps(clauses), encoding="utf-8")


def test_positional_ratio() -> None:
    assert parse_report.positional_ratio([], "stable") == 0.0
    assert parse_report.positional_ratio([{"clause_key": "A/B/1"}], "positional") == 1.0
    keys = [{"clause_key": "A/B/제1조"}, {"clause_key": "A/B/h.1"}]
    assert parse_report.positional_ratio(keys, "stable") == 0.5


def test_table_and_csv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.copytree(REPO_ROOT / "config", tmp_path / "config")
    shutil.copytree(REPO_ROOT / "contracts", tmp_path / "contracts")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(tmp_path))
    parsed = tmp_path / "p"
    _write(
        parsed,
        "LAW",
        "LAW-1",
        "law_kr",
        ["제1조", "제2조"],
        expected_clauses=4,
        verdict="review",
        review_kinds=["parse_below"],
    )
    _write(parsed, "EMA", "EMA-1", "numbered", ["0", "5.1"])
    _write(parsed, "MFDS", "MFDS-1", "law_kr", None)
    assert parse_report.main(["--parsed", "p", "--out", "t.csv"]) == 0
    text = capsys.readouterr().out
    assert text.splitlines()[0].startswith("| source | doc_id |")
    rows = (tmp_path / "t.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0] == ",".join(parse_report.COLUMNS)
    by_doc = {r.split(",")[1]: r.split(",") for r in rows[1:]}
    assert by_doc["LAW-1"][7] == "0.5"  # 2 of 4 expected
    assert by_doc["EMA-1"][10] == "1.0"
    assert by_doc["MFDS-1"][11] == "failed"
    assert by_doc["LAW-1"][12] == "parse_below"


def test_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert parse_report.main(["--parsed", "none"]) == 2
    with pytest.raises(SystemExit, match="working folder"):
        parse_report.main(["--parsed", "/"])
