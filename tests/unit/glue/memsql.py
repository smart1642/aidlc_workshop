"""A recording `Sql` for glue/load.py unit tests (Python 3.9 syntax).

It answers only what the load asks: stored fingerprints / IDs (scripted, empty by default), the
reconcile counts (from the graph rows it was sent), the presence counts and the close counts.
Real SQL semantics are tested on PostgreSQL (test_doc_load_pg.py, test_load_pg.py).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any, Optional

from glue import abox_load as A
from glue import change_load as CH
from glue import clause_rows as R
from glue import doc_load as D
from glue import gates as G
from glue import invalidate as INV
from glue import kg_load as KL
from glue import notice as N


class MemSql:
    def __init__(self) -> None:
        self.batches: list[tuple[str, list[dict[str, Any]]]] = []
        self.executes: list[tuple[str, dict[str, Any]]] = []
        self.stored: dict[str, list[dict[str, Any]]] = {}  # doc_id -> fingerprint rows
        self.stored_ids: dict[str, dict[str, list[str]]] = {}  # doc_id -> {node|edge: ids}
        self.stored_changes: dict[str, list[dict[str, Any]]] = {}  # doc_id -> clause_change rows
        self.close_rowcount = 0
        self.kb_counts: list[dict[str, Any]] = []  # Q09 KB count gate rows {source, n}
        self.changes: list[
            dict[str, Any]
        ] = []  # Q09 notice rows {clause_key, change_type, summary}
        self.version_nodes: dict[str, list[str]] = {}  # Q09 "doc_id@version" -> node ids
        self.transactions = 0
        self.fail_on: Optional[str] = None
        # Q10 (glue/kg_load.py): scripted kg.judgement rows, meta.clause targets, Regulation windows
        self.judgements: list[dict[str, Any]] = []
        self.targets: list[dict[str, Any]] = []
        self.reg_windows: list[dict[str, Any]] = []

    def _graph(self, statement: str) -> list[dict[str, Any]]:
        return [p for sql, ps in self.batches if sql == statement for p in ps]

    def query(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> list[dict[str, Any]]:
        p = dict(params or {})
        if sql == R.FINGERPRINT_SQL:
            return list(self.stored.get(p["doc_id"], []))
        if sql == CH.STORED_SQL:
            return list(self.stored_changes.get(p["doc_id"], []))
        for kind in ("node", "edge"):
            if sql == A.STORED_IDS_SQL[kind]:
                ids = self.stored_ids.get(p["scope"]["doc_id"], {}).get(kind, [])
                return [{"id": i} for i in ids]
            if sql == A.COUNT_RUN_SQL[kind]:
                rows = self._graph(A.NODE_UPSERT_SQL if kind == "node" else A.EDGE_UPSERT_SQL)
                seen: dict[str, str] = {}
                for r in rows:
                    if (
                        r["props"].get("doc_id") == p["scope"]["doc_id"]
                        and r["run_id"] == p["run_id"]
                    ):
                        seen[r["id"]] = r["label"]
                counts: dict[str, int] = {}
                for label in seen.values():
                    counts[label] = counts.get(label, 0) + 1
                return [{"label": k, "n": v} for k, v in sorted(counts.items())]
        if sql in A.PRESENCE_SQL.values() or sql in KL.PRESENCE_EXTRA_SQL.values():
            return []
        if sql == G.KB_COUNT_SQL:
            return list(self.kb_counts)
        if sql == N.CHANGES_SQL:
            return list(self.changes)
        if sql == INV.NODE_IDS_SQL:
            scope = p["scope"]
            ids = self.version_nodes.get(scope["doc_id"] + "@" + scope["version_id"], [])
            return [{"id": i} for i in ids]
        if sql in KL.EXPORT_SQL.values():
            return []
        if sql == KL.AL.JUDGED_SQL:
            return [r for r in self.judgements if r["subject"] in p["subjects"]]
        if sql == KL.TARGETS_SQL:
            return [r for r in self.targets if r["clause_key"] in p["keys"]]
        if sql == KL.REG_WINDOW_SQL:
            return [r for r in self.reg_windows if r["doc_id"] in p["doc_ids"]]
        raise AssertionError("unexpected query: " + sql[:60])

    def execute(self, sql: str, params: Optional[Mapping[str, Any]] = None) -> int:
        self.executes.append((sql, dict(params or {})))
        return self.close_rowcount

    def batch(self, sql: str, param_sets: Sequence[Mapping[str, Any]], chunk: int = 500) -> int:
        if self.fail_on and self.fail_on in sql:
            raise RuntimeError("scripted failure")
        self.batches.append((sql, [dict(p) for p in param_sets]))
        return len(param_sets)

    @contextmanager
    def transaction(self) -> Iterator[MemSql]:
        self.transactions += 1
        yield self

    def rows(self, statement: str) -> list[dict[str, Any]]:
        return self._graph(statement)

    def reviews(self) -> list[dict[str, Any]]:
        return self._graph(D.REVIEW_INSERT_SQL)
