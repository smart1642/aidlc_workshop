"""`describe_graph` · `find_anchor` · `graph_neighbors` · `traverse` (05-contracts.md 8.3,
08-graph.md 8 · 12, 09-retrieval-agent.md 3.4, Q13 AG-09). Lambda `rqa-tools-graph`.

Everything comes from the Q10 U1 pieces: the TBox (`kg.tbox`: map, label card, routes, term
match) with the presence table (`ToolDeps.presence`, `kg.presence.PresenceCache` in the Lambda),
and the SQL of `kg.graph_sql` (named parameters only, `in_source` and `NOT draft` always on).

- Labels and edges with `enabled: false` in kg/kg_schema.yaml (REFERENCES · ABOUT · Topic ·
  ExternalRef until a person turns them on, H-45) are left out: asking for them gives 0 rows
  (`not_confirmed = true`), never an error. Q13 does not depend on U2 · U3.
- 0 rows is `not_confirmed = true` (`tbox.NOT_CONFIRMED`: "not confirmed by this graph
  lookup", not "does not exist").
- `graph_neighbors.depth` is 1 or 2 (`kg.graph_sql.MAX_NEIGHBOR_DEPTH`; also `check_limits` and
  Cedar P3). `as_of` given -> strict windows (no collection-date version, 08 10.1).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence
from typing import Any

from kg import graph_sql, tbox
from kg import ids as kid
from rqa_common.errors import InvalidError
from rqa_common.ids import ymd_int
from tools.common import ToolDeps, as_of_arg, date_text, offset_arg, props_of

GRAPH_SCHEMA_VERSION = "1.0"
MAX_ROUTES = 5  # tbox.routes paths tried per traverse call (shortest first)
MAX_PATHS = 50  # paths the code keeps (the LLM sees max_items)
MAX_ANCHORS = 20
VOCAB_SCORE, PROPS_SCORE = 1.0, 0.9
NAME_KEYS = ("title", "name", "pref_ko", "number", "clause_key", "doc_id", "version_id", "code")
OPEN_END = 99991231

NODES_SQL = (
    "SELECT n.id, n.label, n.props, n.valid_from, n.valid_to, n.doc_status FROM kg.node n"  # noqa: S608
    " WHERE n.id = ANY(CAST(:ids AS text[])) AND " + graph_sql.common_where("n", ":as_of", "anchor")
)
EDGES_SQL = (
    "SELECT e.id, e.label, e.src, e.dst, e.confidence, e.evidence FROM kg.edge e"  # noqa: S608
    " WHERE e.id = ANY(CAST(:ids AS text[])) AND " + graph_sql.edge_where("e")
)

_lock = threading.Lock()
_cache: dict[tuple[str, str], tbox.TBox] = {}


def tbox_now(deps: ToolDeps) -> tuple[tbox.TBox, dict[str, Any] | None]:
    """The TBox with the presence table read now (cached per run_id + generated_at). Without a
    presence table every label counts 0: the map is empty and no route exists."""
    presence = deps.presence() if deps.presence is not None else None
    if presence is None:
        return tbox.bundled(), None
    key = (str(presence.get("run_id")), str(presence.get("generated_at")))
    with _lock:
        found = _cache.get(key)
        if found is None:
            _cache.clear()  # one presence table at a time
            found = tbox.load(presence=presence)
            _cache[key] = found
    return found, presence


def _enabled_node(t: tbox.TBox, label: str) -> bool:
    return bool(t.node(label)["enabled"])


def _enabled_edge(t: tbox.TBox, label: str) -> bool:
    return bool(t.edge(label)["enabled"])


def _label_arg(args: Mapping[str, Any], name: str, required: bool = False) -> str | None:
    value = args.get(name)
    if value is None:
        if required:
            raise InvalidError(name + " is required", hint=name)
        return None
    if not isinstance(value, str) or value not in kid.ALL_NODE_LABELS:
        raise InvalidError("unknown label: " + repr(value), hint=name)
    return value


def _node_id_arg(args: Mapping[str, Any], name: str) -> tuple[str, str]:
    value = args.get(name)
    if not isinstance(value, str) or not value.strip():
        raise InvalidError(name + " is required", hint=name)
    return value, kid.label_of(value)  # InvalidError for a string that is no node ID


def _window(t: tbox.TBox, label: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """valid_from / valid_to / doc_status of a node row; timeless labels give nulls."""
    if t.node(label)["time"] is None:
        return {"valid_from": None, "valid_to": None, "doc_status": row.get("doc_status")}
    return {
        "valid_from": date_text(row.get("valid_from")),
        "valid_to": date_text(row.get("valid_to")),
        "doc_status": row.get("doc_status"),
    }


def node_out(t: tbox.TBox, row: Mapping[str, Any], id_key: str = "id") -> dict[str, Any]:
    label = str(row.get("node_label") or row["label"])
    raw = row.get("node_props") if "node_props" in row else row.get("props")
    out = {"id": str(row[id_key]), "label": label, "props": props_of(raw)}
    return {**out, **_window(t, label, row)}


def _confidence(value: Any) -> float | None:
    return None if value is None else round(float(value), 4)


def _common(result: dict[str, Any], empty: bool) -> dict[str, Any]:
    return {
        "schema_version": GRAPH_SCHEMA_VERSION,
        **result,
        "not_confirmed": empty,
        "truncated": bool(result.pop("truncated", False)),
        "next_offset": None,
    }


# --- describe_graph ---------------------------------------------------------------------------


def _card(t: tbox.TBox, label: str) -> dict[str, Any]:
    raw = t.label_card(label)
    edges = [
        {"edge": e["edge"], "direction": "out", "labels": e["to"], "asOf": e["asOf"]}
        for e in raw["edges_out"]
    ] + [
        {"edge": e["edge"], "direction": "in", "labels": e["from"], "asOf": e["asOf"]}
        for e in raw["edges_in"]
    ]
    return {
        "label": raw["label"],
        "props": raw["props"],
        "edges": edges,
        "meaning": raw["meaning"],
        "time_rule": raw["time"],
        "enabled": raw["enabled"],
        "count": raw["count"],
    }


def describe_graph(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    label = _label_arg(args, "label")
    t, presence = tbox_now(deps)
    stamp = {
        "run_id": (presence or {}).get("run_id"),
        "generated_at": (presence or {}).get("generated_at"),
    }
    if label is None:
        empty = not any(t.node_visible(x) for x in t.nodes)
        return _common({"map": t.summary(), **stamp}, empty)
    card = _card(t, label)
    return _common({"card": card, **stamp}, not card["enabled"] or card["count"] == 0)


# --- find_anchor -------------------------------------------------------------------------------


def _name(props: Mapping[str, Any], node_id: str) -> str:
    for key in NAME_KEYS:
        value = props.get(key)
        if isinstance(value, str) and value:
            return value
    return node_id.split(":", 1)[1]


def _props_terms(text: str) -> list[dict[str, Any]]:
    """Exact property values the text may be (doc_id, clause_key, title, agency code)."""
    value = text.strip()
    terms: list[dict[str, Any]] = [{"doc_id": value}, {"clause_key": value}, {"title": value}]
    if value.isascii() and value.replace("-", "").isalnum() and len(value) <= 20:
        terms.append({"code": value.upper()})
    return terms


def find_anchor(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    text = args.get("text")
    if not isinstance(text, str) or not text.strip():
        raise InvalidError("text is required", hint="text")
    label = _label_arg(args, "label")
    offset = offset_arg(args.get("offset"))
    t = tbox.bundled()
    if label is not None and not _enabled_node(t, label):
        return _common({"text": text, "candidates": []}, True)
    vocab_ids = []
    for _vocab, target in t.match_terms(text):
        if ":" in target and target.split(":", 1)[0] in kid.ALL_NODE_LABELS:
            vocab_ids.append(target)
    sql, params = graph_sql.find_anchor_sql(_props_terms(text), label, vocab_ids, MAX_ANCHORS)
    rows = deps.sql.query(sql, params)
    candidates: list[dict[str, Any]] = []
    for r in rows:
        node_label = str(r["label"])
        if not _enabled_node(t, node_label):
            continue
        props = props_of(r.get("props"))
        node_id = str(r["id"])
        by_vocab = node_id in vocab_ids
        valid_to = r.get("valid_to")
        closed = t.node(node_label)["time"] is not None and valid_to not in (None, OPEN_END)
        candidates.append(
            {
                "node_id": node_id,
                "label": node_label,
                "name": _name(props, node_id),
                "score": VOCAB_SCORE if by_vocab else PROPS_SCORE,
                "match": "vocab" if by_vocab else "props",
                "doc_status": r.get("doc_status"),
                "valid_to": date_text(valid_to) if closed else None,
            }
        )
    candidates.sort(key=lambda c: (-float(c["score"] or 0), str(c["label"]), str(c["node_id"])))
    return _common({"text": text, "candidates": candidates[offset:]}, not candidates)


# --- graph_neighbors ---------------------------------------------------------------------------


def _depth(value: Any) -> int:
    if value is None:
        return 1
    limit = graph_sql.MAX_NEIGHBOR_DEPTH
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= limit:
        raise InvalidError("depth must be 1.." + str(limit), hint="depth는 2 이하")
    return value


def _rel_types(t: tbox.TBox, value: Any) -> list[str]:
    """Requested edge labels (checked) that are enabled; every enabled edge when omitted."""
    if value is None or value == []:
        return [x for x in t.edges if _enabled_edge(t, x)]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise InvalidError("rel_types must be a list of edge labels", hint="rel_types")
    return [x for x in value if _enabled_edge(t, x)]  # t.edge raises for an unknown label


def graph_neighbors(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    node_id, label = _node_id_arg(args, "node_id")
    depth = _depth(args.get("depth"))
    direction = args.get("direction") or "both"
    if direction not in graph_sql.DIRECTIONS:
        raise InvalidError("direction must be out or in", hint="direction")
    offset = offset_arg(args.get("offset"))
    as_of, given = as_of_arg(args.get("as_of"), deps.today())
    t = tbox.bundled()
    labels = _rel_types(t, args.get("rel_types"))
    base = {"node_id": node_id, "as_of": as_of.isoformat(), "nodes": [], "edges": []}
    if not _enabled_node(t, label) or not labels:
        return _common(base, True)
    sql, params = graph_sql.neighbors_sql(
        t, node_id, labels, str(direction), depth, ymd_int(as_of) or 0, strict=given
    )
    rows, capped = graph_sql.cap_nodes(
        deps.sql.query(sql, params), int(t.defaults["neighborsMaxNodes"])
    )
    nodes: dict[str, dict[str, Any]] = {}
    edges = []
    for r in rows:
        nodes.setdefault(str(r["node_id"]), node_out(t, r, "node_id"))
        edges.append(
            {
                "id": str(r["edge_id"]),
                "label": str(r["label"]),
                "src": str(r["src"]),
                "dst": str(r["dst"]),
                "confidence": _confidence(r.get("confidence")),
                "evidence": r.get("evidence"),
                "draft": False,  # edge_where: draft edges never come back (D-081)
                "direction": r.get("dir"),
                "depth": int(r["depth"]),
            }
        )
    window = edges[offset:]
    seen = {e["src"] for e in window} | {e["dst"] for e in window}
    result = {
        **base,
        "nodes": [n for nid, n in nodes.items() if nid in seen],
        "edges": window,
        "truncated": capped or len(rows) >= int(t.defaults["neighborsMaxEdges"]),
    }
    return _common(result, not edges)


def prune_neighbors(result: dict[str, Any]) -> dict[str, Any]:
    """After the size cut of `edges`: keep only the nodes the kept edges touch."""
    edges = result.get("edges") or []
    seen = {e["src"] for e in edges} | {e["dst"] for e in edges}
    return {**result, "nodes": [n for n in result.get("nodes") or [] if n["id"] in seen]}


# --- traverse ----------------------------------------------------------------------------------


def _route_text(route: Sequence[tbox.Step]) -> list[str]:
    return [edge + ":" + direction + ":" + arrive for edge, direction, arrive in route]


def _fetch(deps: ToolDeps, sql: str, ids: Sequence[str]) -> dict[str, dict[str, Any]]:
    if not ids:
        return {}
    return {str(r["id"]): dict(r) for r in deps.sql.query(sql, {"ids": list(ids)})}


def traverse(deps: ToolDeps, args: Mapping[str, Any]) -> dict[str, Any]:
    from_label = _label_arg(args, "from_label", required=True)
    to_label = _label_arg(args, "to_label", required=True)
    anchor_id, anchor_label = _node_id_arg(args, "anchor_id")
    if anchor_label != from_label:
        raise InvalidError("anchor_id is not a " + str(from_label) + " node", hint="anchor_id")
    offset = offset_arg(args.get("offset"))
    as_of, given = as_of_arg(args.get("as_of"), deps.today())
    t, _presence = tbox_now(deps)
    routes = t.routes(str(from_label), str(to_label))[:MAX_ROUTES]
    base: dict[str, Any] = {
        "anchor_id": anchor_id,
        "as_of": as_of.isoformat(),
        "routes": [_route_text(r) for r in routes],
        "paths": [],
    }
    found: list[tuple[int, list[str], list[str]]] = []  # (route, node ids, edge ids)
    for i, route in enumerate(routes):
        sql, params = graph_sql.path_sql(t, route, anchor_id, ymd_int(as_of) or 0, strict=given)
        for row in deps.sql.query(sql, params):
            steps = range(1, len(route) + 1)
            node_ids = [str(row["n0"])] + [str(row["n" + str(k)]) for k in steps]
            edge_ids = [str(row["e" + str(k)]) for k in steps]
            found.append((i, node_ids, edge_ids))
            if len(found) >= MAX_PATHS:
                break
        if len(found) >= MAX_PATHS:
            break
    nodes = _fetch(deps, NODES_SQL, sorted({n for _, ns, _ in found for n in ns}))
    edges = _fetch(deps, EDGES_SQL, sorted({e for _, _, es in found for e in es}))
    paths = []
    for route_no, node_ids, edge_ids in found:
        if not all(n in nodes for n in node_ids) or not all(e in edges for e in edge_ids):
            continue  # a row changed between the two reads: leave the path out
        paths.append(
            {
                "route": route_no,
                "nodes": [node_out(t, nodes[n]) for n in node_ids],
                "edges": [
                    {
                        "id": e,
                        "label": str(edges[e]["label"]),
                        "src": str(edges[e]["src"]),
                        "dst": str(edges[e]["dst"]),
                        "confidence": _confidence(edges[e].get("confidence")),
                        "evidence": edges[e].get("evidence"),
                    }
                    for e in edge_ids
                ],
            }
        )
    return _common(
        {**base, "paths": paths[offset:], "truncated": len(found) >= MAX_PATHS}, not paths
    )
