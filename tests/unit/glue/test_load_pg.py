"""glue/load.py end to end on a real PostgreSQL (marker pg): the same results twice change
nothing the second time, and a late middle version re-links the chain (07 9, D-044)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from rqa_common import s3keys
from tests.unit.glue.test_load import RUN, World

pytestmark = pytest.mark.pg


def run_on(db: Any, w: World, run_id: str = RUN) -> dict[str, Any]:
    from glue import load as L
    from tests.unit.glue.test_load import MANIFEST

    deps = w.deps()
    deps.sql = db
    if run_id != RUN:
        key = s3keys.staging_prefix("parse", RUN) + "results.json"
        w.store.put(s3keys.staging_prefix("parse", run_id) + "results.json", w.store.get(key))
    return L.run(L.Args(run_id=run_id, manifest_key=MANIFEST), deps)


def test_same_results_twice_write_nothing_new(db: Any) -> None:
    w = World()
    for ver in ("v1", "v2", "v3"):
        w.version("insert_middle", ver)
    w.version("draft", "v1")
    w.version("draft", "v2")
    w.seal()
    first = run_on(db, w)
    assert first["failed_docs"] == []
    assert first["n_clauses_upserted"] == 8
    second = run_on(db, w, "ingest-2026-12-11")
    assert second["failed_docs"] == []
    for key in ("n_clauses_upserted", "kb_changed", "n_closed_nodes", "n_closed_edges"):
        assert second[key] == 0, key
    assert second["n_nodes"] == first["n_nodes"]
    assert second["n_edges"] == first["n_edges"]
    assert second["loaded"] == first["loaded"]
    presence = json.loads(w.store.get(s3keys.PRESENCE_KEY))
    assert presence["nodes"]["Clause"] == 7
    assert presence["run_id"] == "ingest-2026-12-11"


def test_late_middle_version_relinks_through_the_registry(db: Any) -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.version("insert_middle", "v3")
    w.seal()
    run_on(db, w)
    later = World()
    later.store, later.registry = w.store, w.registry
    later.version("insert_middle", "v1", previous=True)
    later.version("insert_middle", "v3", previous=True)
    later.version("insert_middle", "v2")
    later.seal()
    s = run_on(db, later, "ingest-2026-12-11")
    assert s["n_closed_edges"] == 2  # the two v3 -> v1 SUPERSEDES
    assert s["n_clauses_invalidated"] == 0
    rows = db.query(
        "SELECT props->>'from_ver' AS f, props->>'to_ver' AS t FROM kg.edge"
        " WHERE label = 'SUPERSEDES' AND in_source ORDER BY 2, 1"
    )
    assert {(r["t"], r["f"]) for r in rows} == {
        ("2025-01-01", "2024-01-01"),
        ("2026-01-01", "2025-01-01"),
    }


def _rows(db: Any, sql: str) -> list[dict[str, Any]]:
    return [dict(r) for r in db.query(sql)]


def test_map_b_rows_and_the_split_jobs_on_postgresql(db: Any) -> None:
    """Q08 (07 16, D-127 · D-129): abox-load upserts meta.clause_change (from_key, D-128) and the
    later run without a Map B file rebuilds the pair edge from the stored rows; abox + curated
    leave the same rows as `rqa-load`."""
    from glue import load as L
    from tests.unit.glue.test_load import MANIFEST, shifted_world

    w = shifted_world()
    deps = w.deps()
    deps.sql = db
    L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="abox"), deps)
    s = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), deps)
    assert s["failed_docs"] == []
    changes = _rows(
        db,
        "SELECT clause_key, from_key, from_ver, to_ver, change_type, match_method, change_class"
        " FROM meta.clause_change ORDER BY clause_key, from_ver, to_ver",
    )
    assert len(changes) == 7
    added = next(c for c in changes if c["change_type"] == "added")
    assert (added["from_ver"], added["from_key"]) == ("", None)
    deleted = next(c for c in changes if c["change_type"] == "deleted")
    assert deleted["to_ver"] == ""
    moved = next(c for c in changes if c["clause_key"].endswith("/1.6"))
    assert moved["from_key"].endswith("/1.5")
    edge_sql = (
        "SELECT id, evidence, confidence FROM kg.edge WHERE label = 'SUPERSEDES'"
        " AND props->>'doc_id' = 'KGT-SHIFT' AND in_source ORDER BY id"
    )
    edges = _rows(db, edge_sql)
    assert len(edges) == 6
    assert [e["evidence"] for e in edges].count("rule:similarity") == 1
    # a later run of the same versions without a Map B file: the stored rows rebuild the pair
    w.store.delete(s3keys.staging_prefix("change", RUN) + "KGT-SHIFT.json")
    again = run_on(db, w, "ingest-2026-12-11")
    assert again["n_closed_edges"] == 0
    assert again["n_changes"] == 0
    assert _rows(db, edge_sql) == edges
    one = shifted_world()
    one_deps = one.deps()
    one_deps.sql = db
    combined = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST), one_deps)
    assert combined["fingerprints"] == s["fingerprints"]
    assert combined["n_changes"] == 7
    assert len(_rows(db, "SELECT clause_key FROM meta.clause_change")) == 7  # upsert, no dupes
