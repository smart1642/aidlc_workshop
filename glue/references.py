"""REFERENCES edges from clause text (08-graph.md 2 · 3 · 4.5 · 7.4, KG-10, Q10 U2, D-080 · D-152).

Two passes so the load reads the database once per document:
1. `cited_keys(plan, ctx)`: the clause_keys the final clauses cite in other documents (the
   caller looks their versions up in meta.clause -> `Target` rows).
2. `build(plan, ctx, targets, run_id)`: one edge per (citing clause, target), deduplicated.

Target choice (D-080): the cited key's final version valid on the citing clause's start, else its
earliest final version; same-document targets come from the plan. A key that cannot be filled
(a `law` name outside kg/reg_vocab.yaml) or whose versions are not loaded becomes an
`ExternalRef` node (shared, timeless, `props.dst_clause_key` when the key is known, so
`graph_sql` can resolve it again later). A clause citing its own key makes nothing. Drafts and
deleted clauses cite nothing. Edge window = the citing clause's window (asOf `src`).
Python 3.9 syntax.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional

from glue.abox_load import _edge
from glue.graph_rules import timeless_node
from glue.model import Plan
from kg import cite
from kg import ids as kid
from kg import tbox as T
from rqa_common import ids
from rqa_common.errors import RqaError

CITED_TEXT_MAX = 200


@dataclass(frozen=True)
class Target:
    """One stored final version of a cited clause_key (meta.clause row)."""

    clause_key: str
    version_id: str
    valid_from: int
    valid_to: int


@dataclass
class CiteContext:
    patterns: dict[str, list[cite.Pattern]]  # source -> compiled rows of that source
    laws: dict[str, str]  # normalized law name -> doc_id (reg_vocab regulation rows)
    doc_sources: dict[str, str]  # doc_id -> source (config/sources.yaml docs)

    @classmethod
    def from_tbox(cls, t: T.TBox, doc_sources: Mapping[str, str]) -> CiteContext:
        by_source: dict[str, list[cite.Pattern]] = {}
        for p in cite.compile_patterns(t.cite_patterns):
            by_source.setdefault(p.source, []).append(p)
        return cls(by_source, t.regulation_vocab(), dict(doc_sources))


@dataclass
class RefRows:
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    known: dict[str, str] = field(default_factory=dict)  # cross-doc targets: node id -> label


@dataclass(frozen=True)
class _Cite:
    clause: Mapping[str, Any]
    match: cite.Match
    key: Optional[str]


def _reserved(plan: Plan, m: cite.Match, ctx: CiteContext) -> dict[str, str]:
    out = {"self_source": plan.doc.source, "self_doc_id": plan.doc.doc_id}
    law = m.groups.get(cite.LAW_GROUP)
    if law:
        doc_id = ctx.laws.get(T.normalize_term(law))
        source = ctx.doc_sources.get(doc_id or "")
        if doc_id and source:
            out.update(law_source=source, law_doc_id=doc_id)
    return out


def _key(template: str, m: cite.Match, reserved: Mapping[str, str]) -> Optional[str]:
    key = cite.fill(template, m.groups, reserved)
    if key is None:
        return None
    try:
        ids.split_clause_key(key)
    except RqaError:
        return None
    return key


def _citations(plan: Plan, ctx: CiteContext) -> list[_Cite]:
    patterns = ctx.patterns.get(plan.doc.source, [])
    out: list[_Cite] = []
    if not patterns:
        return out
    for v in plan.finals():
        for c in v.clauses:
            if c.get("is_deleted"):
                continue
            for m in cite.find(str(c.get("text") or ""), patterns):
                key = _key(m.pattern.target, m, _reserved(plan, m, ctx))
                if key != c["clause_key"]:
                    out.append(_Cite(c, m, key))
    return out


def _doc_of(key: str) -> str:
    return ids.split_clause_key(key)[1]


def cited_keys(plan: Plan, ctx: CiteContext) -> list[str]:
    """clause_keys cited in other documents (to look up in meta.clause)."""
    keys = {c.key for c in _citations(plan, ctx) if c.key}
    return sorted(k for k in keys if _doc_of(k) != plan.doc.doc_id)


def _own_targets(plan: Plan) -> dict[str, list[Target]]:
    out: dict[str, list[Target]] = {}
    for v in plan.finals():
        for c in v.clauses:
            if c.get("is_deleted"):
                continue
            w = plan.clause_window(c)
            key = str(c["clause_key"])
            out.setdefault(key, []).append(Target(key, v.version_id, w.valid_from, w.valid_to))
    return out


def pick(cands: Sequence[Target], start: int) -> Optional[Target]:
    """The version valid on `start`, else the earliest one (D-080)."""
    if not cands:
        return None
    for t in cands:
        if t.valid_from <= start < t.valid_to:
            return t
    return min(cands, key=lambda t: (t.valid_from, t.version_id))


def build(
    plan: Plan, ctx: CiteContext, targets: Mapping[str, Sequence[Target]], run_id: str
) -> RefRows:
    doc_id = plan.doc.doc_id
    own = _own_targets(plan)
    out = RefRows()
    seen: set[str] = set()
    ext_seen: set[str] = set()
    for ct in _citations(plan, ctx):
        c, m, key = ct.clause, ct.match, ct.key
        cw = plan.clause_window(c)
        start = cw.order_from
        cited_text = m.text[:CITED_TEXT_MAX]
        props: dict[str, Any] = {"doc_id": doc_id, "cited_text": cited_text}
        hit: Optional[Target] = None
        if key is not None:
            props["dst_clause_key"] = key
            props["dst_doc_id"] = _doc_of(key)
            same = _doc_of(key) == doc_id
            hit = pick((own if same else targets).get(key, ()), start)
        if hit is not None:
            dst = kid.clause_node_id(ids.make_clause_ver_id(hit.clause_key, hit.version_id))
            if props["dst_doc_id"] != doc_id:
                out.known[dst] = kid.CLAUSE
        else:
            src_doc = doc_id if m.pattern.scope == "same_doc" else None
            dst = kid.external_ref_id(m.text, src_doc)
            if dst not in ext_seen:
                ext_seen.add(dst)
                ext_props: dict[str, Any] = {
                    "citation": kid.normalize_citation(m.text),
                    "first_cited_text": cited_text,
                }
                if key is not None:
                    ext_props["dst_clause_key"] = key
                out.nodes.append(timeless_node(dst, kid.EXTERNAL_REF, ext_props, run_id))
        edge = _edge(
            kid.REFERENCES,
            kid.clause_node_id(str(c["clause_ver_id"])),
            dst,
            props,
            (cw.valid_from, cw.valid_to),
            run_id,
            rule=(kid.HOW_RULE, kid.SOURCE_CITE_PATTERNS, kid.EVIDENCE_CITE_PREFIX + m.pattern.id),
            confidence=m.pattern.confidence,
        )
        if edge["id"] not in seen:
            seen.add(edge["id"])
            out.edges.append(edge)
    return out
