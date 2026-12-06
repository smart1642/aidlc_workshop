"""Map B results in the load: `meta.clause_change`, the version verdict and the pair links
(07-parse-ingest-kb.md 16, 04-data-model.md 4.2 · 8.1, 08-graph.md 4.3, PI-12, D-127 · D-128).

Map B (`rqa-compare-lambda`, ingest/compare/) writes one file per document:

    staging/change/run_id={run}/{doc_id}.json
    {"schema_version": "1.0", "run_id", "doc_id", "source",
     "pairs": [{"from_ver", "to_ver", "rows": [<meta.clause_change row>]}]}

A pair is two adjacent `final` versions of the document's plan (the same plan the load builds,
glue/model.py). Row keys follow the received DDL: `added` -> `from_ver = ''`, `deleted` ->
`to_ver = ''`; `from_key` (D-128) is the old side's clause_key (NULL for `added`).
Unchanged clauses have no row.

abox-load (glue/load.py) uses this module to
- check the file (`parse_doc`), upsert its rows inside the document transaction (`UPSERT_SQL`),
- give the graph the pairs whose number changed (`links`): this run's pairs, else the rows
  already stored for the other adjacent pairs (so a later run rebuilds the same edges),
- write the verdict of each compared version into the registry (`verdicts`): a substantive
  change -> `REVISED`, editorial only -> `EDITORIAL`, none -> `UNCHANGED`, plus
  `revision_counts`. A change the model could not classify counts as substantive (D-127).
Python 3.9 syntax.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional

from glue.abox_load import PairLink
from glue.model import Plan
from rqa_common import s3keys
from rqa_common.errors import InvalidError
from rqa_common.ports import ObjectStore, Sql

SCHEMA_VERSION = "1.0"
CHANGE_TYPES = ("modified", "added", "deleted", "renumbered")
MATCH_METHODS = ("number", "similarity", "llm")
CHANGE_CLASSES = ("substantive", "editorial")
REVISED, EDITORIAL, UNCHANGED = "REVISED", "EDITORIAL", "UNCHANGED"
# registry `status` values a verdict may replace (04-data-model.md 8.1); FAILED, WITHDRAWN and
# the unused REVIEW / QUARANTINED stay.
VERDICT_REPLACES = ("NEW", "CHANGED", REVISED, EDITORIAL, UNCHANGED)
COLUMNS = (
    "clause_key",
    "from_ver",
    "to_ver",
    "change_type",
    "match_method",
    "match_score",
    "change_class",
    "summary",
    "evidence_from",
    "evidence_to",
    "model",
    "prompt_version",
    "confidence",
    "run_id",
    "doc_id",
    "from_key",
)
_TEXT_FIELDS = ("summary", "evidence_from", "evidence_to", "model", "prompt_version")
UPSERT_SQL = """
INSERT INTO meta.clause_change (clause_key, from_ver, to_ver, change_type, match_method,
  match_score, change_class, summary, evidence_from, evidence_to, model, prompt_version,
  confidence, run_id, doc_id, from_key)
VALUES (:clause_key, :from_ver, :to_ver, :change_type, :match_method, :match_score,
  :change_class, :summary, :evidence_from, :evidence_to, :model, :prompt_version, :confidence,
  :run_id, :doc_id, :from_key)
ON CONFLICT (clause_key, from_ver, to_ver) DO UPDATE SET
  change_type = EXCLUDED.change_type, match_method = EXCLUDED.match_method,
  match_score = EXCLUDED.match_score, change_class = EXCLUDED.change_class,
  summary = EXCLUDED.summary, evidence_from = EXCLUDED.evidence_from,
  evidence_to = EXCLUDED.evidence_to, model = EXCLUDED.model,
  prompt_version = EXCLUDED.prompt_version, confidence = EXCLUDED.confidence,
  run_id = EXCLUDED.run_id, doc_id = EXCLUDED.doc_id, from_key = EXCLUDED.from_key
"""
STORED_SQL = (
    "SELECT clause_key, from_key, from_ver, to_ver, match_method FROM meta.clause_change"
    " WHERE doc_id = :doc_id AND from_ver <> '' AND to_ver <> ''"
    " AND match_method = ANY(:methods::text[]) ORDER BY clause_key, from_ver, to_ver"
)


@dataclass
class Pair:
    from_ver: str
    to_ver: str
    rows: list[dict[str, Any]] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        """`revision_counts` (04-data-model.md 3.2): unclassified rows count as substantive."""
        sub = sum(1 for r in self.rows if r.get("change_class") == "substantive")
        edit = sum(1 for r in self.rows if r.get("change_class") == "editorial")
        unknown = len(self.rows) - sub - edit
        out = {"substantive": sub + unknown, "editorial": edit}
        if unknown:
            out["unclassified"] = unknown
        return out

    def verdict(self) -> str:
        counts = self.counts()
        if counts["substantive"]:
            return REVISED
        return EDITORIAL if counts["editorial"] else UNCHANGED


@dataclass
class DocChanges:
    doc_id: str
    pairs: list[Pair]

    def pair_keys(self) -> set[tuple[str, str]]:
        return {(p.from_ver, p.to_ver) for p in self.pairs}


def _opt_str(row: Mapping[str, Any], key: str) -> Optional[str]:
    value = row.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidError("clause_change " + key + " must be a string")
    return value


def _opt_num(row: Mapping[str, Any], key: str) -> Optional[float]:
    value = row.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise InvalidError("clause_change " + key + " must be a number in [0, 1]")
    return float(value)


def check_row(row: Mapping[str, Any], pair: Pair) -> dict[str, Any]:
    """One row of a pair, checked against the closed value lists and the key convention."""
    out: dict[str, Any] = {}
    change_type = row.get("change_type")
    if change_type not in CHANGE_TYPES:
        raise InvalidError("clause_change change_type outside the list: " + repr(change_type))
    method = row.get("match_method")
    if method is not None and method not in MATCH_METHODS:
        raise InvalidError("clause_change match_method outside the list: " + repr(method))
    klass = row.get("change_class")
    if klass is not None and klass not in CHANGE_CLASSES:
        raise InvalidError("clause_change change_class outside the list: " + repr(klass))
    key = row.get("clause_key")
    if not isinstance(key, str) or not key:
        raise InvalidError("clause_change needs clause_key")
    want_from = "" if change_type == "added" else pair.from_ver
    want_to = "" if change_type == "deleted" else pair.to_ver
    if row.get("from_ver") != want_from or row.get("to_ver") != want_to:
        raise InvalidError("clause_change " + key + " versions do not match its pair")
    from_key = _opt_str(row, "from_key")
    if (change_type == "added") != (from_key is None):
        raise InvalidError("clause_change " + key + ": from_key only and always with an old side")
    if change_type in ("added", "deleted") and method is not None:
        raise InvalidError("clause_change " + key + ": added / deleted rows have no match")
    if change_type in ("modified", "renumbered") and method is None:
        raise InvalidError("clause_change " + key + ": a matched row needs match_method")
    out.update(
        clause_key=key,
        from_ver=want_from,
        to_ver=want_to,
        change_type=change_type,
        match_method=method,
        match_score=_opt_num(row, "match_score"),
        change_class=klass,
        confidence=_opt_num(row, "confidence"),
        from_key=from_key,
    )
    for name in _TEXT_FIELDS:
        out[name] = _opt_str(row, name)
    return out


def parse_doc(data: Any, run_id: str) -> DocChanges:
    """A staging/change file -> DocChanges (InvalidError when it breaks the format)."""
    if not isinstance(data, Mapping) or data.get("schema_version") != SCHEMA_VERSION:
        raise InvalidError("staging/change file needs schema_version " + SCHEMA_VERSION)
    if data.get("run_id") != run_id:
        raise InvalidError("staging/change file of another run: " + repr(data.get("run_id")))
    doc_id = data.get("doc_id")
    if not isinstance(doc_id, str) or not doc_id:
        raise InvalidError("staging/change file needs doc_id")
    pairs = []
    seen: set[tuple[str, str]] = set()
    for raw in data.get("pairs") or []:
        pair = Pair(str(raw.get("from_ver") or ""), str(raw.get("to_ver") or ""))
        if not pair.from_ver or not pair.to_ver or (pair.from_ver, pair.to_ver) in seen:
            raise InvalidError("staging/change pair needs from_ver / to_ver once: " + doc_id)
        seen.add((pair.from_ver, pair.to_ver))
        pair.rows = [check_row(r, pair) for r in raw.get("rows") or []]
        keys = [(r["clause_key"], r["from_ver"], r["to_ver"]) for r in pair.rows]
        if len(keys) != len(set(keys)):
            raise InvalidError("staging/change rows repeat a key in " + doc_id)
        pairs.append(pair)
    return DocChanges(doc_id, pairs)


def read_changes(store: ObjectStore, run_id: str) -> dict[str, Any]:
    """{doc_id: raw JSON} of this run's Map B files (checked per document by the load)."""
    out: dict[str, Any] = {}
    for key in sorted(store.list(s3keys.staging_prefix("change", run_id))):
        if key.endswith(".json"):
            data = json.loads(store.get(key).decode("utf-8"))
            out[str(data.get("doc_id") or key)] = data
    return out


def adjacent_pairs(plan: Plan) -> list[tuple[str, str]]:
    """(from_ver, to_ver) of every two adjacent final versions, oldest first."""
    finals = plan.finals()
    return [(finals[i - 1].version_id, finals[i].version_id) for i in range(1, len(finals))]


def wanted_pairs(plan: Plan, this_run: Sequence[str]) -> list[tuple[str, str]]:
    """The adjacent pairs Map B compares: a side came in this run (by registry SK). A version put
    between two old ones gives two pairs (07 16: inside a document, in version order)."""
    sks = {v.version_id: v.registry_sk for v in plan.finals()}
    run = set(this_run)
    return [p for p in adjacent_pairs(plan) if sks[p[0]] in run or sks[p[1]] in run]


def links(
    plan: Plan, staged: Optional[DocChanges], stored: Sequence[Mapping[str, Any]]
) -> list[PairLink]:
    """Pairs whose number changed for the graph: this run's pairs win over the stored rows of
    the same pair; a pair that is no longer adjacent in the plan is left out."""
    adjacent = set(adjacent_pairs(plan))
    staged_keys = staged.pair_keys() if staged else set()
    out: list[PairLink] = []
    rows: list[Mapping[str, Any]] = []
    if staged:
        rows = [r for p in staged.pairs for r in p.rows]
    rows += [r for r in stored if (r["from_ver"], r["to_ver"]) not in staged_keys]
    for r in rows:
        method = r.get("match_method")
        if method not in ("similarity", "llm") or not r.get("from_key"):
            continue
        if (r["from_ver"], r["to_ver"]) not in adjacent:
            continue
        out.append(
            PairLink(
                str(r["clause_key"]),
                str(r["to_ver"]),
                str(r["from_key"]),
                str(r["from_ver"]),
                str(method),
            )
        )
    return sorted(out, key=lambda lk: (lk.to_ver, lk.to_key))


def stored_rows(sql: Sql, doc_id: str) -> list[dict[str, Any]]:
    return sql.query(STORED_SQL, {"doc_id": doc_id, "methods": ["similarity", "llm"]})


def change_params(row: Mapping[str, Any], doc_id: str, run_id: str) -> dict[str, Any]:
    out = {c: row.get(c) for c in COLUMNS}
    out["doc_id"] = doc_id
    out["run_id"] = run_id
    return out


def write_changes(
    sql: Sql, staged: Optional[DocChanges], doc_id: str, run_id: str, batch_rows: int = 200
) -> int:
    """Upsert this run's rows of the document (inside its transaction). Returns the row count."""
    if staged is None:
        return 0
    params = [change_params(r, doc_id, run_id) for p in staged.pairs for r in p.rows]
    if params:
        sql.batch(UPSERT_SQL, params, chunk=batch_rows)
    return len(params)


def verdicts(
    plan: Plan, staged: Optional[DocChanges], items: Mapping[str, Mapping[str, Any]]
) -> dict[str, dict[str, Any]]:
    """{registry SK of the new version: {status, revision_counts}} for this run's adjacent
    pairs; a version whose `status` is outside VERDICT_REPLACES keeps it."""
    if staged is None:
        return {}
    adjacent = set(adjacent_pairs(plan))
    by_ver = {v.version_id: v for v in plan.finals()}
    out: dict[str, dict[str, Any]] = {}
    for pair in staged.pairs:
        if (pair.from_ver, pair.to_ver) not in adjacent:
            continue
        sk = by_ver[pair.to_ver].registry_sk
        if not sk or (items.get(sk) or {}).get("status") not in VERDICT_REPLACES:
            continue
        out[sk] = {"status": pair.verdict(), "revision_counts": pair.counts()}
    return out


def stale_pairs(plan: Plan, staged: Optional[DocChanges]) -> list[tuple[str, str]]:
    """This run's pairs that are not adjacent in the plan (ignored, reported in the summary)."""
    if staged is None:
        return []
    adjacent = set(adjacent_pairs(plan))
    return sorted(k for k in staged.pair_keys() if k not in adjacent)
