"""rqa_common.collect_result: 18 columns, BOM/CRLF, empty rules, formula guard (05-contracts 4)."""

from __future__ import annotations

import copy
import csv
import io
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

import pytest

from rqa_common import collect_result as cr
from rqa_common import schemas
from rqa_common.errors import InvalidError
from tests.unit.helpers import EXAMPLES, REPO_ROOT, load_json

pytestmark = pytest.mark.py39

TODAY = date(2026, 12, 6)
FIXTURE = REPO_ROOT / "tests/fixtures/collect_result/rows.json"
# Column order of the contract, written out once more on purpose (05-contracts.md 4).
CONTRACT_ORDER = (
    "site_code,url,kind,version_name,enacted_date,effective_date,revised_date,date_basis,"
    "date_snippet,confidence,is_current,status,reason_summary,reason_quote,source_url,"
    "check_needed,ref_enfc,diff_vs_ref"
)


class GsiRegistry:
    """Registry stand-in with the GSI2 query of rows_for_run (no AWS)."""

    def __init__(self, items: list[dict[str, Any]]) -> None:
        self.items = {(i["PK"], i["SK"]): copy.deepcopy(i) for i in items}
        self.queries: list[tuple[str, Optional[str]]] = []

    def get(self, pk: str, sk: str) -> Optional[dict[str, Any]]:
        item = self.items.get((pk, sk))
        return copy.deepcopy(item) if item else None

    def query(
        self, pk: str, sk_prefix: Optional[str] = None, *, index: Optional[str] = None
    ) -> list[dict[str, Any]]:
        self.queries.append((pk, index))
        assert index == "GSI2"
        rows = [i for i in self.items.values() if i.get("res_run_id") == pk]
        return list(reversed(rows))  # any order: rows_for_run sorts

    def transact(self, ops: list[dict[str, Any]]) -> None:  # pragma: no cover - not used
        raise NotImplementedError


def res(site: str, run: str = "collect-2026-12-06", **kw: Any) -> dict[str, Any]:
    item = {
        "PK": "DOC#FDA#" + site,
        "SK": "RES#" + run + "#" + site,
        "site_code": site,
        "url": "https://example.org/" + site,
        "kind": "regulation",
        "version_name": "",
        "enacted_date": "",
        "effective_date": "",
        "revised_date": "",
        "date_basis": "",
        "date_snippet": "",
        "confidence": None,
        "row_status": "BLOCKED",
        "reason": "manual_required",
        "reason_summary": "",
        "reason_quote": "",
        "source_url": "",
        "check_needed": "",
        "check_codes": [],
        "linked_sk": "",
        "res_run_id": run,
        "fetched_at": "2026-12-06T01:00:00Z",
    }
    item.update(kw)
    return item


def ver(site: str, sk: str, **kw: Any) -> dict[str, Any]:
    item = {
        "PK": "DOC#FDA#" + site,
        "SK": sk,
        "doc_status": "final",
        "valid_from": 20240801,
        "valid_to": 99991231,
    }
    item.update(kw)
    return item


def registry() -> GsiRegistry:
    vsk = "VER#2024-08-01#abc"
    return GsiRegistry(
        [
            res(
                "PUB-FDA-002",
                row_status="NEW",
                version_name="Rev. 1",
                effective_date="2024-08-01",
                revised_date="2024-07-01",
                date_basis="text_effective",
                date_snippet="Date for coming into effect: 1 August 2024",
                confidence=Decimal("0.95"),
                linked_sk=vsk,
                source_url="https://example.org/f.pdf",
            ),
            ver("PUB-FDA-002", vsk),
            res("PUB-FDA-001"),
            res(
                "PUB-FDA-003",
                row_status="UNCHANGED",
                effective_date="2026-12-01",
                date_basis="collection",
                confidence=0.3,
                check_needed="collection_only",
                linked_sk="VER#2026-12-01#def",
            ),
            ver("PUB-FDA-003", "VER#2026-12-01#def", valid_from=10000101),
            res("PUB-FDA-009", run="collect-2026-12-05"),
            {"PK": "RUN", "SK": "LATEST", "run_id": "collect-2026-12-06"},
        ]
    )


def parse_csv(data: bytes) -> list[list[str]]:
    assert data.startswith(cr.BOM)
    return list(csv.reader(io.StringIO(data[len(cr.BOM) :].decode("utf-8"), newline="")))


def test_rows_for_run_reads_one_run_sorted_with_is_current() -> None:
    reg = registry()
    rows = cr.rows_for_run("collect-2026-12-06", registry=reg, today=TODAY)
    assert [r["site_code"] for r in rows] == ["PUB-FDA-001", "PUB-FDA-002", "PUB-FDA-003"]
    assert reg.queries == [("collect-2026-12-06", "GSI2")]
    blocked, new, unchanged = rows
    assert (blocked["is_current"], blocked["confidence"], blocked["version_name"]) == (
        False,
        "",
        "",
    )
    assert (new["is_current"], new["confidence"], new["effective_date"]) == (
        True,
        0.95,
        "2024-08-01",
    )
    # the collection basis empties effective_date (05-contracts.md 4 column 6)
    assert (unchanged["effective_date"], unchanged["check_needed"]) == ("", "collection_only")
    assert unchanged["is_current"] is True  # valid_from unknown (10000101) <= today
    assert all(list(r) == list(cr.COLUMNS) for r in rows)
    assert all(r["ref_enfc"] == "" and r["diff_vs_ref"] == "" for r in rows)
    assert cr.check_rows(rows) == []


def test_rows_for_run_defaults_to_the_latest_run_and_empty_without_one() -> None:
    reg = registry()
    assert len(cr.rows_for_run(registry=reg, today=TODAY)) == 3
    assert cr.rows_for_run(registry=GsiRegistry([]), today=TODAY) == []
    assert cr.rows_for_run("collect-1999-01-01", registry=reg, today=TODAY) == []


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ({"doc_status": "final", "valid_from": 20240801, "valid_to": 99991231}, True),
        ({"doc_status": "final", "valid_from": 20261206, "valid_to": 99991231}, True),
        ({"doc_status": "final", "valid_from": 20261207, "valid_to": 99991231}, False),
        ({"doc_status": "final", "valid_from": 20240801, "valid_to": 20261206}, False),
        ({"doc_status": "draft", "valid_from": 20240801, "valid_to": 99991231}, False),
        ({"doc_status": "final"}, False),
        (None, False),
    ],
)
def test_is_current_window(version: Optional[dict[str, Any]], expected: bool) -> None:
    assert cr.is_current(version, TODAY) is expected


def test_linked_version_missing_counts_as_no_version() -> None:
    row = cr.result_row(
        res("PUB-FDA-004", row_status="NEW", effective_date="2024-01-01", linked_sk="VER#x"),
        None,
        TODAY,
    )
    assert (row["effective_date"], row["is_current"]) == ("", False)


def test_to_csv_header_bom_crlf_and_values() -> None:
    rows = cr.rows_for_run(registry=registry(), today=TODAY)
    data = cr.to_csv(rows)
    assert data[:3] == b"\xef\xbb\xbf"
    assert data.count(b"\r\n") == 4
    assert b"\n" not in data.replace(b"\r\n", b"")
    table = parse_csv(data)
    assert ",".join(table[0]) == CONTRACT_ORDER
    assert len(table[0]) == 18
    assert table[2][9:12] == ["0.95", "true", "NEW"]
    assert table[1][9:11] == ["", "false"]


def test_to_csv_header_only_without_rows() -> None:
    assert cr.to_csv([]) == cr.BOM + (CONTRACT_ORDER + "\r\n").encode()


def test_formula_injection_guard_on_string_cells_only() -> None:
    row = dict.fromkeys(cr.COLUMNS, "")
    row.update(
        site_code="PUB-FDA-001",
        kind="regulation",
        status="NEW",
        url="=cmd|' /C calc'!A0",
        version_name="+R2",
        date_snippet='-1, "quoted"\nline',
        reason_summary="@SUM(A1)",
        reason_quote="safe",
        source_url="@x",
        confidence=0.9,
        is_current=False,
    )
    table = parse_csv(cr.to_csv([row]))
    cells = dict(zip(table[0], table[1]))
    assert cells["url"] == "'=cmd|' /C calc'!A0"
    assert cells["version_name"] == "'+R2"
    assert cells["date_snippet"] == '\'-1, "quoted"\nline'  # RFC 4180 round trip
    assert cells["reason_summary"] == "'@SUM(A1)"
    assert cells["reason_quote"] == "safe"
    assert cells["source_url"] == "'@x"
    assert cells["site_code"] == "PUB-FDA-001"
    assert row["url"].startswith("=")  # values themselves are untouched


def test_to_csv_rejects_unknown_columns_and_bad_values() -> None:
    with pytest.raises(InvalidError):
        cr.to_csv([{"site_code": "A", "extra": 1}])
    with pytest.raises(InvalidError):
        cr.result_row(
            res("PUB-FDA-002", row_status="NEW", linked_sk="V", confidence="high"),
            {"doc_status": "final"},
            TODAY,
        )
    with pytest.raises(InvalidError):
        cr.result_row(res("PUB-FDA-002", row_status="FAILED"), None, TODAY)
    with pytest.raises(InvalidError, match="out of contract"):
        cr.check_values(
            {
                "site_code": "A",
                "url": "u",
                "kind": "regulation",
                "status": "NEW",
                "check_needed": "",
                "effective_date": "2024/08/01",
            }
        )


def test_check_rows_rules() -> None:
    ok = {"site_code": "A", "status": "NEW", "date_basis": "text", "check_needed": ""}
    no_date = {
        "site_code": "B",
        "status": "UNCHANGED",
        "date_basis": "collection",
        "check_needed": "",
    }
    blocked = {"site_code": "C", "status": "BLOCKED", "check_needed": ""}
    ref = {"site_code": "D", "status": "BLOCKED", "ref_enfc": "2024-01-01"}
    assert cr.check_rows([ok, blocked]) == []
    assert cr.check_rows([no_date, ref]) == [
        "B: no date and no check_needed",
        "D: ref_enfc / diff_vs_ref must stay empty",
    ]


def test_example_and_fixture_rows_match_the_contract() -> None:
    example = load_json(EXAMPLES / "collect_result.json")
    schemas.parse(schemas.CollectResultRow, example)
    table = parse_csv(cr.to_csv([{k: v for k, v in example.items() if k != "schema_version"}]))
    assert table[1][0] == "PUB-MFDS-001"
    for row in json.loads(FIXTURE.read_text(encoding="utf-8")):
        schemas.parse(schemas.CollectResultRow, row)


def test_cli_writes_the_fixture_csv(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "rows.json").write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    assert cr.main(["--rows", "rows.json", "--out", "out.csv"], root=tmp_path) == 0
    data = (tmp_path / "out.csv").read_bytes()
    table = parse_csv(data)
    assert ",".join(table[0]) == CONTRACT_ORDER
    assert len(table) == 6
    judged = [r for r in table[1:] if r[11] in ("NEW", "CHANGED", "UNCHANGED")]
    assert all(any(r[4:7]) or r[7] not in ("", "collection") or r[15] for r in judged)
    assert "5 rows" in capsys.readouterr().out


def test_cli_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "obj.json").write_text("{}", encoding="utf-8")
    bad = [
        {"site_code": "X", "url": "u", "kind": "regulation", "status": "NEW", "check_needed": ""}
    ]
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    assert cr.main(["--rows", "../rows.json", "--out", "o.csv"], root=tmp_path) == 2
    assert cr.main(["--rows", "obj.json", "--out", "o.csv"], root=tmp_path) == 2
    assert cr.main(["--rows", "bad.json", "--out", "o.csv"], root=tmp_path) == 1
    err = capsys.readouterr().err
    assert "outside" in err
    assert "X: no date and no check_needed" in err


def test_today_kst_crosses_midnight() -> None:
    assert cr.today_kst(datetime(2026, 12, 5, 15, 30, tzinfo=timezone.utc)) == date(2026, 12, 6)


def test_cli_reads_one_run_of_the_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from rqa_common.ports import Runtime

    def factory(profile: Optional[str]) -> Runtime:
        assert profile == "aws"
        reg = None if profile is None else registry()
        return Runtime(None, None, None, None, reg, None)  # type: ignore[arg-type]

    args = ["--run", "latest", "--profile", "aws", "--out", "r.csv"]
    assert cr.main(args, root=tmp_path, runtime_factory=factory) == 0
    table = parse_csv((tmp_path / "r.csv").read_bytes())
    assert [r[0] for r in table[1:]] == ["PUB-FDA-001", "PUB-FDA-002", "PUB-FDA-003"]
    assert "3 rows" in capsys.readouterr().out
    empty = lambda profile: Runtime(None, None, None, None, None, None)  # noqa: E731
    assert cr.main(["--run", "x", "--out", "r.csv"], root=tmp_path, runtime_factory=empty) == 2
    assert "CONFIG_ERROR" in capsys.readouterr().err
