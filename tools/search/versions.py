"""`get_revision_history` · `compare_versions` · `list_sources` (05-contracts.md 8.3,
09-retrieval-agent.md 3.4, Q13 AG-09). Lambda `rqa-tools-search`.

Fixed SQL with named parameters only, read with the readonly account (`ToolDeps.sql`):

- `get_revision_history(doc_id, from?, to?)`: the document's `RegulationVersion` nodes (final,
  in_source; the forced filter of 08-graph.md 8.2 mode `status`) in date order, with the
  substantive / editorial counts of `meta.clause_change` for the pair that ends at each version.
  A change the model could not classify counts as substantive (D-127). `content_hash` comes from
  the registry `VER#` items when `ToolDeps.registry` is there (a failed read leaves it null).
- `compare_versions(clause_key | doc_id, from_ver, to_ver)`: the `meta.clause_change` rows of
  every adjacent pair inside (from_ver, to_ver] (version_ids compare as text: `YYYY-MM-DD[.rN]`
  sorts by date), with a word diff of the two clause texts (final versions only).
- `list_sources(agency?)`: the `Regulation` nodes (in_source; withdrawn documents stay, with
  `status = withdrawn`) and their newest final version; `fetched_at` from the registry `DOC`
  item (`last_checked_at`) when the registry is there.

0 rows is `not_confirmed = true`, never an error. `offset` skips items (continue reading).
"""

from __future__ import annotations

import difflib
import itertools
from collections.abc import Mapping, Sequence
from typing import Any

from kg import graph_sql
from rqa_common.errors import InvalidError, RqaError
from rqa_common.ids import check_version_id, ymd_int
from rqa_common.logging import get_logger
from tools.common import ToolDeps, date_text, offset_arg

Q13_SCHEMA_VERSION = "1.0"
MAX_CHANGES = 200  # rows the code reads at most (the LLM sees max_items)
MAX_SOURCES = 500
REGISTRY_READS = 50  # fetched_at lookups per call (two GetItems each)
DIFF_CONTEXT = 4  # words kept around a change
DIFF_MAX_CHARS = 600
_log = get_logger("tools.search.versions")

HISTORY_SQL = (
    "SELECT n.props->>'version_id' AS version_id, n.props->>'version_label' AS version_label,"  # noqa: S608
    " n.valid_from, n.valid_to, n.doc_status, n.props->>'version_basis' AS version_basis,"
    " n.props->>'window_state' AS window_state,"
    " (SELECT r.props->>'source' FROM kg.node r WHERE r.id = :reg_id) AS source"
    " FROM kg.node n WHERE n.label = 'RegulationVersion' AND n.props->>'doc_id' = :doc_id AND "
    + graph_sql.common_where("n", ":as_of", "status")
    + " AND (CAST(:from_ymd AS int) IS NULL OR n.valid_to > :from_ymd)"
    " AND (CAST(:to_ymd AS int) IS NULL OR n.valid_from <= :to_ymd)"
    " ORDER BY n.valid_from, n.props->>'version_id'"
)
COUNTS_SQL = (
    "SELECT cc.from_ver, cc.to_ver,"
    " count(*) FILTER (WHERE cc.change_class = 'editorial') AS editorial,"
    " count(*) FILTER (WHERE cc.change_class IS DISTINCT FROM 'editorial') AS substantive"
    " FROM meta.clause_change cc WHERE cc.doc_id = :doc_id"
    " GROUP BY cc.from_ver, cc.to_ver"
)
_CHANGE_COLUMNS = (
    "SELECT cc.clause_key, cc.from_key, cc.from_ver, cc.to_ver, cc.change_type, cc.change_class,"
    " cc.match_method, cc.match_score, cc.summary, cc.evidence_from, cc.evidence_to,"
    " old.text AS text_from, new.text AS text_to"
    " FROM meta.clause_change cc"
    " LEFT JOIN meta.clause old ON cc.from_ver <> ''"
    " AND old.clause_key = COALESCE(cc.from_key, cc.clause_key)"
    " AND old.version_id = cc.from_ver AND old.doc_status = 'final'"
    " LEFT JOIN meta.clause new ON cc.to_ver <> '' AND new.clause_key = cc.clause_key"
    " AND new.version_id = cc.to_ver AND new.doc_status = 'final'"
)
_PAIR_WINDOW = (
    " AND ((cc.to_ver <> '' AND cc.to_ver > :from_ver AND cc.to_ver <= :to_ver)"
    " OR (cc.to_ver = '' AND cc.from_ver >= :from_ver AND cc.from_ver < :to_ver))"
    " ORDER BY cc.clause_key, cc.to_ver, cc.from_ver LIMIT :max_rows"
)
COMPARE_BY_DOC_SQL = _CHANGE_COLUMNS + " WHERE cc.doc_id = :doc_id" + _PAIR_WINDOW
COMPARE_BY_KEY_SQL = (
    _CHANGE_COLUMNS + " WHERE (cc.clause_key = :clause_key OR cc.from_key = :clause_key)"
) + _PAIR_WINDOW
SOURCES_SQL = (
    "SELECT r.props->>'source' AS source, r.props->>'doc_id' AS doc_id,"  # noqa: S608
    " r.props->>'title' AS title, r.props->>'lifecycle' AS lifecycle,"
    " r.props->>'replaced_by' AS replaced_by, v.version_id, v.valid_from"
    " FROM kg.node r LEFT JOIN LATERAL ("
    " SELECT n.props->>'version_id' AS version_id, n.valid_from FROM kg.edge e"
    " JOIN kg.node n ON n.id = e.dst AND n.label = 'RegulationVersion' AND "
    + graph_sql.common_where("n", ":as_of", "status")
    + " WHERE e.src = r.id AND e.label = 'HAS_VERSION' AND "
    + graph_sql.edge_where("e")
    + " ORDER BY n.valid_from DESC, n.props->>'version_id' DESC LIMIT 1) v ON true"
    " WHERE r.label = 'Regulation' AND "
    + graph_sql.common_where("r", ":as_of", "anchor")
    + " AND (CAST(:agency AS text) IS NULL OR r.props->>'source' = :agency)"
    " ORDER BY r.props->>'source', r.props->>'doc_id' LIMIT :max_rows"
)


def _text_arg(args: Mapping[str, Any], name: str) -> str | None:
    value = args.get(name)
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not value.strip():
        raise InvalidError(name + " must be a non-empty string", hint=name)
    return value.strip()


def _required(args: Mapping[str, Any], name: str) -> str:
    value = _text_arg(args, name)
    if value is None:
        raise InvalidError(name + " is required", hint=name)
    return value


def _date_arg(args: Mapping[str, Any], name: str) -> int | None:
    value = _text_arg(args, name)
    return None if value is None else ymd_int(value)


def _dates(row: Mapping[str, Any]) -> tuple[str | None, str | None]:
    return date_text(row.get("valid_from")), date_text(row.get("valid_to"))


def _doc_pk(source: str, doc_id: str) -> str:
    return "DOC#" + source + "#" + doc_id


def _registry_hashes(deps: ToolDeps, source: str | None, doc_id: str) -> dict[str, str]:
    """{version_id: content_hash} of the registry VER# items; {} when it cannot be read."""
    if deps.registry is None or not source:
        return {}
    try:
        items = deps.registry.query(_doc_pk(source, doc_id), "VER#")
    except (RqaError, OSError) as e:  # the hash is optional: log, answer without it
        _log.event("registry_read_failed", level="WARN", tool="get_revision_history", error=str(e))
        return {}
    out: dict[str, str] = {}
    for item in items:
        vid, chash = item.get("version_id"), item.get("content_hash")
        if isinstance(vid, str) and isinstance(chash, str):
            out[vid] = chash
    return out


def _counts(rows: Sequence[Mapping[str, Any]], order: Sequence[str]) -> dict[str, tuple[int, int]]:
    """{to version: (substantive, editorial)}. A `deleted` row (to_ver '') belongs to the version
    that follows its from_ver."""
    following = dict(itertools.pairwise(order))
    out: dict[str, tuple[int, int]] = {}
    for r in rows:
        to_ver = str(r.get("to_ver") or "") or following.get(str(r.get("from_ver") or ""), "")
        if not to_ver:
            continue
        sub, edit = out.get(to_ver, (0, 0))
        out[to_ver] = (sub + int(r.get("substantive") or 0), edit + int(r.get("editorial") or 0))
    return out


def get_revision_history(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    doc_id = _required(args, "doc_id")
    offset = offset_arg(args.get("offset"))
    from_ymd, to_ymd = _date_arg(args, "from"), _date_arg(args, "to")
    if from_ymd is not None and to_ymd is not None and from_ymd > to_ymd:
        raise InvalidError("from must not be after to", hint="from")
    rows = deps.sql.query(
        HISTORY_SQL,
        {
            "doc_id": doc_id,
            "reg_id": "Regulation:" + doc_id,
            "from_ymd": from_ymd,
            "to_ymd": to_ymd,
        },
    )
    order = [str(r["version_id"]) for r in rows]
    counts = _counts(deps.sql.query(COUNTS_SQL, {"doc_id": doc_id}), order) if rows else {}
    hashes = _registry_hashes(deps, rows[0].get("source") if rows else None, doc_id)
    versions = []
    for r in rows:
        vid = str(r["version_id"])
        valid_from, valid_to = _dates(r)
        sub, edit = counts.get(vid, (0, 0))
        versions.append(
            {
                "version_id": vid,
                "version_label": r.get("version_label"),
                "valid_from": valid_from,
                "valid_to": valid_to,
                "version_basis": r.get("version_basis"),
                "window_state": r.get("window_state"),
                "content_hash": hashes.get(vid),
                "doc_status": str(r["doc_status"]),
                "substantive": sub,
                "editorial": edit,
                "compared": vid in counts,
            }
        )
    return {
        "schema_version": Q13_SCHEMA_VERSION,
        "doc_id": doc_id,
        "versions": versions[offset:],
        "not_confirmed": not versions,
        "truncated": False,
        "next_offset": None,
    }


def word_diff(old: str | None, new: str | None) -> str | None:
    """`[-removed-] {+added+}` around each change, DIFF_CONTEXT words of context, capped."""
    if not old or not new or old == new:
        return None
    a, b = old.split(), new.split()
    parts: list[str] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            words = a[i1:i2]
            if len(words) > 2 * DIFF_CONTEXT:
                head = words[:DIFF_CONTEXT] if parts else []
                words = [*head, "…", *words[-DIFF_CONTEXT:]]
            parts.append(" ".join(words))
            continue
        if i2 > i1:
            parts.append("[-" + " ".join(a[i1:i2]) + "-]")
        if j2 > j1:
            parts.append("{+" + " ".join(b[j1:j2]) + "+}")
    text = " ".join(p for p in parts if p)
    return text if len(text) <= DIFF_MAX_CHARS else text[: DIFF_MAX_CHARS - 1] + "…"


def _score(value: Any) -> float | None:
    return None if value is None else round(float(value), 4)


def compare_versions(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    clause_key = _text_arg(args, "clause_key")
    doc_id = None if clause_key else _text_arg(args, "doc_id")
    if not clause_key and not doc_id:
        raise InvalidError("clause_key or doc_id is required", hint="clause_key")
    from_ver = check_version_id(_required(args, "from_ver"))
    to_ver = check_version_id(_required(args, "to_ver"))
    if from_ver >= to_ver:
        raise InvalidError("from_ver must be older than to_ver", hint="from_ver")
    offset = offset_arg(args.get("offset"))
    params: dict[str, Any] = {"from_ver": from_ver, "to_ver": to_ver, "max_rows": MAX_CHANGES}
    if clause_key:
        params["clause_key"] = clause_key
        rows = deps.sql.query(COMPARE_BY_KEY_SQL, params)
    else:
        params["doc_id"] = doc_id
        rows = deps.sql.query(COMPARE_BY_DOC_SQL, params)
    changes = [
        {
            "clause_key": str(r["clause_key"]),
            "from_key": r.get("from_key"),
            "from_ver": str(r.get("from_ver") or ""),
            "to_ver": str(r.get("to_ver") or ""),
            "change_type": str(r["change_type"]),
            "change_class": r.get("change_class"),
            "match_method": r.get("match_method"),
            "match_score": _score(r.get("match_score")),
            "summary": r.get("summary"),
            "evidence_from": r.get("evidence_from"),
            "evidence_to": r.get("evidence_to"),
            "diff": word_diff(r.get("text_from"), r.get("text_to")),
        }
        for r in rows
    ]
    return {
        "schema_version": Q13_SCHEMA_VERSION,
        "clause_key": clause_key,
        "doc_id": doc_id,
        "from_ver": from_ver,
        "to_ver": to_ver,
        "changes": changes[offset:],
        "not_confirmed": not changes,
        "truncated": len(rows) >= MAX_CHANGES,
        "next_offset": None,
    }


def _fetched_at(deps: ToolDeps, source: str, doc_id: str) -> str | None:
    if deps.registry is None:
        return None
    try:
        item = deps.registry.get(_doc_pk(source, doc_id), "DOC")
    except (RqaError, OSError) as e:
        _log.event("registry_read_failed", level="WARN", tool="list_sources", error=str(e))
        return None
    value = (item or {}).get("last_checked_at")
    return str(value) if value else None


def list_sources(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    agency = _text_arg(args, "agency")
    agency = agency.upper() if agency else None
    offset = offset_arg(args.get("offset"))
    rows = deps.sql.query(SOURCES_SQL, {"agency": agency, "max_rows": MAX_SOURCES})
    sources = []
    for i, r in enumerate(rows):
        source, doc_id = str(r["source"]), str(r["doc_id"])
        sources.append(
            {
                "source": source,
                "doc_id": doc_id,
                "title": r.get("title"),
                "latest_version_id": r.get("version_id"),
                "latest_valid_from": date_text(r.get("valid_from")),
                "fetched_at": _fetched_at(deps, source, doc_id)
                if offset <= i < offset + REGISTRY_READS
                else None,
                "status": r.get("lifecycle") or "final",
                "replaced_by": r.get("replaced_by"),
            }
        )
    return {
        "schema_version": Q13_SCHEMA_VERSION,
        "agency": agency,
        "sources": sources[offset:],
        "not_confirmed": not sources,
        "truncated": len(rows) >= MAX_SOURCES,
        "next_offset": None,
    }
