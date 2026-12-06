"""glue/model.py plans and glue/clause_rows.py meta.clause rows (07-parse-ingest-kb.md 9, PI-06)."""

from __future__ import annotations

import dataclasses

import pytest

from glue import clause_rows as R
from glue.model import plan_document
from rqa_common.errors import InvalidError
from tests.unit.glue.temporal import NAMES, doc_facts, load, plan_for, version_doc

pytestmark = pytest.mark.py39


def test_plan_orders_finals_then_drafts() -> None:
    plan = plan_for("draft")
    assert [v.version_id for v in plan.versions] == ["2025-05-01", "2026-08-01"]
    assert [v.version_id for v in plan.finals()] == ["2025-05-01"]
    assert plan.current_final() is not None
    assert plan.current_final().version_id == "2025-05-01"  # type: ignore[union-attr]
    mid = plan_for("insert_middle")
    assert [v.version_id for v in mid.versions] == ["2024-01-01", "2025-01-01", "2026-01-01"]
    assert mid.repealed_date() is None
    assert plan_for("repealed").repealed_date() == "2026-05-01"


def test_plan_rejects_foreign_or_mismatched_clauses() -> None:
    fx = load("insert_middle")
    v = version_doc(fx, "v1")
    bad = dataclasses.replace(v, clauses=[dict(v.clauses[0], doc_id="OTHER")])
    with pytest.raises(InvalidError, match="does not belong"):
        plan_document(doc_facts(fx), [bad])
    bad = dataclasses.replace(
        v, clauses=[dict(v.clauses[0], clause_ver_id="MFDS/X/제1조@2024-01-01")]
    )
    with pytest.raises(InvalidError, match="mismatch"):
        plan_document(doc_facts(fx), [bad])
    with pytest.raises(InvalidError, match="not a loadable"):
        plan_document(doc_facts(fx), [dataclasses.replace(v, doc_status="rules_mismatch")])


def test_plan_without_finals() -> None:
    fx = load("draft")
    plan = plan_document(doc_facts(fx), [version_doc(fx, "v2")])
    assert plan.finals() == []
    assert plan.current_final() is None
    assert plan.repealed_date() is None


@pytest.mark.parametrize("name", NAMES)
def test_rows_fill_every_column_and_share_the_window(name: str) -> None:
    plan = plan_for(name)
    rows = R.clause_rows(plan, "ingest-2026-12-10")
    assert len(rows) == sum(len(v.clauses) for v in plan.versions)
    for row in rows:
        assert set(row) == set(R.COLUMNS)
        win = plan.cwin[(row["clause_key"], row["version_id"])]
        assert (row["valid_from"], row["valid_to"]) == (win.valid_from, win.valid_to)
        assert row["doc_status"] in ("final", "draft")
        assert row["window_state"] == plan.vwin[row["version_id"]].window_state
        for col in (
            "clause_ver_id",
            "clause_key",
            "doc_id",
            "text_sha",
            "file_sha",
            "source",
            "trust",
        ):
            assert row[col]
        assert isinstance(row["section_path"], list)


def test_draft_row_and_table_html() -> None:
    rows = R.clause_rows(plan_for("draft"), "ingest-2026-12-10")
    draft = next(r for r in rows if r["version_id"] == "2026-08-01")
    assert draft["doc_status"] == "draft"
    assert draft["window_state"] == "draft"
    assert draft["text_html"].startswith("Fake draft guidance text.\n<table>")
    final = next(r for r in rows if r["version_id"] == "2025-05-01")
    assert final["text_html"] is None


def test_text_html_keeps_unknown_placeholders() -> None:
    assert R.text_html("a [표 1] b [표 3]", ["<table>T</table>"]) == "a <table>T</table> b [표 3]"
    assert R.text_html("a [표 1]", None) is None
    assert R.text_html("a", []) is None


def test_row_fingerprint_changes_with_any_column() -> None:
    row = R.clause_rows(plan_for("insert_middle"), "ingest-2026-12-10")[0]
    base = R.row_fingerprint(row)
    assert base == R.row_fingerprint(dict(row, run_id="other-run"))  # run_id is not content
    for col, value in (
        ("text", "changed"),
        ("valid_to", 1),
        ("section_path", ["x"]),
        ("text_html", "<b>"),
        ("rules_reviewed", False),
        ("codes", ["x"]),
    ):
        assert R.row_fingerprint(dict(row, **{col: value})) != base
    assert len(base) == 32
    # NULL and False differ (SQL boolean::text), as do False and True; [] and NULL codes agree
    reviewed = dict(row, rules_reviewed=False)
    assert R.row_fingerprint(reviewed) != R.row_fingerprint(dict(row, rules_reviewed=True))
    assert R.row_fingerprint(dict(row, codes=None)) == R.row_fingerprint(dict(row, codes=[]))


def _with_clause(name: str, **fields: object):  # type: ignore[no-untyped-def]
    fx = load(name)
    v = version_doc(fx, "v1")
    clauses = [dict(c, **fields) for c in v.clauses]
    return plan_document(doc_facts(fx), [dataclasses.replace(v, clauses=clauses)])


def test_rules_reviewed_comes_from_the_clause() -> None:
    # Q06 · Q07: clauses[].rules_reviewed -> meta.clause.rules_reviewed (07 15)
    for value in (True, False):
        rows = R.clause_rows(_with_clause("insert_middle", rules_reviewed=value), "run")
        assert {r["rules_reviewed"] for r in rows} == {value}
    assert {r["rules_reviewed"] for r in R.clause_rows(plan_for("insert_middle"), "run")} == {None}
    rows = R.clause_rows(_with_clause("insert_middle", rules_reviewed="yes"), "run")
    assert {r["rules_reviewed"] for r in rows} == {None}  # only a JSON boolean counts


def test_codes_from_the_clause_number() -> None:
    # Q11 (D-130): rqa_common.codes.clause_codes(number), NULL without a number
    rows = R.clause_rows(plan_for("renumbered"), "run")
    first = next(r for r in rows if r["number"] == "1.1")
    assert first["codes"] == ["1.1", "1"]
    rows = R.clause_rows(_with_clause("insert_middle", number="211.100(a)"), "run")
    assert rows[0]["codes"] == ["211.100.a", "211.100", "211"]
    for blank in (None, "", "  "):
        rows = R.clause_rows(_with_clause("insert_middle", number=blank), "run")
        assert {r["codes"] for r in rows} == {None}
