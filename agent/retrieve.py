"""Shared search function (09-retrieval-agent.md 2.1, GR-18 · GR-35, D-062 · D-102).

`retrieve_for_plan(plan, trace, ...)` calls `search_clauses` with the ko and en queries of the
QueryPlan and merges the two lists by clause_ver_id with RRF (k = `search.rrf_k`). On a tie the
query in the original language ranks first; the shown `score` is the larger of the two. The router
wrapper (`bilingual_search`), the re-search of Q12 and the eval script of P08 (`top_k = 5`) use
it. `trace` gets the per-query lists and the merged unique clauses.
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
    rrf_k: int,
    trace: dict[str, Any] | None = None,
    *,
    cut: bool = True,
) -> dict[str, Any]:
    """One `search_clauses` as the router sees it: up to two calls merged into one envelope.

    `call` must return uncut results (code path); with `cut` the merged list is cut to the
    LLM limits (`max_items` / `max_chars`) afterwards.

    The first call's envelope is returned unchanged when it failed; a failing translated call
    is noted in `trace` and the original result is used alone.
    """
    pairs = _queries(args, plan)
    envelopes: list[dict[str, Any]] = []
    for lang, query in pairs:
        env = call("search_clauses", {**args, "query": query, "lang": lang, "offset": 0})
        envelopes.append(env)
        if trace is not None:
            trace.setdefault("queries", []).append(
                {
                    "lang": lang,
                    "query": query,
                    "status": env["status"],
                    "ids": [i["clause_ver_id"] for i in (env.get("result") or {}).get("items", [])],
                }
            )
    first = envelopes[0]
    if first["status"] != "ok":
        return first
    ok = [e["result"] for e in envelopes if e["status"] == "ok"]
    merged = merge_rrf([r["items"] for r in ok], rrf_k)
    top_k = int(args.get("top_k") or 5)
    offset = int(args.get("offset") or 0)
    ranked = merged[:top_k]
    notices: list[dict[str, Any]] = []
    for r in ok:
        for n in r.get("notices") or []:
            if n not in notices:
                notices.append(n)
    result = {
        **ok[0],
        "queries": [q for _, q in pairs],
        "items": ranked[offset:],
        "not_confirmed": not ranked[offset:],
        "notices": notices,
        "truncated": False,
        "next_offset": None,
    }
    if cut:
        result = tool_spec.truncate("search_clauses", result, "items", offset)
    if trace is not None:
        trace["merged"] = [i["clause_ver_id"] for i in ranked]
    return {**first, "result": result}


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
        env = bilingual_search(call, args, plan, rrf_k, sub_trace, cut=False)
        if env["status"] == "ok":
            lists.append(env["result"]["items"])
    return merge_rrf(lists, rrf_k)
