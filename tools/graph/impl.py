"""`revision_chain` (05-contracts.md 8.2, 08-graph.md 6, 09-retrieval-agent.md 3.2, D-081).

Start = the clause valid on `as_of` (else the nearest older version), then SUPERSEDES towards the
old side, depth 20 at most, oldest first. The SQL is the one of 08-graph.md 6 (named parameters
only), built in `kg/graph_sql.py` (KG-06); the depth limit is `revisionMaxDepth` of
kg/kg_schema.yaml. `change_type` is computed, not stored:
[1st phase] `first` / `modified` / `unchanged` from the edge's `same_text`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from kg import graph_sql, tbox
from rqa_common.errors import InvalidError
from rqa_common.ids import ymd_int
from tools.common import TOOL_SCHEMA_VERSION, ToolDeps, as_of_arg, date_text, int_value, offset_arg

# The 08-graph.md 6 statement now lives in kg/graph_sql.py (KG-06); kept here as a name.
REVISION_CHAIN_SQL = graph_sql.REVISION_CHAIN_SQL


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
    max_depth = int(tbox.bundled().defaults["revisionMaxDepth"])
    sql, params = graph_sql.revision_chain_sql(key, ymd_int(as_of) or 0, given, max_depth)
    rows = deps.sql.query(sql, params)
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
