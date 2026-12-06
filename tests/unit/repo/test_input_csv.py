"""Column checks for config/targets_public.csv and config/s1_sample.csv (content is not changed).

Rules: 05-contracts.md 10 #18 (11 input columns), 04-data-model.md 7.1 (site_code).
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

import pytest

from rqa_common.enums import Agency, DocType, FetchRoute, Kind, values
from tests.unit.helpers import REPO_ROOT

TARGETS = REPO_ROOT / "config/targets_public.csv"
SAMPLE = REPO_ROOT / "config/s1_sample.csv"
INPUT_COLUMNS = [
    "site_code",
    "url",
    "source",
    "stratum",
    "category",
    "title",
    "kind",
    "doc_type",
    "fetch",
    "dup_of",
    "note",
]
SAMPLE_COLUMNS = [*INPUT_COLUMNS, "pick", "pick_reason"]
SITE_CODE_RE = re.compile(r"^PUB-([A-Z]+(?:-[A-Z]+)?)-(\d{3})$")
STRATA = {"LAW", "MFDS", "FDA", "EMA", "ICH", "WHO", "EC", "OTHER"}


def read(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), path.name + " must keep its UTF-8 BOM"
    reader = csv.DictReader(raw.decode("utf-8-sig").splitlines())
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def check_rows(rows: list[dict[str, Any]]) -> list[str]:
    """Problems in input rows (empty list = fine)."""
    problems: list[str] = []
    seen: set[str] = set()
    for row in rows:
        code = row["site_code"]
        m = SITE_CODE_RE.match(code)
        if not m:
            problems.append(code + ": bad site_code")
            continue
        if code in seen:
            problems.append(code + ": duplicate")
        seen.add(code)
        if m.group(1) != row["source"]:
            problems.append(code + ": source differs from the code")
        if row["source"] not in values(Agency):
            problems.append(code + ": unknown source")
        expected = row["source"] if row["source"] in STRATA else "OTHER"
        if row["stratum"] != expected:
            problems.append(code + ": stratum should be " + expected)
        for col, enum in (("kind", Kind), ("doc_type", DocType), ("fetch", FetchRoute)):
            if row[col] not in values(enum):
                problems.append(code + ": unknown " + col + " " + repr(row[col]))
        if not row["url"].startswith("https://"):
            problems.append(code + ": url is not https")
    return problems


def test_targets_columns_and_rows() -> None:
    header, rows = read(TARGETS)
    assert header == INPUT_COLUMNS
    assert len(rows) == 247
    assert check_rows(rows) == []
    codes = {r["site_code"] for r in rows}
    dangling = [r["dup_of"] for r in rows if r["dup_of"] and r["dup_of"] not in codes]
    assert dangling == []


def test_sample_columns_rows_and_membership() -> None:
    header, rows = read(SAMPLE)
    assert header == SAMPLE_COLUMNS
    assert len(rows) == 50
    assert check_rows(rows) == []
    targets = {r["site_code"]: r for r in read(TARGETS)[1]}
    for row in rows:
        assert row["site_code"] in targets, row["site_code"]
        assert {k: row[k] for k in INPUT_COLUMNS} == targets[row["site_code"]]
        assert row["pick"] in {"equal_interval", "must"}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"site_code": "PUB-LAW-1"}, "bad site_code"),
        ({"source": "MFDS"}, "source differs"),
        ({"stratum": "OTHER"}, "stratum should be LAW"),
        ({"kind": "law"}, "unknown kind"),
        ({"fetch": "ftp"}, "unknown fetch"),
        ({"url": "http://example.com/x"}, "url is not https"),
    ],
)
def test_check_rows_catches_bad_rows(change: dict[str, str], problem: str) -> None:
    row = {
        "site_code": "PUB-LAW-001",
        "url": "https://example.com/law",
        "source": "LAW",
        "stratum": "LAW",
        "kind": "regulation",
        "doc_type": "regulation",
        "fetch": "api_law",
    }
    assert check_rows([row]) == []
    row.update(change)
    assert any(problem in p for p in check_rows([row]))


def test_check_rows_catches_duplicates_and_other_stratum() -> None:
    row = {
        "site_code": "PUB-OTH-CA-001",
        "url": "https://example.com/ca",
        "source": "OTH-CA",
        "stratum": "OTHER",
        "kind": "regulation",
        "doc_type": "guidance",
        "fetch": "http",
    }
    assert check_rows([row]) == []
    assert any("duplicate" in p for p in check_rows([row, dict(row)]))
