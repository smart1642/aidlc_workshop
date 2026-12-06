"""Q09 on a real PostgreSQL (marker pg): after an invalidation the chain re-links over the
remaining versions, the version's rows are `invalid` and out of the graph, and the KB count gate
reads the live rows (07 17.2, 08-graph.md 11.1, D-076)."""

from __future__ import annotations

from typing import Any

import pytest

from glue import gates as G
from glue import load as L
from tests.unit.glue.test_invalidate import first_run, second_run
from tests.unit.glue.test_load import MANIFEST, RUN

pytestmark = pytest.mark.pg


def _rows(db: Any, sql: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.query(sql)]


def test_invalidation_relinks_the_chain_on_postgresql(db: Any) -> None:
    w = first_run()  # on the fake SQL: only the files and the registry
    deps = w.deps()
    deps.sql = db
    s1 = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST), deps)
    assert s1["failed_docs"] == []
    assert G.kb_counts(db) == {"MFDS": 6}
    chain_sql = (
        "SELECT props->>'from_ver' AS f, props->>'to_ver' AS t FROM kg.edge"
        " WHERE label = 'SUPERSEDES' AND in_source AND props->>'doc_id' = 'KGT-INSERT'"
    )
    assert {(r["t"], r["f"]) for r in _rows(db, chain_sql)} == {
        ("2025-01-01", "2024-01-01"),
        ("2026-01-01", "2025-01-01"),
    }
    s2 = second_run(w, ["2025-01-01"], sql=db, trigger="reprocess", allow_shrink="test")
    assert s2["failed_docs"] == []
    # the chain re-links over the remaining finals
    assert {(r["t"], r["f"]) for r in _rows(db, chain_sql)} == {("2026-01-01", "2024-01-01")}
    # the version's meta.clause rows are invalid; the neighbour's window closes at v3
    meta = _rows(
        db,
        "SELECT version_id, doc_status, valid_to FROM meta.clause WHERE doc_id = 'KGT-INSERT'"
        " ORDER BY version_id, clause_key",
    )
    assert {r["doc_status"] for r in meta if r["version_id"] == "2025-01-01"} == {"invalid"}
    assert {r["valid_to"] for r in meta if r["version_id"] == "2024-01-01"} == {20260101}
    assert {r["doc_status"] for r in meta if r["version_id"] != "2025-01-01"} == {"final"}
    # the version's nodes: invalid and out of the graph; their edges closed
    nodes = _rows(
        db,
        "SELECT doc_status, in_source FROM kg.node WHERE props->>'version_id' = '2025-01-01'",
    )
    assert nodes
    assert all(n["doc_status"] == "invalid" and not n["in_source"] for n in nodes)
    dangling = _rows(
        db,
        "SELECT e.id FROM kg.edge e JOIN kg.node n ON n.id IN (e.src, e.dst)"
        " WHERE e.in_source AND NOT n.in_source",
    )
    assert dangling == []
    # the KB count gate sees 2 rows fewer (allowed by --allow_shrink here)
    assert G.kb_counts(db) == {"MFDS": 4}
    assert s2["gate"]["allow_shrink"] == "test"
    # a second run of the same invalidation changes nothing
    again = second_run(w, ["2025-01-01"], sql=db, trigger="reprocess")
    assert again["n_closed_edges"] == 0
    assert again["n_clauses_invalidated"] == 0
    assert again["invalidated"][0]["meta"] == 0
    assert s2["n_clauses_invalidated"] == 2  # closed by the document recompute, then marked
