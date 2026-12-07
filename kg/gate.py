"""The TBox validation gate of abox-load (08-graph.md 11.1 · 10.3, KG-09).

`check(t, nodes, edges, known)` returns the violations of one document's graph rows against the
TBox (empty = pass): unknown label · props outside the label (closed) · a missing required prop
or a value of the wrong type / outside the enum · an ID that is not the idRule (nodes) or the
`kg/ids.py` recipe (edges) · duplicate IDs · a timeless label with a time · an edge whose ends
break `from` / `to` / `sameLabel` · `how` / `source` outside the edge row · confidence outside
its range · missing evidence · a dangling end (neither in the rows nor in `known`, the stored IDs
the caller looked up). A violation holds the document back (`tbox_violation` review).

`warnings(t, nodes, edges)` is the structure check (warnings only, into summary.json): more
than one edge per (label, src, dst) · the ExternalRef share of REFERENCES · the share of
clauses without a topic (only when ABOUT rows exist) · topics with more clauses than
transitMaxDegree. Python 3.9 syntax.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Any, Optional

from kg import ids as kid
from kg import tbox as T
from rqa_common import ids
from rqa_common.errors import RqaError

MAX_PER_KIND = 20  # violations listed per kind (the rest are counted)


def _props_problems(
    where: str, props: Any, spec: Mapping[str, str], enums: Mapping[str, Sequence[str]]
) -> list[str]:
    if not isinstance(props, Mapping):
        return [where + ": props is not an object"]
    out = []
    for name in sorted(set(props) - set(spec)):
        out.append(where + ": prop outside the TBox: " + name)
    for name, type_spec in spec.items():
        if not T.value_ok(props.get(name), type_spec, enums):
            out.append(where + ": prop " + name + " is not " + type_spec)
    return out


def node_problems(t: T.TBox, n: Mapping[str, Any]) -> list[str]:
    nid = str(n.get("id"))
    label = n.get("label")
    if label not in t.nodes:
        return [nid + ": unknown label " + repr(label)]
    spec = t.nodes[str(label)]
    out = _props_problems(nid, n.get("props"), spec["props"], t.enums)
    if n.get("doc_status") not in t.enums["doc_status"]:
        out.append(nid + ": doc_status outside the enum")
    if spec["time"] is None:
        if (n.get("valid_from"), n.get("valid_to")) != (ids.VALID_FROM_TIMELESS, ids.VALID_TO_OPEN):
            out.append(nid + ": a timeless label with a time")
    elif not all(isinstance(n.get(k), int) for k in ("valid_from", "valid_to")):
        out.append(nid + ": valid_from / valid_to are not integers")
    if label != kid.EXTERNAL_REF and not out:  # ExternalRef: checked through its edges
        try:
            want = t.id_for(str(label), **dict(n["props"]))
        except RqaError as e:
            out.append(nid + ": " + str(e))
        else:
            if want != nid:
                out.append(nid + ": id is not the idRule " + want)
    return out


def edge_problems(t: T.TBox, e: Mapping[str, Any], ends: Mapping[str, str]) -> list[str]:
    """`ends` = {node id: label} of every node the edge may point to."""
    eid = str(e.get("id"))
    label = e.get("label")
    if label not in t.edges:
        return [eid + ": unknown edge " + repr(label)]
    spec = t.edges[str(label)]
    out = _props_problems(eid, e.get("props"), spec["props"], t.enums)
    src_label, dst_label = ends.get(str(e.get("src"))), ends.get(str(e.get("dst")))
    if src_label is None or dst_label is None:
        out.append(eid + ": dangling edge")
    else:
        if src_label not in spec["from"] or dst_label not in spec["to"]:
            out.append(eid + ": " + src_label + " -> " + dst_label + " is not allowed")
        if spec.get("sameLabel") and src_label != dst_label:
            out.append(eid + ": ends must share one label")
    if e.get("how") not in spec["how"] or e.get("source") not in spec["source"]:
        out.append(eid + ": how/source outside the edge row")
    conf = e.get("confidence")
    lo, hi = float(spec["confidence"]["min"]), float(spec["confidence"]["max"])
    if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not lo <= conf <= hi:
        out.append(eid + ": confidence outside " + str(lo) + "~" + str(hi))
    if spec["evidence"] == "required" and not e.get("evidence"):
        out.append(eid + ": evidence missing")
    if not isinstance(e.get("draft"), bool):
        out.append(eid + ": draft is not a boolean")
    if not out:
        want = kid.edge_id(str(label), str(e["src"]), str(e["dst"]), str(e["source"]))
        if want != eid:
            out.append(eid + ": id is not the kg/ids.py recipe")
    return out


def _external_ref_problems(
    nodes: Iterable[Mapping[str, Any]], edges: Iterable[Mapping[str, Any]]
) -> list[str]:
    citing: dict[str, set[str]] = {}
    for e in edges:
        if e.get("label") == kid.REFERENCES:
            citing.setdefault(str(e.get("dst")), set()).add(
                str((e.get("props") or {}).get("doc_id"))
            )
    out = []
    for n in nodes:
        if n.get("label") != kid.EXTERNAL_REF:
            continue
        citation = str((n.get("props") or {}).get("citation") or "")
        try:
            allowed = {kid.external_ref_id(citation)}
            for doc in citing.get(str(n["id"]), set()):
                allowed.add(kid.external_ref_id(citation, doc))
        except RqaError as e:
            out.append(str(n.get("id")) + ": " + str(e))
            continue
        if n["id"] not in allowed:
            out.append(str(n["id"]) + ": id is not the citation hash")
    return out


def check(
    t: T.TBox,
    nodes: Sequence[Mapping[str, Any]],
    edges: Sequence[Mapping[str, Any]],
    known: Optional[Mapping[str, str]] = None,
) -> list[str]:
    """Violations of one document's rows (empty = pass). `known` = {stored node id: label}."""
    out: list[str] = []
    seen = Counter([str(n.get("id")) for n in nodes] + [str(e.get("id")) for e in edges])
    out += ["duplicate id " + i for i, c in sorted(seen.items()) if c > 1]
    for n in nodes:
        out += node_problems(t, n)
    out += _external_ref_problems(nodes, edges)
    ends = dict(known or {})
    ends.update({str(n.get("id")): str(n.get("label")) for n in nodes})
    for e in edges:
        out += edge_problems(t, e, ends)
    return _cap(out)


def _cap(found: list[str]) -> list[str]:
    by_kind: Counter[str] = Counter()
    out = []
    for p in found:
        key = p.split(": ", 1)[-1]  # the message without the row id
        by_kind[key] += 1
        if by_kind[key] <= MAX_PER_KIND:
            out.append(p)
    extra = sum(max(0, c - MAX_PER_KIND) for c in by_kind.values())
    if extra:
        out.append(str(extra) + " more violations")
    return out


def warnings(
    t: T.TBox,
    nodes: Sequence[Mapping[str, Any]],
    edges: Sequence[Mapping[str, Any]],
    clause_ids: Collection[str] = (),
) -> list[str]:
    """Structure warnings (summary.json `kg_warnings`); `clause_ids` default: Clause rows."""
    out = []
    triples = Counter(
        (str(e["label"]), str(e["src"]), str(e["dst"])) for e in edges if not e.get("draft")
    )
    for (label, src, dst), c in sorted(triples.items()):
        if c > 1:
            out.append(str(c) + " edges " + label + " " + src + " -> " + dst)
    refs = [e for e in edges if e["label"] == kid.REFERENCES]
    if refs:
        ext = sum(1 for e in refs if kid.label_of(str(e["dst"])) == kid.EXTERNAL_REF)
        out.append("ExternalRef share of REFERENCES " + str(ext) + "/" + str(len(refs)))
    about = [e for e in edges if e["label"] == kid.ABOUT]
    if about:
        clauses = set(clause_ids) or {str(n["id"]) for n in nodes if n["label"] == kid.CLAUSE}
        tagged = {str(e["src"]) for e in about}
        untagged = len(clauses - tagged)
        out.append("clauses without a topic " + str(untagged) + "/" + str(len(clauses)))
        cap = int(t.defaults["transitMaxDegree"])
        per_topic = Counter(str(e["dst"]) for e in about)
        for topic, c in sorted(per_topic.items()):
            if c > cap:
                out.append(topic + " has " + str(c) + " clauses (over " + str(cap) + ")")
    return out
