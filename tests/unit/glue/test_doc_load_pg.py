"""glue/doc_load.py + glue/abox_load.py SQL on a real PostgreSQL (marker pg, D-050).

The migrations are applied once per test, and every statement of the load runs as `rqa_etl`
(SET ROLE), so the grants of 0009 are tested too: upsert and close are INSERT / UPDATE only.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from glue import abox_load as A
from glue import doc_load as D
from glue.model import Plan
from tests.unit.glue.temporal import NAMES, STABILITY, plan_for

migrate = pytest.importorskip("rqa_cdk.ddl.migrate")

pytestmark = pytest.mark.pg

MIGRATIONS = Path(__file__).resolve().parents[3] / "db" / "migrations"
USERS = ("rqa_app", "rqa_etl", "rqa_kb", "rqa_logwriter", "rqa_readonly")
LIMITS = D.LoadLimits()
IN_SOURCE_SQL = {
    "node": "SELECT id FROM kg.node WHERE in_source AND props->>'doc_id' = :d",
    "edge": "SELECT id FROM kg.edge WHERE in_source AND props->>'doc_id' = :d",
}
REPARSE_2 = "MFDS/KGT-REPARSE/제2조@2025-01-01"


def _drop_users(pg: Any) -> None:
    for user in USERS:
        if pg.query("SELECT 1 AS one FROM pg_roles WHERE rolname = :u", {"u": user}):
            pg.execute('DROP OWNED BY "' + user + '"')
            pg.execute('DROP ROLE "' + user + '"')


@pytest.fixture
def db(pg: Any) -> Iterator[Any]:
    migrations = migrate.load_migrations(MIGRATIONS)
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    migrate.ensure_users(pg, {u: "Fake" + u.replace("_", "") + "Pass1234" for u in USERS})
    migrate.apply(pg, migrations)
    pg.execute("SET ROLE rqa_etl")
    yield pg
    pg.execute("RESET ROLE")
    migrate.rollback(pg, migrations)
    _drop_users(pg)
    pg.execute("GRANT USAGE ON SCHEMA public TO PUBLIC")


def load(
    db: Any, plan: Plan, run_id: str, limits: D.LoadLimits = LIMITS, reviews: Any = ()
) -> tuple:  # type: ignore[type-arg]
    lists = D.build_lists(plan, run_id, STABILITY, limits)
    assert lists.problems == []
    assert lists.tbox == []
    diff = D.diff_document(db, lists, limits)
    with db.transaction() as tx:
        wrote = D.write_document(tx, lists, diff, run_id, limits, reviews)
    return lists, diff, wrote


def in_source(db: Any, table: str, doc_id: str) -> set[str]:
    return {r["id"] for r in db.query(IN_SOURCE_SQL[table], {"d": doc_id})}


@pytest.mark.parametrize("name", NAMES)
def test_second_run_writes_nothing(db: Any, name: str) -> None:
    plan = plan_for(name)
    lists, diff, wrote = load(db, plan, "ingest-2026-12-10")
    assert wrote.n_upserted == len(lists.rows) == len(diff.changed)
    assert db.query("SELECT count(*) AS n FROM meta.clause") == [{"n": len(lists.rows)}]
    nodes = in_source(db, "node", plan.doc.doc_id)
    _, diff2, wrote2 = load(db, plan, "ingest-2026-12-11")
    # the SQL fingerprint equals the Python one, so nothing is sent again
    assert (diff2.changed, diff2.unchanged, diff2.invalidate) == ([], len(lists.rows), [])
    assert (
        wrote2.n_upserted,
        wrote2.n_invalidated,
        wrote2.n_closed_nodes,
        wrote2.n_closed_edges,
    ) == (0, 0, 0, 0)
    assert in_source(db, "node", plan.doc.doc_id) == nodes
    runs = db.query("SELECT DISTINCT run_id FROM meta.clause")
    assert runs == [{"run_id": "ingest-2026-12-10"}]  # unchanged rows keep their run_id


def test_late_middle_version_closes_the_old_supersedes(db: Any) -> None:
    first, _, _ = load(db, plan_for("insert_middle", 0), "ingest-2026-12-10")
    old = {e["id"] for e in first.graph.edges if e["label"] == "SUPERSEDES"}
    second, diff, wrote = load(db, plan_for("insert_middle", 1), "ingest-2026-12-11")
    new = {e["id"] for e in second.graph.edges if e["label"] == "SUPERSEDES"}
    assert set(diff.closed_edges) == old
    assert wrote.n_closed_edges == len(old)
    assert wrote.n_invalidated == 0
    live = in_source(db, "edge", "KGT-INSERT")
    assert old.isdisjoint(live)
    assert new <= live
    closed = db.query(
        "SELECT props->>'closed_run_id' AS r, valid_to FROM kg.edge WHERE NOT in_source"
    )
    assert {r["r"] for r in closed} == {"ingest-2026-12-11"}
    # the v1 clause window now ends at the inserted v2 (meta.clause and kg agree)
    rows = db.query(
        "SELECT valid_to FROM meta.clause WHERE clause_ver_id = 'MFDS/KGT-INSERT/제1조@2024-01-01'"
    )
    assert rows == [{"valid_to": 20250101}]


def test_reparse_invalidates_and_revives(db: Any) -> None:
    load(db, plan_for("reparse", 0), "ingest-2026-12-10")
    _, diff, wrote = load(db, plan_for("reparse", 1), "ingest-2026-12-11")
    assert diff.invalidate == ["MFDS/KGT-REPARSE/제2조@2025-01-01"]
    assert diff.close_ratio == 0.5
    assert not diff.guard
    assert wrote.n_invalidated == 1
    assert wrote.n_closed_nodes == 1  # the 제2조 Clause node
    status = {
        r["clause_ver_id"]: r["doc_status"]
        for r in db.query("SELECT clause_ver_id, doc_status FROM meta.clause")
    }
    assert status["MFDS/KGT-REPARSE/제2조@2025-01-01"] == "invalid"
    assert status["MFDS/KGT-REPARSE/제2조의2@2025-01-01"] == "final"
    _, diff3, wrote3 = load(db, plan_for("reparse", 0), "ingest-2026-12-12")
    # 제1조 changes too: the other parser gives another parsed_prefix
    assert sorted(r["clause_ver_id"] for r in diff3.changed) == [
        "MFDS/KGT-REPARSE/제1조@2025-01-01",
        REPARSE_2,
    ]
    assert wrote3.n_invalidated == 1  # now 제2조의2 goes
    revived = db.query(
        "SELECT doc_status FROM meta.clause WHERE clause_ver_id = :c", {"c": REPARSE_2}
    )
    assert revived == [{"doc_status": "final"}]
    node = "Clause:MFDS/KGT-REPARSE/제2조@2025-01-01"
    assert db.query("SELECT in_source FROM kg.node WHERE id = :i", {"i": node}) == [
        {"in_source": True}
    ]


def test_close_guard_keeps_everything(db: Any) -> None:
    load(db, plan_for("reparse", 0), "ingest-2026-12-10")
    strict = dataclasses.replace(LIMITS, close_ratio_max=0.4)
    _, diff, wrote = load(db, plan_for("reparse", 1), "ingest-2026-12-11", strict)
    assert diff.guard
    assert (wrote.n_invalidated, wrote.n_closed_nodes, wrote.n_closed_edges) == (0, 0, 0)
    assert db.query("SELECT count(*) AS n FROM meta.clause WHERE doc_status = 'invalid'") == [
        {"n": 0}
    ]
    assert len(in_source(db, "node", "KGT-REPARSE")) == 2 + 3  # Regulation, RV, 3 Clause nodes


def test_reconcile_mismatch_rolls_back(db: Any) -> None:
    plan = plan_for("insert_middle")
    lists = D.build_lists(plan, "ingest-2026-12-10", STABILITY, LIMITS)
    lists.graph.nodes.append(dict(lists.graph.nodes[0]))  # the same id twice: counts differ
    diff = D.diff_document(db, lists, LIMITS)
    with pytest.raises(D.ReconcileError, match="node counts"), db.transaction() as tx:
        D.write_document(tx, lists, diff, "ingest-2026-12-10", LIMITS)
    assert db.query("SELECT count(*) AS n FROM meta.clause") == [{"n": 0}]
    assert db.query("SELECT count(*) AS n FROM kg.node") == [{"n": 0}]


def test_review_lines_are_inserted_once(db: Any) -> None:
    line = D.review_line(
        kind="rules_mismatch",
        reason="close_guard",
        run_id="ingest-2026-12-10",
        doc_id="KGT-INSERT",
        target="KGT-INSERT",
    )
    plan = plan_for("insert_middle")
    load(db, plan, "ingest-2026-12-10", reviews=[line])
    load(db, plan, "ingest-2026-12-10", reviews=[line, dict(line, reason="other", id="rv-x")])
    rows = db.query("SELECT id, kind, payload FROM review.item ORDER BY id")
    assert [r["id"] for r in rows] == [line["id"], "rv-x"]
    assert rows[0]["payload"] == {"target": "KGT-INSERT"}


def test_presence_counts_final_rows(db: Any) -> None:
    load(db, plan_for("draft"), "ingest-2026-12-10")
    load(db, plan_for("insert_middle"), "ingest-2026-12-10")
    p = A.presence(db, "ingest-2026-12-10", datetime(2026, 12, 10, 1, 2, 3, tzinfo=timezone.utc))
    assert p["generated_at"] == "2026-12-10T01:02:03Z"
    assert p["nodes"] == {"Regulation": 2, "RegulationVersion": 4, "Clause": 1 + 2 * 3}
    assert p["edges"]["SUPERSEDES"] == 4
    assert p["edges"]["HAS_VERSION"] == 5  # draft edges are not draft-flagged (edge.draft is L2)
