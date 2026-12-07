"""`search_clauses` and `get_clause` (05-contracts.md 8.2, 09-retrieval-agent.md 2 · 3.2).

One implementation for every entry point: the Runtime wraps these functions in P06
(`agent/tools_local.py`), Q13 adds the Lambda handler and FastMCP over the same functions.
Arguments arrive after `tools.spec.drop_unknown` + `check_args`; the functions check the limits
again (defence in depth) and raise RqaError, which the caller turns into an envelope.

search_clauses (2.1, [2nd phase] Q11): forced filter -> code lookup channel (`codes`, `match`)
-> KB HYBRID 30 for the query and `query_translated` -> group by clause_ver_id, RRF merge ->
meta.clause re-check -> rerank (`search.rerank.*`, one retry, KB order + `rerank_fallback` on
failure) -> per-document cap -> near-duplicate folding (`dup_members[]`) -> agency filter relaxing
(once) -> top_k -> notices. `run_search` returns the passes too (eval: r@5 before / after rerank).
The size cut (`max_items` / `max_chars`) is done by the caller that shows the result to the LLM.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from rqa_common.codes import dotted, extract_codes
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, NotFoundError, RqaError
from rqa_common.ids import split_clause_key, ymd_int
from rqa_common.logging import get_logger
from rqa_common.ports import Rerank
from tools.common import (
    CLAUSE_COLUMNS,
    SEARCH_SCHEMA_VERSION,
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
_HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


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
    """Code lookup channel (Q11 full form, D-060 · D-130): `meta.clause.codes` (GIN) holds the
    dotted code and its upper prefixes; rows the load has not filled yet are still found through
    `number`. A document clue is still needed (a bare `3.1` is in too many documents)."""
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
            + "\n  AND (mc.codes && :code_set::text[]"
            + "\n       OR mc.number = :code OR mc.number LIKE :code || '.%')"
            + "\nORDER BY mc.clause_key, mc.valid_from DESC\nLIMIT :code_limit",
            {
                **params,
                "code_docs": doc_ids,
                "code": code,
                "code_set": [dotted(code)],
                "code_limit": limit - len(out),
            },
        )
        out.extend(r for r in rows if r["clause_ver_id"] not in {o["clause_ver_id"] for o in out})
    return out


def _group_hits(hits: list[dict[str, Any]], excerpt_chars: int) -> dict[str, dict[str, Any]]:
    """clause_ver_id -> {score (best piece), piece_nos, excerpt (best piece), texts by piece_no,
    best_piece, lang, dup_group} in KB order. `texts` feed the rerank text (2.1 step 6)."""
    grouped: dict[str, dict[str, Any]] = {}
    for hit in hits:
        meta = hit.get("metadata") or {}
        cvid = meta.get("clause_ver_id")
        if not cvid:
            continue
        score = float(hit.get("score") or 0.0)
        piece = meta.get("piece_no")
        piece_no = piece if isinstance(piece, int) and not isinstance(piece, bool) else None
        text = str(hit.get("text") or "")
        entry = grouped.get(cvid)
        if entry is None:
            entry = {
                "score": score,
                "piece_nos": [],
                "text": text,
                "best_piece": piece_no,
                "texts": {},
                "lang": meta.get("language"),
                "dup_group": meta.get("dup_group"),
            }
            grouped[cvid] = entry
        elif score > entry["score"]:
            entry["score"] = score
            entry["text"] = text
            entry["best_piece"] = piece_no
        if piece_no is not None:
            entry["texts"].setdefault(piece_no, text)
            if piece_no not in entry["piece_nos"]:
                entry["piece_nos"].append(piece_no)
    for entry in grouped.values():
        entry["piece_nos"].sort()
        entry["excerpt"] = excerpt_of(entry["text"], excerpt_chars)
    return grouped


def _merge_groups(lists: list[dict[str, dict[str, Any]]], rrf_k: int) -> dict[str, dict[str, Any]]:
    """The groups of the original and the translated query as one map in RRF order (k =
    `search.rrf_k`; a tie keeps the original query first). Score, best piece and excerpt come from
    the best list; pieces and texts are the union (2.1 steps 3 · 5 · 6)."""
    if len(lists) == 1:
        return dict(sorted(lists[0].items(), key=lambda kv: -float(kv[1]["score"])))
    fused: dict[str, float] = {}
    first: dict[str, tuple[int, int]] = {}
    merged: dict[str, dict[str, Any]] = {}
    for li, groups in enumerate(lists):
        ordered = sorted(groups.items(), key=lambda kv: -float(kv[1]["score"]))
        for rank, (cvid, g) in enumerate(ordered, start=1):
            fused[cvid] = fused.get(cvid, 0.0) + 1.0 / (rrf_k + rank)
            first.setdefault(cvid, (li, rank))
            kept = merged.get(cvid)
            if kept is None:
                merged[cvid] = {**g, "piece_nos": list(g["piece_nos"]), "texts": dict(g["texts"])}
                continue
            for no in g["piece_nos"]:
                if no not in kept["piece_nos"]:
                    kept["piece_nos"].append(no)
            kept["piece_nos"].sort()
            for no, text in g["texts"].items():
                kept["texts"].setdefault(no, text)
            if float(g["score"]) > float(kept["score"]):
                for key in ("score", "text", "best_piece", "excerpt"):
                    kept[key] = g[key]
            kept["lang"] = kept.get("lang") or g.get("lang")
            kept["dup_group"] = kept.get("dup_group") or g.get("dup_group")
    order = sorted(fused, key=lambda c: (-fused[c], first[c]))
    return {c: merged[c] for c in order}


def rerank_text(group: Mapping[str, Any], limit: int) -> str:
    """Text one candidate is reranked on: the best piece and the adjacent retrieved pieces of the
    same clause in piece order, cut at `limit` characters (the header line stays first)."""
    best = group.get("best_piece")
    texts: Mapping[int, str] = group.get("texts") or {}
    if best is None or not texts:
        text = str(group.get("text") or "")
    else:
        nos = [n for n in sorted(texts) if abs(n - best) <= 1]
        text = "\n".join(texts[n] for n in nos)
    return text[:limit].strip()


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


@dataclass
class Ask:
    """The checked arguments of one search_clauses call."""

    query: str
    lang: str
    translated: str | None
    top_k: int
    offset: int
    as_of: date
    time_query: bool
    include_draft: bool
    doc_id: str | None
    asked_agencies: list[str]
    doc_types: list[str]


@dataclass
class Ranked:
    """One pass of steps 4-9 (before top_k): the items and what the trace needs."""

    items: list[dict[str, Any]]
    candidates: list[str]  # unique clauses after the re-check, before rerank (r@30 place)
    reranked: bool = False  # the rerank step ran (adapter present and enabled)
    fallback: bool = False  # it failed: KB order (rerank_fallback)
    rerank_scores: dict[str, float] = field(default_factory=dict)
    best_rerank: float | None = None
    clue_docs: list[str] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)


@dataclass
class SearchRun:
    """`search_clauses` result plus the trace of the rerank comparison (eval, Q11)."""

    result: dict[str, Any]
    before: Ranked
    relaxed: Ranked | None = None


def _rerank_queries(ask: Ask, mode: str) -> list[str]:
    """`search.rerank.query`: original · en (the English one of the two) · max (both)."""
    if mode == "original" or not ask.translated:
        return [ask.query]
    if mode == "en":
        return [ask.query if ask.lang == "en" else ask.translated]
    if mode == "max":
        return [ask.query, ask.translated]
    raise ConfigError("search.rerank.query must be original, en or max", hint=mode)


def _call_rerank(
    rerank: Rerank, query: str, cands: list[dict[str, Any]], retries: int
) -> list[dict[str, Any]]:
    """One Rerank with `retries` retries of a retryable error; the last error is raised."""
    attempt = 0
    while True:
        try:
            return rerank.top(query, cands, len(cands))
        except RqaError as e:
            if not e.retryable or attempt >= retries:
                raise
            attempt += 1


def _rerank(
    deps: ToolDeps, ask: Ask, items: list[dict[str, Any]], texts: dict[str, str], t: Any
) -> tuple[list[dict[str, Any]], bool, dict[str, float]]:
    """Step 8: (items in rerank order, fallback?, scores). On failure the KB order is kept."""
    assert deps.rerank is not None  # noqa: S101 - checked by the caller
    cands = [
        {
            "id": i["clause_ver_id"],
            "text": texts.get(i["clause_ver_id"]) or i["excerpt"] or i["clause_key"],
            "score": i["score"],
        }
        for i in items
    ]
    scores: dict[str, float] = {}
    queries = _rerank_queries(ask, str(t["search.rerank.query"]))  # a bad value is CONFIG_ERROR
    retries = t.get_int("search.rerank.retries")
    try:
        for query in queries:
            for r in _call_rerank(deps.rerank, query, cands, retries):
                cid = str(r["id"])
                scores[cid] = max(scores.get(cid, float("-inf")), float(r["score"]))
    except Exception as e:  # any failure: KB order + rerank_fallback (2.1 step 8)
        code = getattr(getattr(e, "code", None), "value", type(e).__name__)
        _log.event("rerank_fallback", level="WARN", error_code=str(code))
        return items, True, {}
    ranked = sorted(
        (i for i in items if i["clause_ver_id"] in scores),
        key=lambda i: -scores[i["clause_ver_id"]],
    )
    for item in ranked:
        item["score"] = round(scores[item["clause_ver_id"]], 6)
        item["score_source"] = "rerank"
    return ranked, False, scores


def _fold(
    items: list[dict[str, Any]], groups: Mapping[str, Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Step 9 near-duplicate folding (D-082 · D-131): two clauses fold when their documents have
    the same sidecar `dup_group` (same ICH code or title), the same language and the same clause
    path. The first (best) one stays and lists the others in `dup_members[]`."""
    reps: dict[tuple[str, str, tuple[str, ...]], dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    for item in items:
        g = groups.get(item["clause_ver_id"]) or {}
        key = None
        if g.get("dup_group") and g.get("lang"):
            key = (str(g["dup_group"]), str(g["lang"]), split_clause_key(item["clause_key"])[2])
        rep = reps.get(key) if key else None
        if rep is None:
            if key:
                reps[key] = item
            out.append(item)
            continue
        rep.setdefault("dup_members", []).append(
            {"clause_ver_id": item["clause_ver_id"], "agency": item["agency"]}
        )
    return out


def _ranked(deps: ToolDeps, ask: Ask, agencies: list[str] | None, t: Any) -> Ranked:
    """Steps 4-9 for one agency filter (None = no agency filter)."""
    assert deps.kb is not None  # noqa: S101 - checked by search_clauses
    doc_id = ask.doc_id
    where = common_where(
        include_draft=ask.include_draft, time_query=ask.time_query, agencies=agencies, doc_id=doc_id
    )
    params = where_params(
        include_draft=ask.include_draft, as_of=ask.as_of, agencies=agencies, doc_id=doc_id
    )
    # step 4: code lookup channel, still with a document clue (D-130)
    codes = extract_codes(ask.query)
    clue_docs = [doc_id] if doc_id else (_title_docs(deps, ask.query) if codes else [])
    code_rows = (
        _code_rows(deps, codes, clue_docs, where, params, t.get_int("search.code_max"))
        if codes and clue_docs
        else []
    )
    # steps 3 · 5 · 6: one Retrieve per query, grouped by clause, merged with RRF
    filters = kb_filters(
        as_of=ask.as_of,
        include_draft=ask.include_draft,
        time_query=ask.time_query,
        agencies=agencies,
        doc_types=ask.doc_types,
        doc_id=doc_id,
    )
    excerpt_chars = t.get_int("search.excerpt_chars")
    queries = [ask.query] + ([ask.translated] if ask.translated else [])
    lists = [
        _group_hits(
            deps.kb.retrieve(q, filters=filters, k=t.get_int("search.kb_results")), excerpt_chars
        )
        for q in queries
    ]
    grouped = _merge_groups(lists, t.get_int("search.rrf_k"))
    # step 7: meta.clause re-check
    rows = _revalidate(deps, list(grouped), where, params)
    stale = [cvid for cvid in grouped if cvid not in rows]
    if stale:
        _log.metrics({"kb_meta_stale_dropped": len(stale)}, dimensions={"tool": "search_clauses"})
    code_items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in code_rows:
        cvid = str(row["clause_ver_id"])
        seen.add(cvid)
        item = _item(row, 1.0, [], excerpt_of(str(row.get("text") or ""), excerpt_chars))
        item["match"] = "code"
        code_items.append(item)
    kb_items = [
        _item(rows[cvid], g["score"], g["piece_nos"], g["excerpt"])
        for cvid, g in grouped.items()
        if cvid in rows and cvid not in seen
    ]
    out = Ranked(
        items=[],
        candidates=[i["clause_ver_id"] for i in kb_items],
        clue_docs=clue_docs,
        codes=codes if code_rows else [],
    )
    # step 8: rerank (only unique clauses; code matches stay first and are not reranked)
    if deps.rerank is not None and bool(t["search.rerank.enabled"]) and kb_items:
        doc_chars = t.get_int("search.rerank.doc_chars")
        texts = {cvid: rerank_text(grouped[cvid], doc_chars) for cvid in out.candidates}
        kb_items, out.fallback, out.rerank_scores = _rerank(deps, ask, kb_items, texts, t)
        out.reranked = True
        _log.metrics(
            {"rerank_calls": 1, "rerank_fallback": int(out.fallback)},
            dimensions={"tool": "search_clauses"},
        )
        if not out.fallback and kb_items:
            out.best_rerank = float(kb_items[0]["score"])
    # step 9: per-document cap after rerank, then folding (both off with doc_id or filter.agency)
    narrowed = bool(doc_id or ask.asked_agencies)
    per_doc_max = None if narrowed else t.get_int("search.per_doc_max")
    per_doc: dict[str, int] = {}
    capped: list[dict[str, Any]] = []
    for item in kb_items:
        if per_doc_max is not None and per_doc.get(item["doc_id"], 0) >= per_doc_max:
            continue
        per_doc[item["doc_id"]] = per_doc.get(item["doc_id"], 0) + 1
        capped.append(item)
    if not narrowed:
        capped = _fold(capped, grouped)
    out.items = code_items + capped
    return out


def _needs_relaxing(ask: Ask, first: Ranked, tau: float) -> bool:
    """Step 10: an agency filter gave fewer than top_k items, or its best rerank score is under
    tau (only for real rerank scores: no tau check for `kb` or `rerank_fallback`, D-062)."""
    if len(first.items) < ask.top_k:
        return True
    return first.best_rerank is not None and first.best_rerank < tau


def _ask(deps: ToolDeps, args: Mapping[str, Any]) -> Ask:
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        raise InvalidError("query is required", hint="query")
    if (args.get("kb") or MAIN_KB) != MAIN_KB:
        raise InvalidError("kb must be main until R07", hint="kb: main")
    translated = args.get("query_translated")
    if translated is not None and not isinstance(translated, str):
        raise InvalidError("query_translated must be a string", hint="query_translated")
    translated = (translated or "").strip() or None
    if translated == query.strip():
        translated = None
    as_of, given = as_of_arg(args.get("as_of"), deps.today())
    filt = args.get("filter") or {}
    doc_types, _ = doc_types_named([str(d) for d in filt.get("doc_type") or []], query)
    return Ask(
        query=query,
        lang=str(args.get("lang") or ("ko" if _HANGUL_RE.search(query) else "en")),
        translated=translated,
        top_k=_top_k(args.get("top_k")),
        offset=offset_arg(args.get("offset")),
        as_of=as_of,
        time_query=given,
        include_draft=bool(args.get("include_draft", False)),
        doc_id=args.get("doc_id") or None,
        asked_agencies=[str(a) for a in filt.get("agency") or []],
        doc_types=doc_types,
    )


def run_search(deps: ToolDeps, args: Mapping[str, Any]) -> SearchRun:
    """search_clauses with its trace (`before` / `relaxed` passes) for the eval comparison."""
    t = thresholds()
    ask = _ask(deps, args)
    if deps.kb is None:
        raise ConfigError("search_clauses needs a VectorSearch adapter", hint="RQA_KB_ID")
    asked_types = [str(d) for d in (args.get("filter") or {}).get("doc_type") or []]
    applied: dict[str, Any] = {
        "as_of": ask.as_of.isoformat(),
        "doc_status": statuses(ask.include_draft),
        "time_query": ask.time_query,
        "revalidated": True,
    }
    agencies: list[str] | None = None
    if ask.doc_id:
        applied["doc_id"] = ask.doc_id
        if ask.asked_agencies:
            applied["agency_ignored"] = ask.asked_agencies  # doc_id wins (2.2)
    elif ask.asked_agencies:
        agencies = expand_agencies(ask.asked_agencies)
        applied["agency"] = agencies
        if agencies != ask.asked_agencies:
            applied["agency_expanded_from"] = ask.asked_agencies
    if ask.doc_types:
        applied["doc_type"] = ask.doc_types
    dropped = [d for d in asked_types if d not in ask.doc_types]
    if dropped:
        applied["doc_type_dropped"] = dropped

    first = _ranked(deps, ask, agencies, t)
    chosen, relaxed = first, None
    if agencies and _needs_relaxing(ask, first, t.get_float("search.tau.rerank")):
        relaxed = _ranked(deps, ask, None, t)  # step 10: once, outside the re-search budget
        chosen = relaxed
        applied["agency_relaxed"] = True
    if chosen.codes:
        applied["codes"] = chosen.codes
    ranked = chosen.items[: ask.top_k]
    window = ranked[ask.offset :]
    docs = [i["doc_id"] for i in ranked] + chosen.clue_docs
    result = {
        "schema_version": SEARCH_SCHEMA_VERSION,
        "as_of": ask.as_of.isoformat(),
        "applied_filter": applied,
        "queries": [ask.query] + ([ask.translated] if ask.translated else []),
        "items": window,
        "not_confirmed": not window,
        "truncated": False,
        "next_offset": None,
        "rerank_fallback": chosen.fallback,
        "notices": notices_for(deps, docs, ask.as_of),
    }
    return SearchRun(result=result, before=first, relaxed=relaxed)


def search_clauses(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    return run_search(deps, args).result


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
