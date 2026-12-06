"""eval/invariants.py: loaded-data invariants (12-eval.md 8, EV-08)."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import invariants as I
from rqa_common import lifecycle
from rqa_common.adapters.fake import FakeObjectStore, FakeSql

OPEN = 99991231
P1 = "parsed/MFDS/MFDS-GMP-REG/" + "a" * 64 + "/p1/"
P2 = "parsed/MFDS/MFDS-GMP-REG/" + "b" * 64 + "/p1/"
P3 = "parsed/FDA/FDA-21CFR211/" + "c" * 64 + "/p1/"


def v(
    doc: str, ver: str, start: int, end: int, prefix: str, status: str = "final"
) -> dict[str, Any]:
    return {
        "doc_id": doc,
        "version_id": ver,
        "valid_from": start,
        "valid_to": end,
        "doc_status": status,
        "parsed_prefix": prefix,
    }


GOOD = [
    v("MFDS-GMP-REG", "2021-03-01", 20210301, 20240801, P1),
    v("MFDS-GMP-REG", "2024-08-01", 20240801, OPEN, P2),
    v("MFDS-GMP-REG", "2025-01-01", 20250101, OPEN, "", "draft"),  # drafts are not counted
    v("FDA-21CFR211", "2023-01-01", 20230101, 20250101, P3),  # withdrawn: closed, 0 current
]
KEYS = [P1 + "clauses.json", P1 + "report.json", P2 + "clauses.json", P3 + "clauses.json"]


def test_clean_load_has_no_problem() -> None:
    report = I.check(GOOD, ["FDA-21CFR211"], KEYS)
    assert report.problems == []
    assert report.counts == {"versions": 4, "finals": 3, "final_p1": 3, "parsed_p1": 3}


def test_overlap_and_current_count() -> None:
    rows = [*GOOD[:1], v("MFDS-GMP-REG", "2024-08-01", 20240701, OPEN, P2), GOOD[3]]
    assert I.version_problems(rows, ["FDA-21CFR211"]) == [
        "MFDS-GMP-REG: version windows overlap: 2021-03-01 2024-08-01"
    ]
    two_open = [v("D", "2021-01-01", 20210101, OPEN, P1), v("D", "2022-01-01", 20220101, OPEN, P2)]
    out = I.version_problems(two_open)
    assert "D: current final versions 2 != 1" in out
    # not withdrawn but closed -> 0 current is a problem; withdrawn with an open version too
    assert I.version_problems([GOOD[3]]) == ["FDA-21CFR211: current final versions 0 != 1"]
    assert I.version_problems([GOOD[1]], ["MFDS-GMP-REG"]) == [
        "MFDS-GMP-REG: current final versions 1 != 0"
    ]


def test_parsed_folder_count_and_missing() -> None:
    problems, counts = I.parsed_problems(GOOD, KEYS[:2] + KEYS[3:])
    assert "parsed folder missing in S3: " + P2 in problems
    assert "p1: final versions 3 != parsed folders 2" in problems
    extra = [*KEYS, "parsed/MFDS/OTHER/" + "d" * 64 + "/p1/clauses.json", "raw/x/y"]
    problems, counts = I.parsed_problems(GOOD, extra)
    assert counts["parsed_p1"] == 4
    assert problems == ["p1: final versions 3 != parsed folders 4"]
    # another parser version is ignored when one is chosen
    other = [*KEYS, "parsed/MFDS/X/" + "e" * 64 + "/p2/clauses.json"]
    assert I.parsed_problems(GOOD, other, "p1")[0] == []
    bad = [v("D", "2021-01-01", 20210101, OPEN, "parsed/short/")]
    assert I.parsed_problems(bad, [])[0] == ["D@2021-01-01: bad parsed_prefix"]


def test_load_rows_reads_aurora_and_s3() -> None:
    assert "'" + lifecycle.LIFECYCLE_WITHDRAWN + "'" in I.WITHDRAWN_SQL
    sql = FakeSql().on_query("lifecycle", [{"doc_id": "FDA-21CFR211"}]).on_query("kg.node", GOOD)
    store = FakeObjectStore()
    for key in KEYS:
        store.put(key, b"{}")
    versions, withdrawn, keys = I.load_rows(sql, store)
    assert I.check(versions, withdrawn, keys).problems == []


def test_cli_fixture(tmp_path: Path) -> None:
    data = {"versions": GOOD, "withdrawn": ["FDA-21CFR211"], "parsed_keys": KEYS}
    (tmp_path / "ok.json").write_text(json.dumps(data))
    out = io.StringIO()
    assert I.main(["--fixture", "ok.json"], root=tmp_path, out=out) == 0
    assert json.loads(out.getvalue())["ok"] is True
    (tmp_path / "bad.json").write_text(json.dumps({**data, "withdrawn": []}))
    assert I.main(["--fixture", "bad.json"], root=tmp_path, out=io.StringIO()) == 1
    (tmp_path / "broken.json").write_text("{")
    assert I.main(["--fixture", "broken.json"], root=tmp_path, out=io.StringIO()) == 2
    assert I.main(["--fixture", "/etc/passwd"], root=tmp_path, out=io.StringIO()) == 2
