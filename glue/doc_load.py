"""One document through steps 4~5 of `rqa-load` (07-parse-ingest-kb.md 9, D-044).

- `build_lists`: the pure lists of step 4 (meta.clause rows, graph rows, curated files) and their
  problems (invariants + the 1st-phase minimum check).
- `diff_document`: what the stored rows of the document say about the lists (changed rows,
  rows and graph IDs that would close, the 50% close guards of meta.clause and kg).
  Read-only: also the dry run.
- `write_document`: step 5 inside one transaction: meta.clause upsert of the changed rows, kg
  upsert, reconcile counts, difference close (unless the guard tripped), review.item lines.
Python 3.9 syntax; every statement goes through the `Sql` port (Data API in Glue, psycopg in
the pg tests).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional

from glue import abox_load as A
from glue import clause_rows as R
from glue import curated_build as C
from glue import invariants
from glue.model import Plan
from rqa_common.errors import InvalidError
from rqa_common.ports import Sql

INVALID = "invalid"
REVIEW_INSERT_SQL = (
    "INSERT INTO review.item (id, kind, doc_id, version_id, clause_ver_id, reason, evidence,"
    " run_id, source_url, confidence, impact, payload) VALUES (:id, :kind, :doc_id,"
    " :version_id, :clause_ver_id, :reason, :evidence, :run_id, :source_url, :confidence,"
    " :impact, :payload::jsonb) ON CONFLICT (id) DO NOTHING"
)
REVIEW_COLUMNS = (
    "id",
    "kind",
    "doc_id",
    "version_id",
    "clause_ver_id",
    "reason",
    "evidence",
    "run_id",
    "source_url",
    "confidence",
    "impact",
    "payload",
)


class ReconcileError(InvalidError):
    """Rows stamped with this run differ from the built lists: the transaction rolls back."""


@dataclass(frozen=True)
class LoadLimits:
    close_ratio_max: float = 0.5
    kg_close_ratio_max: float = 0.5
    batch_rows: int = 200
    batch_bytes: int = 1000000
    piece_max_tokens: int = 1500
    head_max_chars: int = 200
    pair_sim_min: float = 0.3
    pair_conf: float = 0.75

    @classmethod
    def from_thresholds(cls, t: Mapping[str, Any]) -> LoadLimits:
        """From the flat `{area}.{name}` view of config/thresholds.yaml."""
        return cls(
            close_ratio_max=float(t["load.close_ratio_max"]),
            kg_close_ratio_max=float(t["kg.close_ratio_max"]),
            batch_rows=int(t["load.batch_rows"]),
            batch_bytes=int(t["load.batch_bytes"]),
            piece_max_tokens=int(t["curated.piece_max_tokens"]),
            head_max_chars=int(t["curated.head_sentence_max_chars"]),
            pair_sim_min=float(t["kg.pair_sim_min"]),
            pair_conf=float(t["kg.pair_conf"]),
        )


@dataclass
class DocLists:
    plan: Plan
    rows: list[dict[str, Any]]
    graph: A.GraphRows
    files: list[C.CuratedFile]
    problems: list[str]
    tbox: list[str]


@dataclass
class DocDiff:
    changed: list[dict[str, Any]]
    unchanged: int
    invalidate: list[str]
    current: int
    closed_nodes: list[str] = field(default_factory=list)
    closed_edges: list[str] = field(default_factory=list)
    graph_current: int = 0
    guard: bool = False

    @property
    def close_ratio(self) -> float:
        """Share of the document's live meta.clause rows that would close."""
        return len(self.invalidate) / self.current if self.current else 0.0

    @property
    def graph_close_ratio(self) -> float:
        """Share of the document's in_source graph rows that would close."""
        closing = len(self.closed_nodes) + len(self.closed_edges)
        return closing / self.graph_current if self.graph_current else 0.0


@dataclass
class DocWrite:
    n_upserted: int = 0
    n_invalidated: int = 0
    n_closed_nodes: int = 0
    n_closed_edges: int = 0
    n_review: int = 0


def build_lists(
    plan: Plan,
    run_id: str,
    stability: Mapping[str, str],
    limits: LoadLimits,
    links: Sequence[A.PairLink] = (),
    kb_held: Sequence[str] = (),
) -> DocLists:
    """Step 4: every list of the document from its plan, plus the problems that hold it back.
    `links` are the Map B pairs of the document (Q08, glue/change_load.py). `kb_held` are the
    clauses Guardrails G3 kept out of the KB (Q09): no curated file, still in meta.clause / kg."""
    rows = R.clause_rows(plan, run_id)
    graph = A.build_graph(plan, run_id, stability, links, limits.pair_sim_min, limits.pair_conf)
    every = C.build_files(plan, limits.piece_max_tokens, limits.head_max_chars)
    held = set(kb_held)
    files = [f for f in every if f.clause_ver_id not in held]
    curated_ids = {f.clause_ver_id for f in every}  # the invariant holds before G3 takes some out
    problems = invariants.all_problems(plan, rows, graph.nodes, graph.edges, curated_ids)
    return DocLists(plan, rows, graph, files, problems, A.minimum_check(graph))


def kb_files(plan: Plan, limits: LoadLimits, kb_held: Sequence[str] = ()) -> list[C.CuratedFile]:
    """The curated files of the plan without the clauses kept out of the KB (Q09 G3)."""
    held = set(kb_held)
    files = C.build_files(plan, limits.piece_max_tokens, limits.head_max_chars)
    return [f for f in files if f.clause_ver_id not in held]


def diff_document(sql: Sql, lists: DocLists, limits: LoadLimits) -> DocDiff:
    """Compare the lists with the stored rows of the document (no writes)."""
    doc_id = lists.plan.doc.doc_id
    stored = {str(r["clause_ver_id"]): r for r in sql.query(R.FINGERPRINT_SQL, {"doc_id": doc_id})}
    changed = []
    for row in lists.rows:
        old = stored.get(str(row["clause_ver_id"]))
        if old is None or str(old["fp"]) != R.row_fingerprint(row):
            changed.append(row)
    wanted = {str(r["clause_ver_id"]) for r in lists.rows}
    live = [k for k, r in stored.items() if r["doc_status"] != INVALID]
    invalidate = sorted(k for k in live if k not in wanted)
    ids = A.stored_ids(sql, doc_id)
    diff = DocDiff(
        changed=changed,
        unchanged=len(lists.rows) - len(changed),
        invalidate=invalidate,
        current=len(live),
        closed_nodes=sorted(ids["node"] - {str(n["id"]) for n in lists.graph.nodes}),
        closed_edges=sorted(ids["edge"] - {str(e["id"]) for e in lists.graph.edges}),
        graph_current=len(ids["node"]) + len(ids["edge"]),
    )
    diff.guard = (
        diff.close_ratio > limits.close_ratio_max
        or diff.graph_close_ratio > limits.kg_close_ratio_max
    )
    return diff


def review_line(
    *,
    kind: str,
    reason: str,
    run_id: str,
    doc_id: Optional[str],
    version_id: Optional[str] = None,
    target: str,
    evidence: Optional[str] = None,
    source_url: Optional[str] = None,
    payload: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """A review.item line made by the load (same id recipe as ingest/parse review lines)."""
    digest = hashlib.sha256(
        "|".join([run_id, doc_id or "", target, kind, reason]).encode("utf-8")
    ).hexdigest()
    return {
        "id": "rv-" + digest[:24],
        "kind": kind,
        "doc_id": doc_id,
        "version_id": version_id,
        "clause_ver_id": None,
        "reason": reason,
        "evidence": evidence,
        "run_id": run_id,
        "source_url": source_url,
        "confidence": None,
        "impact": None,
        "payload": dict(payload or {}, target=target),
    }


def review_params(line: Mapping[str, Any]) -> dict[str, Any]:
    """A staging/review line -> REVIEW_INSERT_SQL parameters (missing columns are null)."""
    if not line.get("id") or not line.get("kind") or not line.get("reason"):
        raise InvalidError("review line needs id, kind and reason")
    out = {col: line.get(col) for col in REVIEW_COLUMNS}
    out["payload"] = dict(line.get("payload") or {})
    return out


def insert_reviews(sql: Sql, lines: Sequence[Mapping[str, Any]], batch_rows: int = 200) -> int:
    params = [review_params(ln) for ln in lines]
    if params:
        sql.batch(REVIEW_INSERT_SQL, params, chunk=batch_rows)
    return len(params)


def write_document(
    sql: Sql,
    lists: DocLists,
    diff: DocDiff,
    run_id: str,
    limits: LoadLimits,
    reviews: Sequence[Mapping[str, Any]] = (),
) -> DocWrite:
    """Step 5 for one document. Call inside `transaction()`; any error rolls everything back."""
    doc_id = lists.plan.doc.doc_id
    out = DocWrite()
    for part in A.chunks(diff.changed, limits.batch_rows, limits.batch_bytes):
        sql.batch(R.UPSERT_SQL, part, chunk=limits.batch_rows)
        out.n_upserted += len(part)
    A.upsert_graph(sql, lists.graph, limits.batch_rows, limits.batch_bytes)
    mismatch = A.reconcile(sql, doc_id, run_id, lists.graph)
    if mismatch:
        raise ReconcileError(doc_id + ": " + "; ".join(mismatch))
    if not diff.guard:
        if diff.invalidate:
            out.n_invalidated = sql.execute(
                R.CLOSE_SQL,
                {"invalid": INVALID, "run_id": run_id, "doc_id": doc_id, "ids": diff.invalidate},
            )
        closed = A.close_graph(sql, doc_id, run_id)
        out.n_closed_nodes, out.n_closed_edges = closed["node"], closed["edge"]
    out.n_review = insert_reviews(sql, reviews, limits.batch_rows)
    return out
