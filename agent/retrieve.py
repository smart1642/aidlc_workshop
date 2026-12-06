"""Shared search function (09-retrieval-agent.md 2.1, GR-18 · GR-35, D-062 · D-102).

`retrieve_for_plan(plan, trace, ...)` calls `search_clauses` once per sub-question with the
router's query and, since Q11, the plan's other-language query as `query_translated`: the tool
retrieves both and merges them with RRF itself (k = `search.rrf_k`; a tie keeps the original
language first). Sub-question lists are merged with RRF here. The router wrapper
(`bilingual_search`), the re-search of Q12 and the eval script of P08 (`top_k = 5`) use it.
`trace` gets the queries, the merged unique clauses and the rerank outcome (`rerank_fallback`,
`score_source`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from agent.sanitize import answer_lang
from tools import spec as tool_spec

CallTool = Callable[[str, Mapping[str, Any]], dict[str, Any]]


def merge_rrf(lists: Sequence[Sequence[Mapping[str, Any]]], k: int) -> list[dict[str, Any]]:
    """RRF over item lists (the first list is the original language and wins ties)."""
    fused: dict[str, float] = {}
    first_rank: dict[str, tuple[int, int]] = {}
    best: dict[str, dict[str, Any]] = {}
    for li, items in enumerate(lists):
        for rank, item in enumerate(items, start=1):
            cvid = str(item["clause_ver_id"])
            fused[cvid] = fused.get(cvid, 0.0) + 1.0 / (k + rank)
            first_rank.setdefault(cvid, (li, rank))
            kept = best.get(cvid)
            if kept is None or float(item.get("score") or 0) > float(kept.get("score") or 0):
                best[cvid] = {**item}
    order = sorted(fused, key=lambda c: (-fused[c], first_rank[c]))
    return [best[c] for c in order]


def _queries(args: Mapping[str, Any], plan: Mapping[str, Any] | None) -> list[tuple[str, str]]:
    """(lang, query) pairs: the router's query first, then the plan's other-language query."""
    query = str(args.get("query") or "")
    lang = str(args.get("lang") or answer_lang(query))
    pairs = [(lang, query)]
    queries = (plan or {}).get("queries") or {}
    other = "en" if lang == "ko" else "ko"
    translated = str(queries.get(other) or "").strip()
    if translated and translated != query:
        pairs.append((other, translated))
    return pairs


def bilingual_search(
    call: CallTool,
    args: Mapping[str, Any],
    plan: Mapping[str, Any] | None,
    trace: dict[str, Any] | None = None,
    *,
    cut: bool = True,
) -> dict[str, Any]:
    """One `search_clauses` as the router sees it: the plan's other-language query goes in as
    `query_translated` (the router only passes it on, D-102) and the tool searches both.

    `call` must return uncut results (code path); with `cut` the list is cut to the LLM limits
    (`max_items` / `max_chars`) afterwards. An error envelope is returned unchanged.
    """
    pairs = _queries(args, plan)
    lang, query = pairs[0]
    call_args: dict[str, Any] = {**args, "query": query, "lang": lang, "offset": 0}
    call_args.pop("query_translated", None)
    if len(pairs) > 1:
        call_args["query_translated"] = pairs[1][1]
    env = call("search_clauses", call_args)
    result = env.get("result") or {}
    if trace is not None:
        for q_lang, q in pairs:
            trace.setdefault("queries", []).append(
                {"lang": q_lang, "query": q, "status": env["status"]}
            )
    if env["status"] != "ok":
        return env
    items = list(result.get("items") or [])
    top_k = int(args.get("top_k") or 5)
    offset = int(args.get("offset") or 0)
    ranked = items[:top_k]
    out = {
        **result,
        "items": ranked[offset:],
        "not_confirmed": not ranked[offset:],
        "truncated": False,
        "next_offset": None,
    }
    if cut:
        out = tool_spec.truncate("search_clauses", out, "items", offset)
    if trace is not None:
        trace["merged"] = [i["clause_ver_id"] for i in ranked]
        trace["rerank_fallback"] = bool(result.get("rerank_fallback"))
        trace["score_source"] = sorted({str(i.get("score_source") or "kb") for i in ranked})
        if (result.get("applied_filter") or {}).get("agency_relaxed"):
            trace["agency_relaxed"] = True
    return {**env, "result": out}


def retrieve_for_plan(
    plan: Mapping[str, Any],
    trace: dict[str, Any],
    *,
    call: CallTool,
    rrf_k: int,
    as_of: str | None = None,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Candidates for the whole plan: one bilingual search per sub-question (or the plan)."""
    filters = plan.get("filters") or {}
    subs = plan.get("sub_questions") or [{"text": ""}]
    queries = plan.get("queries") or {}
    base: dict[str, Any] = {"top_k": top_k, "include_draft": bool(filters.get("include_draft"))}
    if as_of:
        base["as_of"] = as_of
    if filters.get("agency"):
        base["filter"] = {"agency": list(filters["agency"])}
    lists: list[list[dict[str, Any]]] = []
    for sub in subs:
        query = str(queries.get("ko") or sub.get("text") or "")
        args = {**base, "query": query, "lang": answer_lang(query)}
        if sub.get("agency"):
            args["filter"] = {"agency": [sub["agency"]]}
        sub_trace = trace.setdefault("subs", {}).setdefault(str(sub.get("text") or ""), {})
        env = bilingual_search(call, args, plan, sub_trace, cut=False)
        if env["status"] == "ok":
            lists.append(env["result"]["items"])
    return merge_rrf(lists, rrf_k)
