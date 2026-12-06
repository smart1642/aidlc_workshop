"""Graph SQL built by code, named parameters only (08-graph.md 6 · 8.2, KG-06, D-080 · D-081).

The model never writes SQL: every statement here is a fixed string plus named parameters. Labels
and modes are checked against kg/ids.py and the TBox before they reach a string; values (node
IDs, dates, edge lists) always travel as parameters.

- `common_where(alias, as_of, mode, strict)`: the node condition of every graph / meta SQL.
  `in_source` is in every mode of a graph node and no argument turns it off. Modes (08 8.2):
  `at` (window holds `as_of`) · `upto` (started by `as_of`) · `status` (final + in_source) ·
  `anchor` (in_source only). `strict` = the request gave `as_of`: `at` / `upto` also need
  window_state closed / open and a known start (no collection-date version, 08 10.1).
- `edge_where(alias)`: `in_source AND NOT draft` — draft edges never come back (D-081).
- Edge `asOf` (08 2.2) picks the mode of the far node of each step: `at` when the edge hangs its
  window on that side, `status` otherwise. A REFERENCES step to the old side is resolved again
  through `props.dst_clause_key` to the version valid on `as_of`, else the stored `dst` (D-080).
- `neighbors_sql` · `path_sql` · `revision_chain_sql` · `find_anchor_sql` return (sql, params).
The tools (Q13) run them with `rqa_readonly`. `noqa: S608`: the strings join fixed fragments and
checked aliases only; every value is a parameter. Python 3.9 syntax.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Optional

from kg import ids as kid
from kg import tbox as T
from rqa_common.errors import InvalidError

MODES = ("at", "upto", "status", "anchor")
DIRECTIONS = ("out", "in", "both")
MAX_NEIGHBOR_DEPTH = 2
ALIAS_RE = re.compile(r"^[a-z][a-z0-9_]{0,15}$")
PARAM_RE = re.compile(r"^:[a-z][a-z0-9_]*$")
TIME_WINDOWS = ("closed", "open")
SENTINEL_START = 10000101  # VALID_FROM_UNKNOWN (D-043): a collection-date start


def _alias(alias: str) -> str:
    if not ALIAS_RE.match(alias):
        raise InvalidError("bad SQL alias: " + repr(alias))
    return alias


def common_where(
    alias: str, as_of: str, mode: str, strict: bool = False, table: str = "node"
) -> str:
    """The node condition of one alias. `as_of` is the parameter name (`:as_of`); `table` is
    `node` (kg.node: in_source column, window_state in props) or `meta` (meta.clause: no
    in_source, window_state column)."""
    a = _alias(alias)
    if mode not in MODES:
        raise InvalidError("unknown common_where mode: " + repr(mode))
    if not PARAM_RE.match(as_of):
        raise InvalidError("as_of must be a parameter name like :as_of")
    if table not in ("node", "meta"):
        raise InvalidError("table must be node or meta")
    live = a + ".in_source" if table == "node" else a + ".doc_status <> 'invalid'"
    if mode == "anchor":
        return "(" + live + ")"
    parts = [a + ".doc_status = 'final'", live]
    if mode in ("at", "upto"):
        parts.append(a + ".valid_from <= " + as_of)
    if mode == "at":
        parts.append(a + ".valid_to > " + as_of)
    if strict and mode in ("at", "upto"):
        state = a + ".window_state" if table == "meta" else "(" + a + ".props->>'window_state')"
        windows = ", ".join("'" + w + "'" for w in TIME_WINDOWS)
        if table == "meta":
            parts.append(state + " IN (" + windows + ")")
        else:  # timeless nodes have no window_state and pass
            parts.append("(" + state + " IS NULL OR " + state + " IN (" + windows + "))")
        parts.append(a + ".valid_from <> " + str(SENTINEL_START))
    return "(" + " AND ".join(parts) + ")"


def edge_where(alias: str) -> str:
    a = _alias(alias)
    return "(" + a + ".in_source AND NOT " + a + ".draft)"


def far_mode(t: T.TBox, label: str, direction: str) -> str:
    """`at` when the edge's asOf hangs the window on the far side of this step, else `status`."""
    as_of = t.edge(label)["asOf"]
    side = "dst" if direction == "out" else "src"
    return "at" if as_of in ("both", side) else "status"


def _resolved_dst(e: str, strict: bool) -> str:
    """REFERENCES: the cited key's version valid on as_of, else the stored dst (D-080)."""
    cond = common_where("rm", ":as_of", "at", strict, table="meta")
    return (
        "COALESCE((SELECT 'Clause:' || rm.clause_ver_id FROM meta.clause rm"  # noqa: S608
        " WHERE rm.clause_key = "
        + e
        + ".props->>'dst_clause_key' AND "
        + cond
        + " ORDER BY rm.valid_from DESC, rm.version_id DESC LIMIT 1), "
        + e
        + ".dst)"
    )


def _check_labels(t: T.TBox, labels: Sequence[str]) -> list[str]:
    out = []
    for label in labels:
        t.edge(label)  # InvalidError when unknown
        out.append(label)
    if not out:
        raise InvalidError("rel_types must name at least one edge", hint="rel_types")
    return out


def neighbors_sql(
    t: T.TBox,
    node_id: str,
    rel_types: Optional[Sequence[str]],
    direction: str,
    depth: int,
    as_of: int,
    strict: bool = False,
) -> tuple[str, dict[str, Any]]:
    """Edges within `depth` (<= 2) steps of `node_id`, one row per (label, src, dst) — the most
    confident — ordered by confidence then edge id, at most `neighborsMaxEdges` rows."""
    kid.label_of(node_id)
    if direction not in DIRECTIONS:
        raise InvalidError("direction must be out, in or both", hint="direction")
    if isinstance(depth, bool) or not isinstance(depth, int) or not 1 <= depth <= 2:
        raise InvalidError("depth must be 1 or 2", hint="depth")
    labels = _check_labels(t, rel_types if rel_types else list(t.edges))
    groups: dict[str, list[str]] = {"at_out": [], "status_out": [], "at_in": [], "status_in": []}
    for label in labels:
        for d in ("out", "in"):
            groups[far_mode(t, label, d) + "_" + d].append(label)
    out_far = (
        "CASE WHEN e.label = 'REFERENCES' THEN " + _resolved_dst("e", strict) + " ELSE e.dst END"
    )
    if direction == "out":
        on, dir_expr, far = "e.src = w.id", "'out'", out_far
    elif direction == "in":
        on, dir_expr, far = "e.dst = w.id", "'in'", "e.src"
    else:  # one reference to `walk` only (PostgreSQL recursive CTE rule)
        on = "(e.src = w.id OR e.dst = w.id)"
        dir_expr = "CASE WHEN e.src = w.id THEN 'out' ELSE 'in' END"
        far = "CASE WHEN e.src = w.id THEN " + out_far + " ELSE e.src END"
    modes = " OR ".join(
        "(" + dir_expr + " = '" + d + "' AND e.label = ANY(CAST(:" + m + "_" + d + " AS text[]))"
        " AND " + common_where("n", ":as_of", m, strict) + ")"
        for m in ("at", "status")
        for d in ("out", "in")
    )
    sql = (
        "WITH RECURSIVE walk(id, depth, path, edge_id, label, src, dst, confidence, evidence,"  # noqa: S608
        " dir) AS ("
        " SELECT s.id, 0, ARRAY[s.id], CAST(NULL AS text), CAST(NULL AS text),"
        " CAST(NULL AS text), CAST(NULL AS text), CAST(NULL AS real), CAST(NULL AS text),"
        " CAST(NULL AS text)"
        " FROM kg.node s WHERE s.id = :node_id AND "
        + common_where("s", ":as_of", "anchor")
        + " UNION ALL"
        " SELECT n.id, w.depth + 1, w.path || n.id, e.id, e.label, e.src, e.dst, e.confidence,"
        " e.evidence, "
        + dir_expr
        + " FROM walk w JOIN kg.edge e ON "
        + on
        + " JOIN kg.node n ON n.id = "
        + far
        + " WHERE w.depth < :depth AND e.label = ANY(CAST(:labels AS text[])) AND "
        + edge_where("e")
        + " AND NOT n.id = ANY(w.path) AND ("
        + modes
        + ")"
        ")"
        " SELECT * FROM ("
        " SELECT DISTINCT ON (w.label, w.src, w.dst) w.edge_id, w.label, w.src, w.dst,"
        " w.confidence, w.evidence, w.dir, w.depth, w.id AS node_id, n.label AS node_label,"
        " n.props AS node_props, n.valid_from, n.valid_to, n.doc_status"
        " FROM walk w JOIN kg.node n ON n.id = w.id WHERE w.depth > 0"
        " ORDER BY w.label, w.src, w.dst, w.confidence DESC, w.edge_id"
        ") folded ORDER BY confidence DESC, edge_id LIMIT :max_edges"
    )
    params: dict[str, Any] = {
        "node_id": node_id,
        "labels": labels,
        "depth": depth,
        "as_of": int(as_of),
        "max_edges": int(t.defaults["neighborsMaxEdges"]),
    }
    params.update(groups)
    return sql, params


def cap_nodes(
    rows: Sequence[Mapping[str, Any]], max_nodes: int
) -> tuple[list[dict[str, Any]], bool]:
    """Keep rows (already in confidence order) until `max_nodes` distinct far nodes; truncated?"""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    truncated = False
    for r in rows:
        node = str(r["node_id"])
        if node not in seen and len(seen) >= max_nodes:
            truncated = True
            continue
        seen.add(node)
        out.append(dict(r))
    return out, truncated


def path_sql(
    t: T.TBox, route: Sequence[T.Step], anchor_id: str, as_of: int, strict: bool = False
) -> tuple[str, dict[str, Any]]:
    """A JOIN chain along one `tbox.routes` path from the anchor (anchor mode), each step with
    `edge_where` and the far node in the mode of the edge's asOf."""
    kid.label_of(anchor_id)
    if not route or len(route) > int(t.defaults["hopLimit"]):
        raise InvalidError("route must have 1..hopLimit steps", hint="to_label")
    selects = ["n0.id AS n0"]
    joins = []
    params: dict[str, Any] = {"anchor_id": anchor_id, "as_of": int(as_of)}
    for i, (label, direction, arrive) in enumerate(route, start=1):
        t.edge(label)
        t.node(arrive)
        if direction not in ("out", "in"):
            raise InvalidError("route step direction must be out or in")
        e, n, prev = "e" + str(i), "n" + str(i), "n" + str(i - 1)
        near, far_col = ("src", "dst") if direction == "out" else ("dst", "src")
        far = e + "." + far_col
        if label == kid.REFERENCES and direction == "out":
            far = _resolved_dst(e, strict)
        params["l" + str(i)] = label
        params["a" + str(i)] = arrive
        joins.append(
            " JOIN kg.edge "
            + e
            + " ON "
            + e
            + "."
            + near
            + " = "
            + prev
            + ".id AND "
            + e
            + ".label = :l"
            + str(i)
            + " AND "
            + edge_where(e)
            + " JOIN kg.node "
            + n
            + " ON "
            + n
            + ".id = "
            + far
            + " AND "
            + n
            + ".label = :a"
            + str(i)
            + " AND "
            + common_where(n, ":as_of", far_mode(t, label, direction), strict)
        )
        selects += [
            e + ".id AS e" + str(i),
            e + ".confidence AS c" + str(i),
            n + ".id AS n" + str(i),
        ]
    last = len(route)
    sql = (
        "SELECT "  # noqa: S608
        + ", ".join(selects)
        + " FROM kg.node n0"
        + "".join(joins)
        + " WHERE n0.id = :anchor_id AND "
        + common_where("n0", ":as_of", "anchor")
        + " ORDER BY n"
        + str(last)
        + ".id LIMIT :max_rows"
    )
    params["max_rows"] = int(t.defaults["neighborsMaxEdges"])
    return sql, params


# The 08-graph.md 6 SQL (KG-04 -> KG-06): the start is found in meta.clause (clause_key_idx),
# the chain follows in_source, non-draft SUPERSEDES to final, in_source Clause nodes.
REVISION_CHAIN_SQL = (
    """WITH RECURSIVE start AS (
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
  JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND """  # noqa: S608
    + edge_where("e")
    + """
  JOIN kg.node d ON d.id = e.dst AND d.label = 'Clause' AND """
    + common_where("d", ":as_of", "status")
    + """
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
JOIN kg.node n ON n.id = c.id AND """
    + common_where("n", ":as_of", "status")
    + """
JOIN meta.clause mc ON mc.clause_ver_id = n.props->>'clause_ver_id'
LEFT JOIN kg.edge e ON e.src = c.id AND e.label = 'SUPERSEDES' AND """
    + edge_where("e")
    + """
ORDER BY c.depth DESC"""
)


def revision_chain_sql(
    clause_key: str, as_of: int, strict: bool, max_depth: int
) -> tuple[str, dict[str, Any]]:
    """6절 SQL + its parameters; `max_depth` = kg_schema.yaml defaults.revisionMaxDepth."""
    if not isinstance(clause_key, str) or not clause_key.strip():
        raise InvalidError("clause_key is required", hint="clause_key")
    return REVISION_CHAIN_SQL, {
        "clause_key": clause_key,
        "as_of": int(as_of),
        "strict": bool(strict),
        "max_depth": int(max_depth),
    }


def find_anchor_sql(
    terms: Sequence[Mapping[str, Any]],
    label: Optional[str] = None,
    node_ids: Sequence[str] = (),
    limit: int = 20,
) -> tuple[str, dict[str, Any]]:
    """Anchor candidates: node IDs (from `tbox.match_terms`) or `props @>` matches (GIN), mode
    `anchor`, returning doc_status and valid_to so the tool can say "repealed / not current"."""
    if not terms and not node_ids:
        raise InvalidError("find_anchor needs terms or node ids", hint="text")
    conds = []
    params: dict[str, Any] = {"limit": int(limit)}
    if node_ids:
        for nid in node_ids:
            kid.label_of(nid)
        conds.append("n.id = ANY(CAST(:node_ids AS text[]))")
        params["node_ids"] = list(node_ids)
    for i, term in enumerate(terms):
        if not isinstance(term, Mapping) or not term:
            raise InvalidError("each term is a non-empty props object", hint="text")
        conds.append("n.props @> CAST(:t" + str(i) + " AS jsonb)")
        params["t" + str(i)] = json.dumps(dict(term), ensure_ascii=False, sort_keys=True)
    where = "(" + " OR ".join(conds) + ") AND " + common_where("n", ":as_of", "anchor")
    if label is not None:
        if label not in kid.ALL_NODE_LABELS:
            raise InvalidError("unknown label: " + repr(label), hint="label")
        where += " AND n.label = :label"
        params["label"] = label
    sql = (
        "SELECT n.id, n.label, n.props, n.doc_status, n.valid_from, n.valid_to FROM kg.node n"  # noqa: S608
        " WHERE " + where + " ORDER BY n.label, n.id LIMIT :limit"
    )
    return sql, params
