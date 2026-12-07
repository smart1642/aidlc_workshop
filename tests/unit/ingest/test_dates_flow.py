"""P03 end to end on moto: dates in collect, the date-signature recompute, the result CSV (S2)."""

from __future__ import annotations

import csv
import io

import pytest

pytest.importorskip("moto")

from ingest.collect.handlers.deps import Deps
from rqa_common import collect_result
from tests.unit.ingest import fake_cfg as f
from tests.unit.ingest.docs import LONG_EN, make_pdf
from tests.unit.ingest.flow import DAY2, run_all

RUN1 = "collect-2026-12-04"
RUN2 = "collect-2026-12-05"
DATED = make_pdf([[LONG_EN[:120], "Date for coming into effect: 1 August 2024", LONG_EN[120:]]])
APPLIES = make_pdf([[LONG_EN[:120], "Applies from 1 May 2024", LONG_EN[120:]]])
RULE = {
    "name": "effective_date",
    "where": "text",
    "regex": r"Applies from\s*(?P<date>.{4,30})",
    "basis": "text_effective",
}


def _site(deps: Deps) -> None:
    t = deps.transport
    t.add("https://" + f.HOST + "/plain.pdf", DATED, content_type="application/pdf")  # type: ignore[attr-defined]
    t.add("https://" + f.FILES + "/direct.pdf", APPLIES, content_type="application/pdf")  # type: ignore[attr-defined]


def test_dates_reach_the_registry_and_the_csv(deps: Deps) -> None:
    _site(deps)
    _, results, _ = run_all(deps, RUN1)
    # a dated body, a body whose only date is a cover-like date, a body without a date
    assert results["PUB-FDA-001"]["check_needed"] == ""
    assert results["PUB-FDA-001"]["version_id_provisional"] == "2024-08-01"
    assert results["PUB-FDA-001"]["version_basis_provisional"] == "effective"
    assert results["PUB-FDA-003"]["version_basis_provisional"] == "issue"
    assert results["PUB-FDA-002"]["check_needed"] == "pattern_missing"  # and the run went on
    rows = collect_result.rows_for_run(RUN1, registry=deps.store.registry)
    by_site = {r["site_code"]: r for r in rows}
    assert [r["site_code"] for r in rows] == sorted(by_site)
    first = by_site["PUB-FDA-001"]
    assert (first["effective_date"], first["date_basis"], first["confidence"]) == (
        "2024-08-01",
        "text_effective",
        0.95,
    )
    assert "Date for coming into effect: 1 August 2024" in first["date_snippet"]
    assert first["is_current"] is True
    assert (by_site["PUB-FDA-002"]["effective_date"], by_site["PUB-FDA-002"]["date_basis"]) == (
        "",
        "collection",
    )
    blocked = by_site["PUB-FDA-004"]
    assert (blocked["status"], blocked["date_basis"], blocked["is_current"]) == (
        "BLOCKED",
        "",
        False,
    )
    assert collect_result.check_rows(rows) == []
    data = collect_result.to_csv(rows)
    assert data.startswith(collect_result.BOM)
    table = list(csv.reader(io.StringIO(data[3:].decode("utf-8"), newline="")))
    assert tuple(table[0]) == collect_result.COLUMNS
    assert len(table) == len(rows) + 1


def test_approved_rule_recomputes_the_unchanged_version(deps: Deps) -> None:
    _site(deps)
    run_all(deps, RUN1)
    pk = "DOC#FDA#FDA-DIRECT"
    before = deps.store.registry.query(pk, "VER#")
    assert [v["effective_date"] for v in before] == [""]
    # a person approves the rule by PR (H-30); the next run recomputes without a new version
    deps.cfg = f.cfg(date_rules={"approved": True, "approved_by": 1, "fields": [RULE]})
    deps.clock.moment = DAY2  # type: ignore[attr-defined]
    _, results, _ = run_all(deps, RUN2)
    assert results["PUB-FDA-003"]["status"] == "UNCHANGED"
    after = deps.store.registry.query(pk, "VER#")
    assert len(after) == 1
    assert (after[0]["effective_date"], after[0]["date_basis"]) == ("2024-05-01", "text_effective")
    assert after[0]["dates_sig"] != before[0]["dates_sig"]
    row = {r["site_code"]: r for r in collect_result.rows_for_run(registry=deps.store.registry)}
    assert row["PUB-FDA-003"]["effective_date"] == "2024-05-01"
