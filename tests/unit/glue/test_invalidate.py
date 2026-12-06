"""Q09 in glue/load.py on fakes: invalidation (07 17.2), the gates and the notice in a run, and
the Guardrails G3 hold (07 17.3)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from glue import curated_build as C
from glue import invalidate as INV
from glue import load as L
from glue.model import plan_document
from rqa_common import s3keys
from rqa_common.errors import InvalidError
from tests.unit.glue.memsql import MemSql
from tests.unit.glue.temporal import doc_facts, load, version_doc
from tests.unit.glue.test_load import MANIFEST, RUN, World

pytestmark = pytest.mark.py39

RUN2 = "ingest-2026-12-11"
MANIFEST2 = "manifests/collect-2026-12-11.json"
PK = "DOC#MFDS#KGT-INSERT"


def _item(version: str, reason: str = "wrong file") -> dict[str, Any]:
    return {
        "source": "MFDS",
        "doc_id": "KGT-INSERT",
        "action": "invalidate",
        "s3_key": "raw/x",
        "file_sha": "f" * 64,
        "version_id": version,
        "reason": reason,
    }


def first_run() -> World:
    w = World()
    for ver in ("v1", "v2", "v3"):
        w.version("insert_middle", ver)
    w.seal()
    s = w.run()
    assert s["failed_docs"] == []
    return w


def second_run(
    w: World,
    invalid: list[str],
    *,
    mark_registry: bool = True,
    trigger: str = "reprocess",
    allow_shrink: str = "",
    sql: Any = None,
) -> dict[str, Any]:
    """A run whose manifest only invalidates (the state machine's MarkInvalid is simulated)."""
    later = World()
    later.store, later.registry = w.store, w.registry
    for ver in ("v1", "v2", "v3"):
        later.version("insert_middle", ver, previous=True)
    if mark_registry:
        for item in w.registry.query(PK, "VER#"):
            if item["version_id"] in invalid:
                item.update(doc_status="invalid", reason="wrong file")
                w.registry.put(item)
    w.store.put(s3keys.staging_prefix("parse", RUN2) + "results.json", b"[]")
    manifest = {
        "schema_version": "1.1",
        "run_id": "collect-2026-12-11",
        "trigger": trigger,
        "items": [_item(v) for v in invalid],
    }
    w.store.put(MANIFEST2, json.dumps(manifest).encode("utf-8"))
    deps = later.deps()
    if sql is not None:
        deps.sql = sql
    args = L.Args(run_id=RUN2, manifest_key=MANIFEST2, allow_shrink=allow_shrink)
    return L.run(args, deps)


def test_from_items_needs_version_and_reason() -> None:
    (inv,) = INV.from_items([_item("2025-01-01"), {"action": "ingest", "doc_id": "X"}])
    assert (inv.doc_id, inv.version_id, inv.reason) == ("KGT-INSERT", "2025-01-01", "wrong file")
    assert inv.to_json()["source"] == "MFDS"
    with pytest.raises(InvalidError, match="version_id and reason"):
        INV.from_items([_item("2025-01-01", reason=" ")])
    with pytest.raises(InvalidError):
        INV.from_items([dict(_item("2025-01-01"), version_id="25-1-1")])


def test_bridge_pairs_join_the_neighbours() -> None:
    fx = load("insert_middle")
    plan = plan_document(doc_facts(fx), [version_doc(fx, "v1"), version_doc(fx, "v3")])
    assert INV.bridge_pairs(plan, ["2025-01-01"]) == [("2024-01-01", "2026-01-01")]
    assert INV.bridge_pairs(plan, ["2027-01-01"]) == []  # the newest: no version after it
    assert INV.bridge_pairs(plan, ["2023-01-01"]) == []  # the oldest: none before it


def test_mark_updates_meta_nodes_and_edges() -> None:
    sql = MemSql()
    sql.close_rowcount = 2
    assert INV.mark(sql, "KGT-INSERT", [], RUN) == INV.Marked()
    sql.version_nodes["KGT-INSERT@2025-01-01"] = ["n:rv", "n:c1"]
    marked = INV.mark(sql, "KGT-INSERT", ["2025-01-01"], RUN)
    assert (marked.meta, marked.nodes, marked.edges) == (2, 2, 2)
    statements = [s for s, _ in sql.executes]
    assert statements == [INV.META_SQL, INV.NODE_SQL, INV.EDGE_SQL]
    assert sql.executes[1][1]["ids"] == ["n:rv", "n:c1"]
    sql2 = MemSql()
    assert INV.mark(sql2, "KGT-INSERT", ["2025-01-01"], RUN).nodes == 0  # no node: no update
    assert [s for s, _ in sql2.executes] == [INV.META_SQL]


def test_invalidated_middle_version_relinks_and_leaves_the_kb() -> None:
    w = first_run()
    v2_files = [k for k in w.store.list(C.doc_prefix("KGT-INSERT")) if "2025-01-01" in k]
    assert v2_files
    s = second_run(w, ["2025-01-01"])
    assert s["failed_docs"] == []
    assert s["invalidated"][0]["doc_id"] == "KGT-INSERT"
    assert s["invalidated"][0]["versions"] == ["2025-01-01"]
    assert s["loaded"] == []  # nothing new to mark ingested
    # the registry: v1 now ends where v3 starts, v2 keeps its invalid mark
    v1 = w.registry.query(PK, "VER#2024")[0]
    assert v1["valid_to"] == 20260101
    v2 = w.registry.query(PK, "VER#2025")[0]
    assert (v2["doc_status"], v2["reason"]) == ("invalid", "wrong file")
    latest = w.registry.get(PK, "LATEST")
    assert latest is not None
    assert latest["version_id"] == "2026-01-01"
    # curated: v2 files deleted, v1 sidecar rewritten with the new valid_to
    left = set(w.store.list(C.doc_prefix("KGT-INSERT")))
    assert not any("2025-01-01" in k for k in left)
    assert s["kb_files_deleted"] == len(v2_files)
    meta = [k for k in left if "2024-01-01" in k and k.endswith(s3keys.METADATA_SUFFIX)]
    assert json.loads(w.store.get(meta[0]))["metadataAttributes"]["valid_to"] == 20260101
    # Map B has to compare the new neighbour pair
    assert {"doc_id": "KGT-INSERT", "from_ver": "2024-01-01", "to_ver": "2026-01-01"} in s[
        "compare_missing"
    ]
    assert s["notice"] is None
    assert s["notice_skipped"] == "trigger_reprocess"


def test_invalidation_without_the_registry_mark_still_leaves_the_version_out() -> None:
    w = first_run()
    s = second_run(w, ["2025-01-01"], mark_registry=False)
    assert s["invalidated"][0]["versions"] == ["2025-01-01"]
    v1 = w.registry.query(PK, "VER#2024")[0]
    assert v1["valid_to"] == 20260101


def test_close_guard_does_not_stop_an_invalidation() -> None:
    w = first_run()
    sql = MemSql()
    # stored rows: half of them belong to the invalidated version -> the 50% guard would trip
    sql.stored["KGT-INSERT"] = [
        {"clause_ver_id": "MFDS/KGT-INSERT/제1조@2025-01-01", "doc_status": "final", "fp": "x"},
        {"clause_ver_id": "MFDS/KGT-INSERT/제2조@2025-01-01", "doc_status": "final", "fp": "x"},
        {"clause_ver_id": "MFDS/KGT-INSERT/제3조@2025-01-01", "doc_status": "final", "fp": "x"},
    ]
    s = second_run(w, ["2025-01-01"], sql=sql)
    assert s["no_close"] == []
    assert any(stmt == INV.META_SQL for stmt, _ in sql.executes)


def test_whole_document_invalidation() -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    w.run()
    assert list(w.store.list(C.doc_prefix("KGT-INSERT")))
    later = World()
    later.store, later.registry = w.store, w.registry
    later.version("insert_middle", "v1", previous=True)
    w.store.put(s3keys.staging_prefix("parse", RUN2) + "results.json", b"[]")
    manifest = {
        "schema_version": "1.1",
        "run_id": "collect-2026-12-11",
        "trigger": "manual",
        "items": [_item("2024-01-01")],
    }
    w.store.put(MANIFEST2, json.dumps(manifest).encode("utf-8"))
    for stage in ("abox", "curated"):
        s = L.run(L.Args(run_id=RUN2, manifest_key=MANIFEST2, stage=stage), later.deps())
    assert s["failed_docs"] == []
    assert s["invalidated"][0]["versions"] == ["2024-01-01"]
    assert list(w.store.list(C.doc_prefix("KGT-INSERT"))) == []
    doc = w.registry.get(PK, "DOC")
    latest = w.registry.get(PK, "LATEST")
    assert doc is not None
    assert doc["doc_status"] == "invalid"
    assert latest is not None
    assert latest["doc_status"] == "invalid"
    assert s["fingerprints"]["KGT-INSERT"]["n_clauses"] == 0


def test_dry_run_shows_the_invalidation() -> None:
    w = first_run()
    later = World()
    later.store, later.registry = w.store, w.registry
    w.store.put(s3keys.staging_prefix("parse", RUN2) + "results.json", b"[]")
    manifest = {"schema_version": "1.1", "run_id": "collect-2026-12-11", "trigger": "manual"}
    manifest["items"] = [_item("2025-01-01")]  # type: ignore[assignment]
    w.store.put(MANIFEST2, json.dumps(manifest).encode("utf-8"))
    out = L.run(L.Args(run_id=RUN2, manifest_key=MANIFEST2, dry_run=True), later.deps())
    assert out["docs"]["KGT-INSERT"]["invalidate"] == ["2025-01-01"]


def test_curated_stage_rejects_a_document_without_results_or_invalidation() -> None:
    w = first_run()
    handoff = {
        "run_id": RUN,
        "summary": {},
        "docs": [{"doc_id": "KGT-INSERT", "pk": PK, "this_run": [], "invalid": []}],
    }
    w.store.put(s3keys.staging_prefix("parse", RUN) + "results.json", b"[]")
    w.store.put(L.abox_key(RUN), json.dumps(handoff).encode("utf-8"))
    s = L.run(L.Args(run_id=RUN, manifest_key=MANIFEST, stage="curated"), w.deps())
    assert [d["doc_id"] for d in s["failed_docs"]] == ["KGT-INSERT"]
    assert list(w.store.list(C.doc_prefix("KGT-INSERT")))  # nothing deleted


# --- gates and notice in a run -------------------------------------------------------------------


def test_count_gate_holds_a_shrinking_run_and_allow_shrink_releases_it() -> None:
    w = first_run()
    first = w.json(s3keys.staging_prefix("load", RUN) + "summary.json")
    assert first["gate"]["held"] is False
    w.registry.put({"PK": "RUN", "SK": "LATEST_INGEST", "run_id": RUN})
    base = w.json(s3keys.staging_prefix("load", RUN) + "summary.json")
    base["gate"]["kb"]["baseline_next"] = {"MFDS": 40}
    w.store.put(
        s3keys.staging_prefix("load", RUN) + "summary.json", json.dumps(base).encode("utf-8")
    )
    sql = MemSql()
    sql.kb_counts = [{"source": "MFDS", "n": 30}]
    held = second_run(w, ["2025-01-01"], sql=sql)
    assert held["gate"]["held"] is True
    assert held["gate"]["reasons"] == ["kb_count"]
    assert held["gate"]["kb"]["baseline_next"] == {"MFDS": 40}
    sql2 = MemSql()
    sql2.kb_counts = [{"source": "MFDS", "n": 30}]
    ok = second_run(w, ["2025-01-01"], sql=sql2, allow_shrink="v2 was a wrong file")
    assert ok["gate"]["held"] is False
    assert ok["gate"]["allow_shrink"] == "v2 was a wrong file"


def test_graph_guard_keeps_the_stored_presence() -> None:
    w = first_run()
    big = {"run_id": RUN, "nodes": {"Clause": 100}, "edges": {}}
    w.store.put(s3keys.PRESENCE_KEY, json.dumps(big).encode("utf-8"))
    s = second_run(w, ["2025-01-01"])  # MemSql presence answers 0 rows
    assert s["gate"]["held"] is True
    assert "graph_shrink" in s["gate"]["reasons"]
    assert w.json(s3keys.PRESENCE_KEY) == big


def test_revised_version_puts_a_notice_in_the_summary() -> None:
    from tests.unit.glue.test_load import shifted_world

    w = shifted_world()
    s = w.run()
    (rev,) = s["revisions"]
    assert rev["status"] == "REVISED"
    assert (rev["source"], rev["from_ver"]) == ("MFDS", "2024-05-01")
    notice = s["notice"]
    assert notice is not None
    assert notice["targets"] == [{"pk": "DOC#MFDS#KGT-SHIFT", "sk": rev["registry_sk"]}]
    assert notice["message"].startswith("RQA " + RUN + " | 개정 1 · 검토 ")


def test_guard_review_lines_keep_clauses_out_of_the_kb() -> None:
    w = World()
    w.version("insert_middle", "v1")
    w.seal()
    clause = "MFDS/KGT-INSERT/제1조@2024-01-01"
    line = {
        "id": "rv-guard-1",
        "kind": "guardrails",
        "doc_id": "KGT-INSERT",
        "clause_ver_id": clause,
        "reason": "prompt_attack",
        "run_id": RUN,
    }
    w.store.put(
        s3keys.staging_prefix("review", RUN) + "KGT-INSERT.guard.jsonl",
        (json.dumps(line) + "\n").encode("utf-8"),
    )
    s = w.run()
    assert s["failed_docs"] == []
    assert s["kb_held"] == [{"doc_id": "KGT-INSERT", "clauses": [clause]}]
    assert s["review_kinds"] == {"guardrails": 1}
    keys = list(w.store.list(C.doc_prefix("KGT-INSERT")))
    assert keys
    assert not any("제1조" in k for k in keys)
    # the clause itself is still loaded (meta.clause)
    from glue import clause_rows as R

    assert clause in {r["clause_ver_id"] for r in w.sql.rows(R.UPSERT_SQL)}


def test_allow_shrink_argument_none_means_no_release() -> None:
    base = ["--run_id", RUN2, "--manifest_key", MANIFEST2]
    assert L.parse_args([*base, "--allow_shrink", "none"]).allow_shrink == ""
    assert L.parse_args([*base, "--allow_shrink", " NONE "]).allow_shrink == ""
    assert L.parse_args([*base, "--allow_shrink", " v2 bad "]).allow_shrink == "v2 bad"
    assert len(L.parse_args([*base, "--allow_shrink", "x" * 600]).allow_shrink) == 500
