"""The Q10 part of abox-load (08-graph.md 4 · 9 · 10.3 · 11, KG-08 ~ KG-12, D-151 ~ D-153).

`KgContext` holds what one run reads once: the TBox (kg/*.yaml, `tbox.load`; a broken TBox fails
the whole run), the agency and topic tables, the compiled citation rules and the `replaces` rows
of config/sources.yaml. `extend(ctx, plan, lists, sql, run_id)` then, per document:
1. adds the rule rows (Agency · ISSUED_BY · version SUPERSEDES · REPLACES, glue/graph_rules.py),
   the REFERENCES rows (glue/references.py, cited versions read from meta.clause) and the ABOUT
   rows (glue/about_load.py, verdicts read from kg.judgement) to `lists.graph`;
2. fills Regulation `props.replaced_by` from the `replaces` rows that name this document;
3. runs the TBox gate (kg/gate.py) + the misfit check over every row -> `violations` (the caller
   holds the document with a `tbox_violation` review), and the structure warnings;
4. makes the review lines: `window_conflict` (conflict / same_date_review versions, D-151) and
   `about_rejected` (UNSURE verdicts of this run).
`presence(sql, run_id, now)` writes the full Q10 shape of kg/presence.json; `export_rows` the
snapshot of `--export`. Every statement goes through the `Sql` port. Python 3.9 syntax.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from glue import about_load as AL
from glue import abox_load as A
from glue import doc_load as D
from glue import graph_rules as GR
from glue import references as RF
from glue import windows as W
from glue.model import Plan
from kg import gate
from kg import ids as kid
from kg import tbox as T
from rqa_common.errors import ConfigError
from rqa_common.ports import Sql

SOURCES_FILE = "config/sources.yaml"
REG_WINDOW_SQL = (
    "SELECT props->>'doc_id' AS doc_id, valid_from, valid_to FROM kg.node"
    " WHERE label = 'Regulation' AND in_source AND props->>'doc_id' = ANY(:doc_ids::text[])"
    " ORDER BY 1"
)
TARGETS_SQL = (
    "SELECT clause_key, version_id, valid_from, valid_to FROM meta.clause"
    " WHERE clause_key = ANY(:keys::text[]) AND doc_status = 'final'"
    " ORDER BY clause_key, valid_from, version_id"
)
PRESENCE_EXTRA_SQL = {
    "edges_draft": "SELECT label, count(DISTINCT (src, dst)) AS n FROM kg.edge"
    " WHERE in_source AND draft GROUP BY label ORDER BY label",
    "edges_by_source": "SELECT e.label, n.props->>'source' AS source, count(*) AS n"
    " FROM kg.edge e JOIN kg.node n ON n.id = 'Regulation:' || (e.props->>'doc_id')"
    " WHERE e.in_source AND NOT e.draft GROUP BY 1, 2 ORDER BY 1, 2",
    "sources": "SELECT DISTINCT props->>'source' AS source FROM kg.node"
    " WHERE label = 'Regulation' AND in_source ORDER BY 1",
    "degree_out": "SELECT label, max(c) AS n FROM (SELECT label, src, count(*) AS c FROM kg.edge"
    " WHERE in_source AND NOT draft GROUP BY label, src) d GROUP BY label ORDER BY label",
    "degree_in": "SELECT label, max(c) AS n FROM (SELECT label, dst, count(*) AS c FROM kg.edge"
    " WHERE in_source AND NOT draft GROUP BY label, dst) d GROUP BY label ORDER BY label",
    "props": "SELECT label, k AS prop FROM (SELECT DISTINCT label, jsonb_object_keys(props) AS k"
    " FROM kg.node WHERE in_source AND doc_status = 'final') p ORDER BY 1, 2",
}
EXPORT_SQL = {
    "nodes": "SELECT id, label, props, valid_from, valid_to, doc_status, in_source, run_id"
    " FROM kg.node ORDER BY id",
    "edges": "SELECT id, label, src, dst, props, how, source, confidence, evidence, draft,"
    " l3_status, valid_from, valid_to, in_source, run_id FROM kg.edge ORDER BY id",
    "judgement": "SELECT subject, object, kind, verdict, model, prompt_version, run_id"
    " FROM kg.judgement ORDER BY subject, object, kind",
}


@dataclass
class KgContext:
    tbox: T.TBox
    agencies: dict[str, dict[str, Any]]
    topics: dict[str, dict[str, Any]]
    cite: RF.CiteContext
    replaces: dict[str, list[str]]  # doc_id -> old doc_ids
    replaced_by: dict[str, str]  # old doc_id -> the doc_id that replaces it

    @classmethod
    def build(cls, t: T.TBox, docs: Sequence[Mapping[str, Any]]) -> KgContext:
        replaces: dict[str, list[str]] = {}
        replaced_by: dict[str, str] = {}
        sources: dict[str, str] = {}
        for d in docs:
            doc_id = str(d["doc_id"])
            sources[doc_id] = str(d["source"])
            olds = [str(x) for x in d.get("replaces") or []]
            if olds:
                replaces[doc_id] = olds
                for old in olds:
                    replaced_by.setdefault(old, doc_id)
        return cls(
            tbox=t,
            agencies=t.agency_vocab(),
            topics={str(x["id"]): dict(x) for x in t.topics},
            cite=RF.CiteContext.from_tbox(t, sources),
            replaces=replaces,
            replaced_by=replaced_by,
        )

    @classmethod
    def from_bundle(cls) -> KgContext:  # pragma: no cover - Glue: files of the bundle zip
        import yaml

        from rqa_common.config import bundle_path

        try:
            data = yaml.safe_load(bundle_path(SOURCES_FILE).read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as e:
            raise ConfigError("cannot read " + SOURCES_FILE + ": " + str(e)) from e
        return cls.build(T.load(), (data or {}).get("docs") or [])


@dataclass
class KgExtra:
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    reviews: list[dict[str, Any]] = field(default_factory=list)
    queue: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


def stored_windows(sql: Sql, doc_ids: Sequence[str]) -> dict[str, tuple[int, int]]:
    if not doc_ids:
        return {}
    return {
        str(r["doc_id"]): (int(r["valid_from"]), int(r["valid_to"]))
        for r in sql.query(REG_WINDOW_SQL, {"doc_ids": sorted(set(doc_ids))})
    }


def stored_targets(sql: Sql, keys: Sequence[str]) -> dict[str, list[RF.Target]]:
    out: dict[str, list[RF.Target]] = {}
    if not keys:
        return out
    for r in sql.query(TARGETS_SQL, {"keys": sorted(set(keys))}):
        key = str(r["clause_key"])
        out.setdefault(key, []).append(
            RF.Target(key, str(r["version_id"]), int(r["valid_from"]), int(r["valid_to"]))
        )
    return out


def judged(sql: Sql, subjects: Sequence[str]) -> list[dict[str, Any]]:
    if not subjects:
        return []
    return [dict(r) for r in sql.query(AL.JUDGED_SQL, {"subjects": sorted(set(subjects))})]


def window_review_lines(plan: Plan, run_id: str) -> list[dict[str, Any]]:
    out = []
    for state, vids in W.window_reviews(plan.vwin):
        out.append(
            D.review_line(
                kind="window_conflict",
                reason=state,
                run_id=run_id,
                doc_id=plan.doc.doc_id,
                version_id=vids[-1],
                target=plan.doc.doc_id + "@" + ",".join(vids),
                evidence=state + ": " + ", ".join(vids),
                payload={"window_state": state, "version_ids": vids},
            )
        )
    return out


def _merge_nodes(rows: list[dict[str, Any]], extra: Sequence[dict[str, Any]]) -> None:
    seen = {r["id"] for r in rows}
    for n in extra:
        if n["id"] not in seen:
            seen.add(n["id"])
            rows.append(n)


def extend(ctx: KgContext, plan: Plan, lists: D.DocLists, sql: Sql, run_id: str) -> KgExtra:
    doc_id = plan.doc.doc_id
    graph = lists.graph
    olds = ctx.replaces.get(doc_id, [])
    rules = GR.build(plan, run_id, ctx.agencies, olds, stored_windows(sql, olds))
    refs = RF.build(plan, ctx.cite, stored_targets(sql, RF.cited_keys(plan, ctx.cite)), run_id)
    about = AL.build(plan, judged(sql, [t.subject for t in AL.texts(plan)]), ctx.topics, run_id)
    new_by = ctx.replaced_by.get(doc_id)
    if new_by:
        for n in graph.nodes:
            if n["label"] == kid.REGULATION:
                n["props"]["replaced_by"] = new_by
    _merge_nodes(graph.nodes, rules.nodes + refs.nodes + about.nodes)
    graph.edges.extend(rules.edges + refs.edges + about.edges)
    known = dict(refs.known)
    known.update({kid.regulation_id(o): kid.REGULATION for o in olds})
    out = KgExtra(queue=rules.queue, skipped=rules.skipped + about.unknown_topics)
    out.violations = gate.check(ctx.tbox, graph.nodes, graph.edges, known)
    out.violations += GR.misfits(plan, graph.edges, doc_id in ctx.replaced_by)
    out.warnings = [doc_id + ": " + w for w in gate.warnings(ctx.tbox, graph.nodes, graph.edges)]
    out.reviews = window_review_lines(plan, run_id)
    for cvid, slug in about.unsure:
        out.reviews.append(
            D.review_line(
                kind="about_rejected",
                reason="unsure",
                run_id=run_id,
                doc_id=doc_id,
                target=cvid + "#" + slug,
                evidence="ABOUT " + kid.topic_id(slug) + " UNSURE",
                payload={"clause_ver_id": cvid, "topic": kid.topic_id(slug)},
            )
        )
    for label in (kid.ISSUED_BY, kid.REPLACES, kid.REFERENCES, kid.ABOUT):
        out.counts[label] = sum(1 for e in graph.edges if e["label"] == label)
    return out


def presence(sql: Sql, run_id: str, now: Optional[datetime] = None) -> dict[str, Any]:
    """kg/presence.json with every label and the Q10 keys (08-graph.md 11.2)."""
    base = A.presence(sql, run_id, now)
    nodes = dict.fromkeys(kid.ALL_NODE_LABELS, 0)
    nodes.update(base["nodes"])
    edges = dict.fromkeys(kid.ALL_EDGE_LABELS, 0)
    edges.update(base["edges"])
    q = PRESENCE_EXTRA_SQL
    draft = {str(r["label"]): int(r["n"]) for r in sql.query(q["edges_draft"])}
    sources = [str(r["source"]) for r in sql.query(q["sources"]) if r.get("source")]
    by_source: dict[str, dict[str, int]] = {
        label: dict.fromkeys(sources, 0) for label in kid.ALL_EDGE_LABELS
    }
    for r in sql.query(q["edges_by_source"]):
        if r.get("source"):
            by_source.setdefault(str(r["label"]), {})[str(r["source"])] = int(r["n"])
    degree: dict[str, dict[str, int]] = {
        label: {"out": 0, "in": 0} for label in kid.ALL_EDGE_LABELS
    }
    for side in ("out", "in"):
        for r in sql.query(q["degree_" + side]):
            degree.setdefault(str(r["label"]), {"out": 0, "in": 0})[side] = int(r["n"])
    props: dict[str, list[str]] = {}
    for r in sql.query(q["props"]):
        props.setdefault(str(r["label"]), []).append(str(r["prop"]))
    base.update(
        nodes=nodes,
        edges=edges,
        edges_draft={label: draft.get(label, 0) for label in kid.ALL_EDGE_LABELS},
        edges_by_source=by_source,
        degree_max=degree,
        props=props,
    )
    return base


def jsonl(rows: Sequence[Mapping[str, Any]]) -> bytes:
    return "".join(
        json.dumps(dict(r), ensure_ascii=False, sort_keys=True, default=str) + "\n" for r in rows
    ).encode("utf-8")


def export_rows(sql: Sql) -> dict[str, bytes]:
    """{nodes|edges|judgement: jsonl bytes} of the whole graph (`--export`, 08 11.3)."""
    return {name: jsonl(sql.query(stmt)) for name, stmt in EXPORT_SQL.items()}


def merge_queue(old: bytes, lines: Sequence[Mapping[str, Any]]) -> bytes:
    """vocab_queue.jsonl: old lines + new ones, one line per (kind, value, doc_id)."""
    seen: dict[tuple[str, str, str], dict[str, Any]] = {}
    for raw in old.decode("utf-8").splitlines():
        if raw.strip():
            row = json.loads(raw)
            seen.setdefault((row.get("kind"), row.get("value"), row.get("doc_id")), row)
    for row in lines:
        seen.setdefault((row["kind"], row["value"], row["doc_id"]), dict(row))
    return jsonl([seen[k] for k in sorted(seen, key=lambda k: tuple(map(str, k)))])
