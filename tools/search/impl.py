"""`search_clauses` and `get_clause` (05-contracts.md 8.2, 09-retrieval-agent.md 2 · 3.2).

One implementation for every entry point: the Runtime wraps these functions in P06
(`agent/tools_local.py`), Q13 adds the Lambda handler and FastMCP over the same functions.
Arguments arrive after `tools.spec.drop_unknown` + `check_args`; the functions check the limits
again (defence in depth) and raise RqaError, which the caller turns into an envelope.

search_clauses (2.1, [1st phase]): forced filter -> code lookup channel (minimal) -> KB HYBRID 30
-> group by clause_ver_id -> meta.clause re-check -> per-document cap -> top_k -> notices.
The size cut (`max_items` / `max_chars`) is done by the caller that shows the result to the LLM.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from rqa_common.codes import extract_codes
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, NotFoundError
from rqa_common.ids import ymd_int
from rqa_common.logging import get_logger
from tools.common import (
    CLAUSE_COLUMNS,
    TOOL_SCHEMA_VERSION,
    ToolDeps,
    as_of_arg,
    clause_out,
    common_where,
    date_text,
    offset_arg,
    statuses,
    where_params,
)
from tools.search.filters import doc_types_named, expand_agencies, kb_filters

MAIN_KB = "main"
NOT_FOUND_HINT = "search_clauses로 먼저 찾을 것"
_log = get_logger("tools.search")
_HEADER_RE = re.compile(r"^\[[^\]\n]*\]\s*$")
_HEAD_SENTENCE_PREFIX = "[머리] "


# --- search_clauses ----------------------------------------------------------------------------


def excerpt_of(piece_text: str, limit: int) -> str:
    """Body of a curated piece without its context header and repeated head sentence."""
    lines = piece_text.splitlines()
    while lines and (_HEADER_RE.match(lines[0]) or lines[0].startswith(_HEAD_SENTENCE_PREFIX)):
        lines = lines[1:]
    body = "\n".join(lines).strip()
    return body[:limit]


def _top_k(value: Any) -> int:
    top_k = 5 if value is None else value
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
        raise InvalidError("top_k must be 1..10", hint="top_k는 10 이하")
    return top_k


def _title_docs(deps: ToolDeps, query: str) -> list[str]:
    """Documents whose title appears in the query (document clue of the code channel)."""
    rows = deps.sql.query(
        """SELECT DISTINCT n.props->>'doc_id' AS doc_id
FROM kg.node n
WHERE n.label = 'Regulation' AND n.in_source
  AND length(n.props->>'title') >= 4
  AND strpos(lower(:q), lower(n.props->>'title')) > 0
ORDER BY 1
LIMIT 3""",
        {"q": query},
    )
    return [str(r["doc_id"]) for r in rows if r.get("doc_id")]


def _code_rows(
    deps: ToolDeps,
    codes: list[str],
    doc_ids: list[str],
    where: str,
    params: dict[str, Any],
    limit: int,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for code in codes:
        if len(out) >= limit:
            break
        rows = deps.sql.query(
            "SELECT "
            + CLAUSE_COLUMNS
            + ", left(mc.text, 2000) AS text\nFROM meta.clause mc\nWHERE "
            + where
            + "\n  AND mc.doc_id = ANY(:code_docs::text[])"
            + "\n  AND (mc.number = :code OR mc.number LIKE :code || '.%')"
            + "\nORDER BY mc.clause_key, mc.valid_from DESC\nLIMIT :code_limit",
            {**params, "code_docs": doc_ids, "code": code, "code_limit": limit - len(out)},
        )
        out.extend(r for r in rows if r["clause_ver_id"] not in {o["clause_ver_id"] for o in out})
    return out


def _group_hits(hits: list[dict[str, Any]], excerpt_chars: int) -> dict[str, dict[str, Any]]:
    """clause_ver_id -> {score (best piece), piece_nos, excerpt (best piece)} in KB order."""
    grouped: dict[str, dict[str, Any]] = {}
    for hit in hits:
        meta = hit.get("metadata") or {}
        cvid = meta.get("clause_ver_id")
        if not cvid:
            continue
        score = float(hit.get("score") or 0.0)
        piece = meta.get("piece_no")
        entry = grouped.get(cvid)
        if entry is None:
            entry = {"score": score, "piece_nos": [], "text": str(hit.get("text") or "")}
            grouped[cvid] = entry
        elif score > entry["score"]:
            entry["score"] = score
            entry["text"] = str(hit.get("text") or "")
        if (
            isinstance(piece, int)
            and not isinstance(piece, bool)
            and piece not in entry["piece_nos"]
        ):
            entry["piece_nos"].append(piece)
    for entry in grouped.values():
        entry["piece_nos"].sort()
        entry["excerpt"] = excerpt_of(entry.pop("text"), excerpt_chars)
    return grouped


def _revalidate(
    deps: ToolDeps, ids: list[str], where: str, params: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    if not ids:
        return {}
    rows = deps.sql.query(
        "SELECT "
        + CLAUSE_COLUMNS
        + "\nFROM meta.clause mc\nWHERE mc.clause_ver_id = ANY(:ids::text[])\n  AND "
        + where,
        {**params, "ids": ids},
    )
    return {str(r["clause_ver_id"]): r for r in rows}


def _item(
    row: Mapping[str, Any], score: float, piece_nos: list[int], excerpt: str
) -> dict[str, Any]:
    c = clause_out(row)
    return {
        "clause_ver_id": c["clause_ver_id"],
        "clause_key": c["clause_key"],
        "doc_id": c["doc_id"],
        "agency": c["agency"],
        "piece_nos": piece_nos,
        "excerpt": excerpt,
        "score": round(score, 6),
        "score_source": "kb",
        "version_id": c["version_id"],
        "version_label": c["version_label"],
        "valid_from": c["valid_from"],
        "valid_to": c["valid_to"],
        "published_at": c["published_at"],
        "version_basis": c["version_basis"],
        "window_state": c["window_state"],
        "source_url": c["source_url"],
        "trust": c["trust"],
    }


def notices_for(deps: ToolDeps, doc_ids: list[str], as_of: date) -> list[dict[str, Any]]:
    """Withdrawn / replaced documents among `doc_ids` whose end date is on or before as_of."""
    if not doc_ids:
        return []
    rows = deps.sql.query(
        """SELECT n.props->>'doc_id' AS doc_id, n.props->>'lifecycle' AS lifecycle,
       n.props->>'ended_at' AS ended_at, n.props->>'replaced_by' AS replaced_by, n.valid_to
FROM kg.node n
WHERE n.label = 'Regulation' AND n.in_source
  AND n.props->>'doc_id' = ANY(:doc_ids::text[])
  AND n.props->>'lifecycle' = 'withdrawn'
ORDER BY 1""",
        {"doc_ids": sorted(set(doc_ids))},
    )
    out: list[dict[str, Any]] = []
    for r in rows:
        ended = date_text(r.get("ended_at")) or date_text(r.get("valid_to"))
        if ended is not None and ended > as_of.isoformat():
            continue  # still in force on as_of: its text is cited, no notice (D-099)
        replaced_by = r.get("replaced_by") or None
        out.append(
            {
                "doc_id": str(r["doc_id"]),
                "doc_status": str(r.get("lifecycle") or "withdrawn"),
                "valid_to": ended,
                "replaced_by_doc_id": replaced_by,
                "reason": "replaced" if replaced_by else "withdrawn",
            }
        )
    return out


def search_clauses(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    t = thresholds()
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        raise InvalidError("query is required", hint="query")
    if (args.get("kb") or MAIN_KB) != MAIN_KB:
        raise InvalidError("kb must be main until R07", hint="kb: main")
    top_k = _top_k(args.get("top_k"))
    offset = offset_arg(args.get("offset"))
    as_of, given = as_of_arg(args.get("as_of"), deps.today())
    include_draft = bool(args.get("include_draft", False))
    doc_id = args.get("doc_id") or None
    filt = args.get("filter") or {}
    asked_agencies = [str(a) for a in filt.get("agency") or []]
    asked_types = [str(d) for d in filt.get("doc_type") or []]
    if deps.kb is None:
        raise ConfigError("search_clauses needs a VectorSearch adapter", hint="RQA_KB_ID")

    applied: dict[str, Any] = {
        "as_of": as_of.isoformat(),
        "doc_status": statuses(include_draft),
        "time_query": given,
        "revalidated": True,
    }
    agencies: list[str] | None = None
    if doc_id:
        applied["doc_id"] = doc_id
        if asked_agencies:
            applied["agency_ignored"] = asked_agencies  # doc_id wins (2.2)
    elif asked_agencies:
        agencies = expand_agencies(asked_agencies)
        applied["agency"] = agencies
        if agencies != asked_agencies:
            applied["agency_expanded_from"] = asked_agencies
    doc_types, dropped_types = doc_types_named(asked_types, query)
    if doc_types:
        applied["doc_type"] = doc_types
    if dropped_types:
        applied["doc_type_dropped"] = dropped_types

    where = common_where(
        include_draft=include_draft, time_query=given, agencies=agencies, doc_id=doc_id
    )
    params = where_params(
        include_draft=include_draft, as_of=as_of, agencies=agencies, doc_id=doc_id
    )

    # code lookup channel (minimal, D-060): only with a document clue
    codes = extract_codes(query)
    clue_docs = [doc_id] if doc_id else (_title_docs(deps, query) if codes else [])
    code_rows = (
        _code_rows(deps, codes, clue_docs, where, params, t.get_int("search.code_max"))
        if codes and clue_docs
        else []
    )
    if code_rows:
        applied["codes"] = codes

    hits = deps.kb.retrieve(
        query,
        filters=kb_filters(
            as_of=as_of,
            include_draft=include_draft,
            time_query=given,
            agencies=agencies,
            doc_types=doc_types,
            doc_id=doc_id,
        ),
        k=t.get_int("search.kb_results"),
    )
    excerpt_chars = t.get_int("search.excerpt_chars")
    grouped = _group_hits(hits, excerpt_chars)
    rows = _revalidate(deps, list(grouped), where, params)
    stale = [cvid for cvid in grouped if cvid not in rows]
    if stale:
        _log.metrics({"kb_meta_stale_dropped": len(stale)}, dimensions={"tool": "search_clauses"})

    ranked: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in code_rows:
        cvid = str(row["clause_ver_id"])
        seen.add(cvid)
        ranked.append(_item(row, 1.0, [], excerpt_of(str(row.get("text") or ""), excerpt_chars)))
    kb_items = sorted(
        (
            _item(rows[cvid], g["score"], g["piece_nos"], g["excerpt"])
            for cvid, g in grouped.items()
            if cvid in rows and cvid not in seen
        ),
        key=lambda i: -float(i["score"]),
    )
    per_doc_max = None if (doc_id or asked_agencies) else t.get_int("search.per_doc_max")
    per_doc: dict[str, int] = {}
    for item in kb_items:
        if per_doc_max is not None and per_doc.get(item["doc_id"], 0) >= per_doc_max:
            continue
        per_doc[item["doc_id"]] = per_doc.get(item["doc_id"], 0) + 1
        ranked.append(item)
    ranked = ranked[:top_k]
    window = ranked[offset:]
    docs = [i["doc_id"] for i in ranked] + clue_docs
    return {
        "schema_version": TOOL_SCHEMA_VERSION,
        "as_of": as_of.isoformat(),
        "applied_filter": applied,
        "queries": [query],
        "items": window,
        "not_confirmed": not window,
        "truncated": False,
        "next_offset": None,
        "notices": notices_for(deps, docs, as_of),
    }


# --- get_clause --------------------------------------------------------------------------------

_DETAIL_COLUMNS = CLAUSE_COLUMNS + ", mc.text, mc.text_html"


def _detail(row: Mapping[str, Any]) -> dict[str, Any]:
    c = clause_out(row)
    c["text"] = str(row["text"])
    c["text_html"] = row.get("text_html")
    return c


def read_clause(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    """get_clause without the text window: the full record (ClauseStore and evidence use this)."""
    cvid = args.get("clause_ver_id") or None
    key = args.get("clause_key") or None
    if not cvid and not key:
        raise InvalidError("clause_key or clause_ver_id is required", hint="clause_ver_id")
    if cvid:
        rows = deps.sql.query(
            "SELECT " + _DETAIL_COLUMNS + "\nFROM meta.clause mc\n"
            "WHERE mc.clause_ver_id = :cvid AND mc.doc_status IN ('final', 'draft')",
            {"cvid": cvid},
        )
        if not rows:
            raise NotFoundError("no such clause_ver_id", hint=NOT_FOUND_HINT)
        return {
            "schema_version": TOOL_SCHEMA_VERSION,
            "found": True,
            "clause": _detail(rows[0]),
            "nearest_prior": None,
            "not_confirmed": False,
        }
    as_of, _ = as_of_arg(args.get("as_of"), deps.today())
    rows = deps.sql.query(
        "SELECT " + _DETAIL_COLUMNS + "\nFROM meta.clause mc\n"
        "WHERE mc.clause_key = :key AND mc.doc_status = 'final'\n"
        "  AND mc.valid_from <= :as_of AND mc.valid_to > :as_of\n"
        "ORDER BY mc.valid_from DESC, mc.version_id DESC\nLIMIT 1",
        {"key": key, "as_of": ymd_int(as_of)},
    )
    if rows:
        return {
            "schema_version": TOOL_SCHEMA_VERSION,
            "found": True,
            "clause": _detail(rows[0]),
            "nearest_prior": None,
            "not_confirmed": False,
        }
    prior = deps.sql.query(
        """SELECT mc.clause_ver_id, mc.version_id, mc.valid_from
FROM meta.clause mc
WHERE mc.clause_key = :key AND mc.doc_status = 'final' AND mc.valid_from <= :as_of
ORDER BY mc.valid_from DESC, mc.version_id DESC
LIMIT 1""",
        {"key": key, "as_of": ymd_int(as_of)},
    )
    if not prior:
        exists = deps.sql.query(
            "SELECT 1 AS one FROM meta.clause mc WHERE mc.clause_key = :key LIMIT 1", {"key": key}
        )
        if not exists:
            raise NotFoundError("no such clause_key", hint=NOT_FOUND_HINT)
    nearest = (
        {
            "clause_ver_id": str(prior[0]["clause_ver_id"]),
            "version_id": str(prior[0]["version_id"]),
            "valid_from": date_text(int(prior[0]["valid_from"])),
        }
        if prior
        else None
    )
    return {
        "schema_version": TOOL_SCHEMA_VERSION,
        "found": False,
        "clause": None,
        "nearest_prior": nearest,
        "not_confirmed": True,
    }


def get_clause(
    deps: ToolDeps, args: Mapping[str, Any], max_chars: int | None = None
) -> dict[str, Any]:
    """get_clause with the `offset` window over `text` (max_chars = text characters shown)."""
    offset = offset_arg(args.get("offset"))
    result = read_clause(deps, args)
    clause = result.get("clause")
    result["truncated"] = False
    result["next_offset"] = None
    if clause is None:
        return result
    text = clause["text"]
    limit = len(text) if max_chars is None else max_chars
    window = text[offset : offset + limit]
    clause["text"] = window
    if offset or offset + len(window) < len(text):
        clause["text_html"] = None  # a window of the text: html would not match it
    if offset + len(window) < len(text):
        result["truncated"] = True
        result["next_offset"] = offset + len(window)
    return result
