"""`revision_chain` (05-contracts.md 8.2, 08-graph.md 6, 09-retrieval-agent.md 3.2, D-081).

Start = the clause valid on `as_of` (else the nearest older version), then SUPERSEDES towards the
old side, depth 20 at most, oldest first. The SQL is the one of 08-graph.md 6 (named parameters
only); Q10 (KG-06) moves the string to `kg/graph_sql.py`. `change_type` is computed, not stored:
[1st phase] `first` / `modified` / `unchanged` from the edge's `same_text`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from rqa_common.config import thresholds
from rqa_common.errors import InvalidError
from rqa_common.ids import ymd_int
from tools.common import TOOL_SCHEMA_VERSION, ToolDeps, as_of_arg, date_text, int_value, offset_arg

REVISION_CHAIN_SQL = """WITH RECURSIVE start AS (
  SELECT 'Clause:' || mc.clause_ver_id AS id
  FROM meta.clause mc
  WHERE mc.clause_key = :clause_key
    AND mc.doc_status = 'final'
    AND mc.valid_from <= :as_of
    AND (mc.window_state IN ('closed', 'open')
         OR (NOT :strict AND mc.window_state = 'open_no_start'))
  ORDER BY (mc.valid_to > :as_of) DESC,
           CASE WHEN mc.valid_from = 10000101
                THEN replace(left(mc.version_id, 10), '-', '')::int
                ELSE mc.valid_from END DESC,
           mc.version_id DESC
  LIMIT 1
),
chain(id, depth, path) AS (
  SELECT s.id, 0, ARRAY[s.id] FROM start s
  UNION ALL
  SELECT e.dst, c.depth + 1, c.path || e.dst
  FROM chain c
  JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND e.in_source AND NOT e.draft
  JOIN kg.node d ON d.id = e.dst AND d.label = 'Clause' AND d.doc_status = 'final' AND d.in_source
  WHERE c.depth < :max_depth AND e.dst <> ALL (c.path)
)
SELECT n.props->>'clause_ver_id' AS clause_ver_id,
       n.props->>'version_id'    AS version_id,
       n.valid_from, n.valid_to, n.doc_status,
       n.props->>'text_sha'      AS text_sha,
       n.props->>'window_state'  AS window_state,
       mc.version_label, to_char(mc.published_at, 'YYYY-MM-DD') AS published_at,
       e.props->>'same_text'     AS same_text,
       e.confidence              AS edge_confidence,
       e.how AS pair_how, e.evidence AS pair_evidence,
       e.props->>'skipped'       AS skipped,
       c.depth
FROM chain c
JOIN kg.node n ON n.id = c.id AND n.doc_status = 'final' AND n.in_source
JOIN meta.clause mc ON mc.clause_ver_id = n.props->>'clause_ver_id'
LEFT JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND e.in_source AND NOT e.draft
ORDER BY c.depth DESC"""


def pair_method(how: Any, evidence: Any) -> str:
    if how == "llm":
        return "llm"
    if evidence == "rule:similarity":
        return "similarity"
    return "rule"


def _change_type(row: Mapping[str, Any]) -> str:
    if row.get("same_text") is None:
        return "first"  # no outgoing SUPERSEDES: the oldest version of the chain
    return "unchanged" if str(row["same_text"]).lower() == "true" else "modified"


def _confidence(value: Any) -> float | None:
    if value is None:
        return None
    return round(float(value), 4)


def step_of(row: Mapping[str, Any], today: date) -> dict[str, Any]:
    first = row.get("same_text") is None
    valid_from, valid_to = int_value(row["valid_from"]), int_value(row["valid_to"])
    t = ymd_int(today) or 0
    skipped = row.get("skipped")
    return {
        "clause_ver_id": str(row["clause_ver_id"]),
        "version_id": str(row["version_id"]),
        "version_label": row.get("version_label"),
        "valid_from": date_text(valid_from),
        "valid_to": date_text(valid_to),
        "published_at": date_text(row.get("published_at")),
        "doc_status": str(row["doc_status"]),
        "window_state": str(row.get("window_state") or ""),
        "text_sha": str(row.get("text_sha") or ""),
        "change_type": _change_type(row),
        "change_class": None,
        "summary": None,
        "edge_confidence": None if first else _confidence(row.get("edge_confidence")),
        "is_current": valid_from <= t < valid_to,
        "pair_method": None
        if first
        else pair_method(row.get("pair_how"), row.get("pair_evidence")),
        "skipped": 0 if first or skipped in (None, "") else int(str(skipped)),
    }


def revision_chain(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    key = args.get("clause_key")
    if not isinstance(key, str) or not key.strip():
        raise InvalidError("clause_key is required", hint="clause_key")
    offset = offset_arg(args.get("offset"))
    today = deps.today()
    as_of, given = as_of_arg(args.get("as_of"), today)
    max_depth = thresholds().get_int("tools.revision_max_depth")
    rows = deps.sql.query(
        REVISION_CHAIN_SQL,
        {"clause_key": key, "as_of": ymd_int(as_of), "strict": given, "max_depth": max_depth},
    )
    steps = [step_of(r, today) for r in rows]
    deepest = max((int_value(r["depth"]) for r in rows), default=0)
    hit_depth = bool(rows) and deepest >= max_depth and rows[0].get("same_text") is not None
    window = steps[offset:]
    return {
        "schema_version": TOOL_SCHEMA_VERSION,
        "clause_key": key,
        "steps": window,
        "not_confirmed": not steps,
        "truncated": hit_depth,
        "next_offset": None,
    }
