"""Invariants of one document's load lists (07-parse-ingest-kb.md 9 · 10, 08-graph.md 10.3).

Pure functions on the lists step 4 built; a document with any problem is not loaded. P08's
eval/invariants.py reuses them on the loaded rows.

- windows: ① final version windows do not overlap ② at most one current final version (exactly
  one unless the document is repealed or only has drafts) ③ per clause_key, the non-empty clause
  windows of a run of versions that keep the key neither overlap nor leave a hole ④ the
  collection date is never a start (`collection` versions start at the sentinel).
- chain: per Clause node at most one outgoing SUPERSEDES, no self loop, no cycle, and the new end
  is not older than the old end.
- sets (minimum form): per version, clauses.json keys = meta.clause rows = Clause nodes = curated
  clause_ver_ids (deleted articles only leave curated).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Optional

from glue import windows as W
from glue.model import Plan, VersionDoc
from kg import ids as kid


def window_problems(plan: Plan) -> list[str]:
    problems = []
    finals = plan.finals()
    wins = [plan.vwin[v.version_id] for v in finals]
    for prev, nxt in zip(wins, wins[1:]):
        if prev.valid_to > nxt.order_from:
            problems.append("version windows overlap: " + prev.version_id + " " + nxt.version_id)
    current = [w for w in wins if w.valid_to == W.VALID_TO_OPEN]
    expected = 0 if not finals or plan.repealed_date() else 1
    if len(current) != expected:
        problems.append("current final versions: " + str(len(current)) + " != " + str(expected))
    for v in finals:
        w = plan.vwin[v.version_id]
        if v.version_basis == "collection" and w.valid_from != W.VALID_FROM_UNKNOWN:
            problems.append("collection date used as a start: " + v.version_id)
    keys = {str(c["clause_key"]) for v in finals for c in v.clauses}
    for key in sorted(keys):
        run: list[W.ClauseWindow] = []
        slots: list[Optional[VersionDoc]] = [*finals, None]  # None closes the last run
        for cand in slots:
            hit = None
            if cand is not None:
                hit = next((c for c in cand.clauses if c["clause_key"] == key), None)
            if hit is None:
                problems.extend(_run_problems(key, run))
                run = []
                continue
            cw = plan.clause_window(hit)
            if not cw.empty:
                run.append(cw)
    return problems


def _run_problems(key: str, run: Sequence[W.ClauseWindow]) -> list[str]:
    out = []
    ordered = sorted(run, key=lambda w: w.order_from)
    for prev, nxt in zip(ordered, ordered[1:]):
        if prev.valid_to > nxt.order_from:
            out.append("clause windows overlap: " + key)
        elif prev.valid_to < nxt.order_from:
            out.append("clause windows leave a hole: " + key)
    return out


def chain_problems(plan: Plan, edges: Iterable[Mapping[str, Any]]) -> list[str]:
    problems = []
    nxt: dict[str, str] = {}
    for e in edges:
        if e["label"] != kid.SUPERSEDES:
            continue
        if e["src"] == e["dst"]:
            problems.append("SUPERSEDES self loop " + str(e["src"]))
        if e["src"] in nxt:
            problems.append("more than one SUPERSEDES from " + str(e["src"]))
        nxt[str(e["src"])] = str(e["dst"])
        props = e["props"]
        new_w, old_w = plan.vwin[props["to_ver"]], plan.vwin[props["from_ver"]]
        if new_w.order_from < old_w.order_from:
            problems.append("SUPERSEDES points to a newer version from " + str(e["src"]))
    for start in nxt:
        seen = {start}
        cur = nxt.get(start)
        while cur is not None:
            if cur in seen:
                problems.append("SUPERSEDES cycle through " + start)
                break
            seen.add(cur)
            cur = nxt.get(cur)
    return problems


def set_problems(
    plan: Plan,
    meta_rows: Iterable[Mapping[str, Any]],
    nodes: Iterable[Mapping[str, Any]],
    curated_ids: Iterable[str],
) -> list[str]:
    """clauses.json keys = meta.clause = Clause nodes = curated (minus deleted), per version."""
    meta = {str(r["clause_ver_id"]) for r in meta_rows}
    graph = {str(n["props"]["clause_ver_id"]) for n in nodes if n["label"] == kid.CLAUSE}
    curated = set(curated_ids)
    problems = []
    for v in plan.versions:
        keys = {str(c["clause_ver_id"]) for c in v.clauses}
        live = {str(c["clause_ver_id"]) for c in v.clauses if not c.get("is_deleted")}
        own = {k for k in meta | graph | curated if k.endswith("@" + v.version_id)}
        if keys != {k for k in meta if k in own}:
            problems.append("meta.clause rows differ from clauses.json: " + v.version_id)
        if keys != {k for k in graph if k in own}:
            problems.append("Clause nodes differ from clauses.json: " + v.version_id)
        if live != {k for k in curated if k in own}:
            problems.append("curated files differ from clauses.json: " + v.version_id)
    return problems


def all_problems(
    plan: Plan,
    meta_rows: Sequence[Mapping[str, Any]],
    nodes: Sequence[Mapping[str, Any]],
    edges: Sequence[Mapping[str, Any]],
    curated_ids: Iterable[str],
) -> list[str]:
    return (
        window_problems(plan)
        + chain_problems(plan, edges)
        + set_problems(plan, meta_rows, nodes, curated_ids)
    )
