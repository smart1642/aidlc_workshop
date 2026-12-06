"""Graph rows of one document and their SQL (08-graph.md 4 · 5, KG-02 · KG-03, D-044 · D-046).

KG-02 (pure): `build_graph` turns a Plan into Regulation / RegulationVersion / Clause nodes and
HAS_VERSION / HAS_CLAUSE / SUPERSEDES edges; `minimum_check` is the 1st-phase TBox stand-in
(dangling edge · duplicate ID · value outside the lists · empty evidence = 0).
Q08 (GR-03, D-048 · D-127): a positional same-key SUPERSEDES gets `props.sim` (glue/textsim.py)
and confidence 0.6 below `kg.pair_sim_min`; a new clause without a same-key pair gets the Map B
pair of the adjacent final versions (`PairLink`: similarity or LLM, confidence `kg.pair_conf`), so
one clause node still has at most one outgoing SUPERSEDES (the rule pair wins).
KG-03 (SQL through the `Sql` port): upsert, reconcile counts, difference close, presence counts.
IDs come from kg/ids.py only. Python 3.9 syntax.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from glue import textsim
from glue.model import Plan
from kg import ids as kid
from rqa_common import ids, lifecycle
from rqa_common.ports import Sql

POSITIONAL = "positional"
STABLE = "stable"
PRESENCE_SCHEMA_VERSION = "1.0"


@dataclass
class GraphRows:
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]


@dataclass(frozen=True)
class PairLink:
    """A Map B pair whose number changed: new `to_key@to_ver` replaces old `from_key@from_ver`."""

    to_key: str
    to_ver: str
    from_key: str
    from_ver: str
    method: str  # similarity | llm (kid.PAIR_RULES)


def key_stability(method: str, clause_key: str, rules: Mapping[str, str]) -> str:
    """`stable` / `positional` (D-048): the method's value; `h.{k}` keys are positional."""
    last = ids.split_clause_key(clause_key)[2][-1]
    if last.startswith("h."):
        return POSITIONAL
    return rules.get(method, POSITIONAL)


def clause_title(segment: Optional[str], number: Optional[str]) -> Optional[str]:
    """Title part of the last section_path segment (`제38조(생산 관리의무)` -> `생산 관리의무`)."""
    if not segment:
        return None
    text = segment.strip()
    if number and text.startswith(number):
        rest = text[len(number) :]
    elif " " in text:
        rest = text.split(" ", 1)[1]
    else:
        rest = text[text.index("(") :] if "(" in text else ""
    rest = rest.strip()
    if rest.startswith("(") and rest.endswith(")"):
        rest = rest[1:-1]
    rest = rest.strip()
    return rest or None


def _drop_none(props: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in props.items() if v is not None}


def _edge(
    label: str,
    src: str,
    dst: str,
    props: dict[str, Any],
    window: tuple[int, int],
    run_id: str,
    rule: Optional[tuple[str, str, str]] = None,
    confidence: float = kid.RULE_CONFIDENCE,
) -> dict[str, Any]:
    how, source, evidence = rule or kid.EDGE_RULES[label]
    return {
        "id": kid.edge_id(label, src, dst, source),
        "label": label,
        "src": src,
        "dst": dst,
        "props": props,
        "how": how,
        "source": source,
        "confidence": confidence,
        "evidence": evidence,
        "draft": False,
        "valid_from": window[0],
        "valid_to": window[1],
        "run_id": run_id,
    }


def build_graph(
    plan: Plan,
    run_id: str,
    stability: Mapping[str, str],
    links: Sequence[PairLink] = (),
    sim_min: float = 0.3,
    pair_conf: float = 0.75,
) -> GraphRows:
    """Nodes and edges of one document, rebuilt from scratch (08-graph.md 5 steps 2~3)."""
    doc = plan.doc
    repealed = plan.repealed_date()
    reg_id = kid.regulation_id(doc.doc_id)
    finals = plan.finals()
    first = plan.vwin[(finals or plan.versions)[0].version_id]
    reg_end = ids.ymd_int(repealed) if repealed else ids.VALID_TO_OPEN
    nodes: list[dict[str, Any]] = [
        {
            "id": reg_id,
            "label": kid.REGULATION,
            "props": _drop_none(
                {
                    "doc_id": doc.doc_id,
                    "source": doc.source,
                    "issuer": doc.issuer or doc.source,
                    "title": doc.title,
                    "kind": "regulation",
                    "doc_type": doc.doc_type,
                    "lang": doc.lang,
                    "source_keys": list(doc.source_keys),
                    "lifecycle": lifecycle.lifecycle(repealed),
                    "ended_at": repealed,
                }
            ),
            "valid_from": first.valid_from,
            "valid_to": reg_end,
            "doc_status": "final",
            "run_id": run_id,
        }
    ]
    edges: list[dict[str, Any]] = []
    node_of: dict[str, str] = {}
    for v in plan.versions:
        w = plan.vwin[v.version_id]
        rv_id = kid.version_id_node(doc.doc_id, v.version_id)
        nodes.append(
            {
                "id": rv_id,
                "label": kid.REGULATION_VERSION,
                "props": _drop_none(
                    {
                        "doc_id": doc.doc_id,
                        "version_id": v.version_id,
                        "version_label": v.version_label or None,
                        "version_basis": v.version_basis,
                        "valid_from_basis": w.valid_from_basis,
                        "published_at": v.published_at or None,
                        "effective_at": v.effective_at or None,
                        "file_sha": v.file_sha,
                        "parsed_prefix": v.parsed_prefix,
                        "window_state": w.window_state,
                    }
                ),
                "valid_from": w.valid_from,
                "valid_to": w.valid_to,
                "doc_status": lifecycle.version_status(v.doc_status),
                "run_id": run_id,
            }
        )
        edges.append(
            _edge(
                kid.HAS_VERSION,
                reg_id,
                rv_id,
                {"doc_id": doc.doc_id},
                (w.valid_from, w.valid_to),
                run_id,
            )
        )
        for order, c in enumerate(v.clauses):
            cw = plan.clause_window(c)
            cid = kid.clause_node_id(str(c["clause_ver_id"]))
            node_of[str(c["clause_ver_id"])] = cid
            path = [str(s) for s in c.get("section_path") or []]
            nodes.append(
                {
                    "id": cid,
                    "label": kid.CLAUSE,
                    "props": {
                        "clause_key": c["clause_key"],
                        "clause_ver_id": c["clause_ver_id"],
                        "doc_id": doc.doc_id,
                        "version_id": v.version_id,
                        "number": c.get("number"),
                        "title": clause_title(path[-1] if path else None, c.get("number")),
                        "section_path": path,
                        "text_sha": c["text_sha"],
                        "file_sha": v.file_sha,
                        "effective_override": c.get("effective_override") or None,
                        "is_deleted": bool(c.get("is_deleted")),
                        "window_state": w.window_state,
                    },
                    "valid_from": cw.valid_from,
                    "valid_to": cw.valid_to,
                    "doc_status": lifecycle.version_status(v.doc_status),
                    "run_id": run_id,
                }
            )
            edges.append(
                _edge(
                    kid.HAS_CLAUSE,
                    rv_id,
                    cid,
                    {"doc_id": doc.doc_id, "order": order},
                    (cw.valid_from, cw.valid_to),
                    run_id,
                )
            )
    edges.extend(_supersedes(plan, node_of, run_id, stability, links, sim_min, pair_conf))
    return GraphRows(nodes, edges)


def _supersedes(
    plan: Plan,
    node_of: Mapping[str, str],
    run_id: str,
    stability: Mapping[str, str],
    links: Sequence[PairLink],
    sim_min: float,
    pair_conf: float,
) -> list[dict[str, Any]]:
    """New clause -> the same clause_key in the nearest earlier final version (08-graph.md 4.4);
    a clause without one -> its Map B pair in the adjacent earlier final version (Q08)."""
    finals = plan.finals()
    keyed = [{str(c["clause_key"]): c for c in v.clauses} for v in finals]
    by_new = {(lk.to_key, lk.to_ver): lk for lk in links if lk.method in kid.PAIR_RULES}
    out = []
    for rank in range(1, len(finals)):
        new_v = finals[rank]
        for c in new_v.clauses:
            key = str(c["clause_key"])
            stab = key_stability(new_v.method, key, stability)
            found = False
            for back in range(rank - 1, -1, -1):
                old = keyed[back].get(key)
                if old is None:
                    continue
                cw = plan.clause_window(c)
                props: dict[str, Any] = {
                    "doc_id": plan.doc.doc_id,
                    "from_ver": finals[back].version_id,
                    "to_ver": new_v.version_id,
                    "same_text": c["text_sha"] == old["text_sha"],
                    "skipped": rank - 1 - back,
                    "key_stability": stab,
                }
                confidence = kid.RULE_CONFIDENCE
                if stab == POSITIONAL:  # GR-03 (D-048): similarity check of a positional key
                    props["sim"] = textsim.jaccard(str(c["text"]), str(old["text"]))
                    if props["sim"] < sim_min:
                        confidence = kid.POSITIONAL_LOW_CONFIDENCE
                out.append(
                    _edge(
                        kid.SUPERSEDES,
                        node_of[str(c["clause_ver_id"])],
                        node_of[str(old["clause_ver_id"])],
                        props,
                        (cw.valid_from, cw.valid_to),
                        run_id,
                        confidence=confidence,
                    )
                )
                found = True
                break
            link = by_new.get((key, new_v.version_id))
            if found or link is None or link.from_ver != finals[rank - 1].version_id:
                continue
            old = keyed[rank - 1].get(link.from_key)
            if old is None:  # a stale pair (the old clause is not in this plan)
                continue
            cw = plan.clause_window(c)
            out.append(
                _edge(
                    kid.SUPERSEDES,
                    node_of[str(c["clause_ver_id"])],
                    node_of[str(old["clause_ver_id"])],
                    {
                        "doc_id": plan.doc.doc_id,
                        "from_ver": link.from_ver,
                        "to_ver": new_v.version_id,
                        "same_text": c["text_sha"] == old["text_sha"],
                        "skipped": 0,
                        "key_stability": stab,
                        "sim": textsim.jaccard(str(c["text"]), str(old["text"])),
                    },
                    (cw.valid_from, cw.valid_to),
                    run_id,
                    rule=kid.PAIR_RULES[link.method],
                    confidence=pair_conf,
                )
            )
    return out


def minimum_check(rows: GraphRows) -> list[str]:
    """The 4 minimum checks of 08-graph.md 5 step 4 (D-046). Empty list = pass."""
    problems = []
    node_ids = [n["id"] for n in rows.nodes]
    edge_ids = [e["id"] for e in rows.edges]
    seen = Counter(node_ids + edge_ids)
    for dup in sorted(i for i, n in seen.items() if n > 1):
        problems.append("duplicate id " + dup)
    known = set(node_ids)
    for n in rows.nodes:
        if n["label"] not in kid.NODE_LABELS:
            problems.append("label outside the list: " + str(n["label"]))
        if n["doc_status"] not in kid.DOC_STATUS_VALUES:
            problems.append("doc_status outside the list: " + n["id"])
        state = n["props"].get("window_state")
        if state is not None and state not in kid.WINDOW_STATE_VALUES:
            problems.append("window_state outside the list: " + n["id"])
    for e in rows.edges:
        if e["src"] not in known or e["dst"] not in known:
            problems.append("dangling edge " + e["id"])
        if e["label"] not in kid.EDGE_LABELS:
            problems.append("edge label outside the list: " + str(e["label"]))
        if e["how"] not in kid.HOW_VALUES or e["source"] not in kid.SOURCE_VALUES:
            problems.append("how/source outside the list: " + e["id"])
        if not e.get("evidence"):
            problems.append("empty evidence " + e["id"])
    return problems


# --- SQL (KG-03) --------------------------------------------------------------------------------

NODE_UPSERT_SQL = (
    "INSERT INTO kg.node (id, label, props, valid_from, valid_to, doc_status, in_source, run_id)"
    " VALUES (:id, :label, :props::jsonb, :valid_from, :valid_to, :doc_status, true, :run_id)"
    " ON CONFLICT (id) DO UPDATE SET props = EXCLUDED.props, valid_from = EXCLUDED.valid_from,"
    " valid_to = EXCLUDED.valid_to, doc_status = EXCLUDED.doc_status, in_source = true,"
    " last_seen_at = now(), run_id = EXCLUDED.run_id"
)
EDGE_UPSERT_SQL = (
    "INSERT INTO kg.edge (id, label, src, dst, props, how, source, confidence, evidence, draft,"
    " l3_status, valid_from, valid_to, in_source, run_id) VALUES (:id, :label, :src, :dst,"
    " :props::jsonb, :how, :source, :confidence, :evidence, :draft, :l3_status, :valid_from,"
    " :valid_to, true, :run_id)"
    " ON CONFLICT (id) DO UPDATE SET props = EXCLUDED.props, how = EXCLUDED.how,"
    " confidence = EXCLUDED.confidence, evidence = EXCLUDED.evidence,"
    " valid_from = EXCLUDED.valid_from, valid_to = EXCLUDED.valid_to, last_seen_at = now(),"
    " run_id = EXCLUDED.run_id,"
    # Q10 U3 (08 9 step 5, D-078): a re-judged ABOUT moves draft / l3_status, a person's
    # answer (l3_status human_*) is never overwritten.
    " draft = CASE WHEN left(kg.edge.l3_status, 6) = 'human_' THEN kg.edge.draft"
    " ELSE EXCLUDED.draft END,"
    " l3_status = CASE WHEN left(kg.edge.l3_status, 6) = 'human_' THEN kg.edge.l3_status"
    " ELSE EXCLUDED.l3_status END,"
    " in_source = (kg.edge.l3_status IS DISTINCT FROM 'human_rejected')"
)
COUNT_RUN_SQL = {
    "node": "SELECT label, count(*) AS n FROM kg.node"
    " WHERE props @> :scope::jsonb AND label = ANY(:labels::text[]) AND run_id = :run_id"
    " GROUP BY label ORDER BY label",
    "edge": "SELECT label, count(*) AS n FROM kg.edge"
    " WHERE props @> :scope::jsonb AND label = ANY(:labels::text[]) AND run_id = :run_id"
    " GROUP BY label ORDER BY label",
}
STORED_IDS_SQL = {
    "node": "SELECT id FROM kg.node"
    " WHERE props @> :scope::jsonb AND label = ANY(:labels::text[]) AND in_source ORDER BY id",
    "edge": "SELECT id FROM kg.edge"
    " WHERE props @> :scope::jsonb AND label = ANY(:labels::text[]) AND in_source ORDER BY id",
}
CLOSE_SQL = {
    "node": "UPDATE kg.node SET in_source = false,"
    " props = props || jsonb_build_object('closed_run_id', :run_id::text)"
    " WHERE props @> :scope::jsonb AND label = ANY(:labels::text[]) AND in_source"
    " AND run_id <> :run_id",
    "edge": "UPDATE kg.edge SET in_source = false,"
    " props = props || jsonb_build_object('closed_run_id', :run_id::text)"
    " WHERE props @> :scope::jsonb AND label = ANY(:labels::text[]) AND in_source"
    " AND run_id <> :run_id",
}
PRESENCE_SQL = {
    "nodes": "SELECT label, count(*) AS n FROM kg.node WHERE in_source AND doc_status = 'final'"
    " GROUP BY label ORDER BY label",
    "edges": "SELECT label, count(DISTINCT (src, dst)) AS n FROM kg.edge"
    " WHERE in_source AND NOT draft GROUP BY label ORDER BY label",
}


def _params(row: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(row)
    out["props"] = dict(row["props"])
    if "src" in row:
        out.setdefault("l3_status", None)  # set by ABOUT rows only (Q10 U3)
    return out


def _scope(doc_id: str, kind: str) -> dict[str, Any]:
    """Rows of one document: its own node labels (shared Agency / Topic / ExternalRef nodes have
    no `props.doc_id` and are never closed per document) and every edge label (Q10)."""
    labels = kid.NODE_LABELS if kind == "node" else kid.ALL_EDGE_LABELS
    return {"scope": {"doc_id": doc_id}, "labels": list(labels)}


def row_bytes(row: Mapping[str, Any]) -> int:
    return len(json.dumps(row, ensure_ascii=False, default=str).encode("utf-8"))


def chunks(
    rows: Sequence[Mapping[str, Any]], max_rows: int, max_bytes: int
) -> list[list[Mapping[str, Any]]]:
    """Split rows so each call stays under max_rows and about max_bytes (07 9: 200 / 1 MB)."""
    out: list[list[Mapping[str, Any]]] = []
    cur: list[Mapping[str, Any]] = []
    size = 0
    for row in rows:
        n = row_bytes(row)
        if cur and (len(cur) >= max_rows or size + n > max_bytes):
            out.append(cur)
            cur, size = [], 0
        cur.append(row)
        size += n
    if cur:
        out.append(cur)
    return out


def upsert_graph(sql: Sql, rows: GraphRows, max_rows: int = 200, max_bytes: int = 1000000) -> None:
    for statement, items in ((NODE_UPSERT_SQL, rows.nodes), (EDGE_UPSERT_SQL, rows.edges)):
        for part in chunks([_params(r) for r in items], max_rows, max_bytes):
            sql.batch(statement, part, chunk=max_rows)


def count_by_label(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        out[str(r["label"])] = out.get(str(r["label"]), 0) + 1
    return out


def reconcile(sql: Sql, doc_id: str, run_id: str, rows: GraphRows) -> list[str]:
    """Step 6: rows stamped with this run per label = the built lists. Returns mismatches."""
    problems = []
    for kind, items in (("node", rows.nodes), ("edge", rows.edges)):
        got = {
            str(r["label"]): int(r["n"])
            for r in sql.query(COUNT_RUN_SQL[kind], {**_scope(doc_id, kind), "run_id": run_id})
        }
        labels = set(_scope(doc_id, kind)["labels"])
        want = count_by_label([r for r in items if r["label"] in labels])
        if got != want:
            problems.append(kind + " counts " + repr(got) + " != " + repr(want))
    return problems


def stored_ids(sql: Sql, doc_id: str) -> dict[str, set[str]]:
    """{node|edge: ids of the document's in_source rows} (dry run: closed = stored - built)."""
    return {
        kind: {str(r["id"]) for r in sql.query(STORED_IDS_SQL[kind], _scope(doc_id, kind))}
        for kind in ("node", "edge")
    }


def close_graph(sql: Sql, doc_id: str, run_id: str) -> dict[str, int]:
    """Step 7: rows of the document not stamped by this run -> in_source = false (UPDATE only)."""
    return {
        kind: sql.execute(CLOSE_SQL[kind], {**_scope(doc_id, kind), "run_id": run_id})
        for kind in ("node", "edge")
    }


def presence(sql: Sql, run_id: str, now: Optional[datetime] = None) -> dict[str, Any]:
    """`kg/presence.json` 1st-phase shape: row counts per label (08-graph.md 11.2, D-047)."""
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    nodes = dict.fromkeys(kid.NODE_LABELS, 0)
    edges = dict.fromkeys(kid.EDGE_LABELS, 0)
    for r in sql.query(PRESENCE_SQL["nodes"]):
        nodes[str(r["label"])] = int(r["n"])
    for r in sql.query(PRESENCE_SQL["edges"]):
        edges[str(r["label"])] = int(r["n"])
    return {
        "schema_version": PRESENCE_SCHEMA_VERSION,
        "generated_at": moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "nodes": nodes,
        "edges": edges,
    }
