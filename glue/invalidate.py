"""Invalidation in the load (07-parse-ingest-kb.md 17.2, 08-graph.md 11.1, PI-16, D-042 · D-076).

A manifest item `action: invalidate` names one version (`source`, `doc_id`, `version_id`,
`reason`). The state machine marks the registry VER item first (`MarkInvalid`: `doc_status =
invalid`, `reason`), so every later step plans the document without it. In abox-load:

- the document is planned again from its remaining `final` / `draft` versions (07 9 document
  recompute): windows and SUPERSEDES re-link the neighbours and close the gap, LATEST is
  recomputed by the registry finalize
- `meta.clause` rows and `kg.node` rows (RegulationVersion + Clause) of the version get
  `doc_status = invalid`, the nodes and their edges `in_source = false`
- the 50% close guard does not stop a document with an invalidation (the run-level shrink gates
  and `--allow_shrink` still do, D-076)
- Map B compares the new neighbour pair (`bridge_pairs`)

curated-build then deletes the version's files (not in the new list) and rewrites the
neighbour's sidecar (`valid_to`). `raw/` and `parsed/` stay.

Python 3.9 syntax.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from glue import windows as W
from glue.model import Plan
from kg import ids as kid
from rqa_common import ids
from rqa_common.errors import InvalidError
from rqa_common.ports import Sql

INVALID = "invalid"
ACTION = "invalidate"
META_SQL = (
    "UPDATE meta.clause SET doc_status = :invalid, run_id = :run_id, updated_at = now()"
    " WHERE doc_id = :doc_id AND version_id = ANY(:versions::text[]) AND doc_status <> :invalid"
)
NODE_IDS_SQL = (
    "SELECT id FROM kg.node WHERE props @> :scope::jsonb AND label = ANY(:labels::text[])"
    " ORDER BY id"
)
NODE_SQL = (
    "UPDATE kg.node SET doc_status = :invalid, in_source = false,"
    " props = props || jsonb_build_object('invalid_run_id', :run_id::text)"
    " WHERE id = ANY(:ids::text[]) AND (doc_status IS DISTINCT FROM :invalid OR in_source)"
)
EDGE_SQL = (
    "UPDATE kg.edge SET in_source = false,"
    " props = props || jsonb_build_object('invalid_run_id', :run_id::text)"
    " WHERE in_source AND (src = ANY(:ids::text[]) OR dst = ANY(:ids::text[]))"
)
VERSION_LABELS = (kid.REGULATION_VERSION, kid.CLAUSE)


@dataclass(frozen=True)
class Invalidation:
    source: str
    doc_id: str
    version_id: str
    reason: str
    file_sha: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "doc_id": self.doc_id,
            "version_id": self.version_id,
            "reason": self.reason,
            "file_sha": self.file_sha,
        }


def from_items(items: Sequence[Mapping[str, Any]]) -> list[Invalidation]:
    """The `action: invalidate` items of a manifest (checked: version_id and reason required)."""
    out = []
    for item in items:
        if item.get("action") != ACTION:
            continue
        version_id = str(item.get("version_id") or "")
        reason = str(item.get("reason") or "").strip()
        if not version_id or not reason:
            raise InvalidError(
                "invalidate item needs version_id and reason: " + str(item.get("doc_id"))
            )
        out.append(
            Invalidation(
                source=ids.check("source", str(item["source"])),
                doc_id=ids.check("doc_id", str(item["doc_id"])),
                version_id=ids.check_version_id(version_id),
                reason=reason[:500],
                file_sha=str(item.get("file_sha") or ""),
            )
        )
    return out


def by_doc(invalidations: Sequence[Invalidation]) -> dict[str, list[Invalidation]]:
    out: dict[str, list[Invalidation]] = {}
    for inv in invalidations:
        out.setdefault(inv.doc_id, []).append(inv)
    return out


def bridge_pairs(plan: Plan, versions: Sequence[str]) -> list[tuple[str, str]]:
    """(from_ver, to_ver) of the final neighbours an invalidated version leaves behind: the last
    final version before it and the first one after it (by the version sort key), when both
    exist and are adjacent in the plan. Sorted, no duplicates."""
    finals = [v.version_id for v in plan.finals()]
    out = set()
    for gone in versions:
        key = W.version_sort_key(gone)
        before = [f for f in finals if W.version_sort_key(f) < key]
        after = [f for f in finals if W.version_sort_key(f) > key]
        if before and after:
            pair = (before[-1], after[0])
            if finals.index(pair[1]) == finals.index(pair[0]) + 1:
                out.add(pair)
    return sorted(out)


@dataclass
class Marked:
    meta: int = 0
    nodes: int = 0
    edges: int = 0


def mark(sql: Sql, doc_id: str, versions: Sequence[str], run_id: str) -> Marked:
    """`doc_status = invalid` on the version's meta.clause and kg.node rows, `in_source = false`
    on its nodes and their edges. Call inside the document's transaction, after the write."""
    out = Marked()
    if not versions:
        return out
    out.meta = sql.execute(
        META_SQL,
        {"invalid": INVALID, "run_id": run_id, "doc_id": doc_id, "versions": list(versions)},
    )
    node_ids: list[str] = []
    for version in versions:
        scope = {"doc_id": doc_id, "version_id": version}
        rows = sql.query(NODE_IDS_SQL, {"scope": scope, "labels": list(VERSION_LABELS)})
        node_ids.extend(str(r["id"]) for r in rows)
    if node_ids:
        out.nodes = sql.execute(NODE_SQL, {"invalid": INVALID, "run_id": run_id, "ids": node_ids})
        out.edges = sql.execute(EDGE_SQL, {"run_id": run_id, "ids": node_ids})
    return out
