"""eval/golden_docs.py -> config/golden_docs.csv (06-collect-dates.md 2.1 · 4.4, D-031)."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from eval import golden_docs as g
from tests.unit.helpers import REPO_ROOT

GOLDEN = REPO_ROOT / "inputs/golden/v0.1/sample_list_v0.1.csv"
TARGETS = REPO_ROOT / "config/targets_public.csv"


def _codes(path: Path) -> list[str]:
    reader = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"), newline=""))
    return [r["site_code"] for r in reader]


def test_committed_file_is_regenerated_byte_for_byte(tmp_path: Path) -> None:
    out = tmp_path / "golden_docs.csv"
    assert g.main(["--golden", str(GOLDEN), "--input", str(TARGETS), "--out", str(out)]) == 0
    assert out.read_bytes() == (REPO_ROOT / "config/golden_docs.csv").read_bytes()
    assert g.build(GOLDEN, TARGETS) == out.read_bytes()  # same bytes on a second run


def test_golden_rows_are_the_24_in_golden_rows_in_input_order() -> None:
    codes = _codes(REPO_ROOT / "config/golden_docs.csv")
    assert len(codes) == 24
    order = _codes(TARGETS)
    assert codes == sorted(codes, key=order.index)


def test_first_run_input_is_64_rows_with_10_overlapping() -> None:
    sample = set(_codes(REPO_ROOT / "config/s1_sample.csv"))
    golden = set(_codes(REPO_ROOT / "config/golden_docs.csv"))
    assert (len(sample & golden), len(sample | golden)) == (10, 64)


def test_flag_is_read_loosely_and_unknown_codes_fail() -> None:
    rows = [
        {"site_code": "A", "in_golden": " y "},
        {"site_code": "B", "in_golden": "N"},
        {"site_code": "C", "in_golden": ""},
    ]
    assert g.golden_codes(rows) == {"A"}
    targets = [{"site_code": "B"}, {"site_code": "A"}]
    assert g.select(targets, {"A", "B"}) == targets
    with pytest.raises(g.GoldenError, match="not in the input list: Z"):
        g.select(targets, {"A", "Z"})


def test_missing_columns_fail(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("site_code,flag\nA,Y\n", encoding="utf-8")
    with pytest.raises(g.GoldenError, match="in_golden"):
        g.build(bad, TARGETS)
    with pytest.raises(g.GoldenError, match="misses columns"):
        g.build(GOLDEN, bad)
    assert g.main(["--golden", str(bad), "--input", str(TARGETS)]) == 2
    assert "golden_docs:" in capsys.readouterr().err


def test_stdout_output(capsys: pytest.CaptureFixture[str]) -> None:
    assert g.main(["--golden", str(GOLDEN), "--input", str(TARGETS)]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("﻿site_code,url,")
    assert "24 rows" in captured.err
