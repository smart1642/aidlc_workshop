"""`GET /api/collect/results` (11-web.md 9 #1 · 14, WB-10, D-169): CSV rows as JSON with the
version history, agency / status / check filters equal to the CSV rows, list rules, roles."""

from __future__ import annotations

import csv
import io
from decimal import Decimal
from typing import Any

from web_helpers import RUN, Env, GsiRegistry, res_item

from rqa_common.collect_result import BOM, COLUMNS

VER_SK = "VER#2024-08-01#41be"


def _registry() -> GsiRegistry:
    linked = {
        "linked_sk": VER_SK,
        "row_status": "NEW",
        "reason": "",
        "version_name": "제2024-30호",
        "effective_date": "2024-08-01",
        "date_basis": "text_effective",
        "confidence": Decimal("0.7"),
        "check_needed": "date_conflict",
        "check_codes": ["date_conflict"],
    }
    items: list[dict[str, Any]] = [
        {"PK": "RUN", "SK": "LATEST", "run_id": RUN},
        {"PK": "RUN#" + RUN, "SK": "META", "finished_at": "2026-12-06T01:00:00Z"},
        res_item("PUB-FDA-001"),
        res_item("PUB-FDA-002", row_status="ERROR", reason="http_500"),
        {**res_item("PUB-MFDS-001", **linked), "PK": "DOC#MFDS#MFDS-GMP-REG"},
        {
            "PK": "DOC#MFDS#MFDS-GMP-REG",
            "SK": VER_SK,
            "version_id": "2024-08-01",
            "version_label": "제2024-30호",
            "version_ord": Decimal("20240801001"),
            "doc_status": "final",
            "valid_from": Decimal("20240801"),
            "valid_to": Decimal("99991231"),
            "date_basis": "text_effective",
            "effective_date": "2024-08-01",
            "revision_counts": {"substantive": Decimal("2")},
        },
        {
            "PK": "DOC#MFDS#MFDS-GMP-REG",
            "SK": "VER#2021-03-01#9a00",
            "version_id": "2021-03-01",
            "version_ord": Decimal("20210301001"),
            "doc_status": "final",
            "valid_from": Decimal("20210301"),
            "valid_to": Decimal("20240801"),
        },
    ]
    return GsiRegistry(items)


def _csv_rows(env: Env) -> dict[str, dict[str, str]]:
    body = env.client().get("/api/collect/results.csv").content
    reader = csv.DictReader(io.StringIO(body[len(BOM) :].decode("utf-8"), newline=""))
    return {row["site_code"]: row for row in reader}


def _cell(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return format(value, ".2f")
    return "" if value is None else str(value)


def test_rows_with_history_and_source() -> None:
    env = Env(registry=_registry())
    body = env.client().get("/api/collect/results").json()
    assert body["run_id"] == RUN
    assert body["next_cursor"] is None
    assert [r["site_code"] for r in body["items"]] == ["PUB-FDA-001", "PUB-FDA-002", "PUB-MFDS-001"]
    mfds = body["items"][2]
    assert mfds["source"] == "MFDS"
    assert [h["version_id"] for h in mfds["history"]] == ["2024-08-01", "2021-03-01"]
    assert mfds["history"][0]["valid_to"] == "9999-12-31"
    assert mfds["history"][0]["revision_counts"] == {"substantive": 2}
    assert mfds["confidence"] == 0.7
    assert mfds["is_current"] is True


def test_filtered_rows_equal_the_csv_rows() -> None:
    env = Env(registry=_registry())
    csv_rows = _csv_rows(env)
    queries = [
        ({"agency": "MFDS"}, ["PUB-MFDS-001"]),
        ({"status": "ERROR"}, ["PUB-FDA-002"]),
        ({"check": "any"}, ["PUB-MFDS-001"]),
        ({"check": "date_conflict", "agency": "FDA"}, []),
        ({"agency": "FDA", "status": "BLOCKED"}, ["PUB-FDA-001"]),
    ]
    for params, expected in queries:
        items = env.client().get("/api/collect/results", params=params).json()["items"]
        assert [r["site_code"] for r in items] == expected, params
        for row in items:
            assert {c: _cell(row[c]) for c in COLUMNS} == csv_rows[row["site_code"]]


def test_paging_and_explicit_run() -> None:
    env = Env(registry=_registry())
    first = env.client().get("/api/collect/results", params={"limit": 2}).json()
    assert len(first["items"]) == 2
    assert first["next_cursor"]
    rest = (
        env.client()
        .get(
            "/api/collect/results",
            params={"limit": 2, "cursor": first["next_cursor"], "run_id": RUN},
        )
        .json()
    )
    assert [r["site_code"] for r in rest["items"]] == ["PUB-MFDS-001"]
    none = env.client().get("/api/collect/results", params={"run_id": "collect-2020-01-01"})
    assert none.json() == {"run_id": None, "items": [], "next_cursor": None}
    empty = Env(registry=GsiRegistry()).client().get("/api/collect/results").json()
    assert empty["run_id"] is None


def test_bad_filters_are_400_and_login_needed() -> None:
    env = Env(registry=_registry())
    for params, field in [
        ({"agency": "fda"}, "agency"),
        ({"status": "DONE"}, "status"),
        ({"check": "maybe"}, "check"),
        ({"run_id": "x/y"}, "run_id"),
        ({"limit": 0}, "limit"),
        ({"cursor": "@@"}, "cursor"),
    ]:
        r = env.client().get("/api/collect/results", params=params)
        assert (r.status_code, r.json()["error"]["detail"]) == (400, field), params
    assert env.anonymous().get("/api/collect/results").status_code == 401
