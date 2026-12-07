"""Rule edges of Q10 U1 (08-graph.md 2 · 4, KG-08 · KG-12, D-030 · D-045 · D-151).

Pure builders over one document's Plan; the caller (glue/kg_load.py) passes what lies outside
the document (the reg_vocab agencies, the `replaces` rows of config/sources.yaml and the stored
windows of the replaced documents).

- `issued_by`: Regulation -> Agency from the document's `issuer`, only when the code is an
  `agency` row of kg/reg_vocab.yaml (no `Agency:LAW`, D-030); otherwise a vocab queue line
  (`kg/staging/vocab_queue.jsonl`) and no edge. The Agency node is shared and timeless.
- `version_supersedes`: RegulationVersion(new) -> RegulationVersion(old) between adjacent final
  versions (`rule:version_order`); `props.conflict` when either side is `conflict`. Window =
  the new version's window (asOf `none`: the tools never filter on it).
- `replaces`: Regulation(new) -> Regulation(old) for each `replaces` doc_id whose Regulation node
  is stored (window = the old node's window); a missing target is skipped and reported.
- `misfits`: a closed final version that is neither an end of a version SUPERSEDES nor in a
  replaced / repealed document (08 10.3 "어긋남 검사"); the gate holds the document.
Python 3.9 syntax.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional

from glue.abox_load import _edge
from glue.model import Plan
from kg import ids as kid
from rqa_common import ids
from rqa_common.enums import WindowState

TIMELESS = (ids.VALID_FROM_TIMELESS, ids.VALID_TO_OPEN)


@dataclass
class RuleRows:
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    queue: list[dict[str, Any]] = field(default_factory=list)  # vocab_queue.jsonl lines
    skipped: list[str] = field(default_factory=list)  # targets that are not stored


def timeless_node(
    node_id: str, label: str, props: Mapping[str, Any], run_id: str
) -> dict[str, Any]:
    """A shared node without time (Agency, Topic, ExternalRef): valid_from 0, final."""
    return {
        "id": node_id,
        "label": label,
        "props": dict(props),
        "valid_from": TIMELESS[0],
        "valid_to": TIMELESS[1],
        "doc_status": "final",
        "run_id": run_id,
    }


def regulation_window(plan: Plan) -> tuple[int, int]:
    """The Regulation node's window as glue/abox_load.py builds it."""
    finals = plan.finals()
    first = plan.vwin[(finals or plan.versions)[0].version_id]
    repealed = plan.repealed_date()
    end = ids.ymd_int(repealed) if repealed else None
    return first.valid_from, end if end is not None else ids.VALID_TO_OPEN


def agency_name(row: Mapping[str, Any]) -> str:
    pref = row.get("pref") or {}
    return str(pref.get("ko") or pref.get("en") or row["node"])


def issued_by(
    plan: Plan, agencies: Mapping[str, Mapping[str, Any]], run_id: str, out: RuleRows
) -> None:
    doc = plan.doc
    code = doc.issuer or doc.source
    row = agencies.get(code)
    if row is None:
        out.queue.append(
            {
                "kind": "agency",
                "value": code,
                "doc_id": doc.doc_id,
                "source": doc.source,
                "field": "issuer",
                "run_id": run_id,
            }
        )
        return
    agency = kid.agency_id(code)
    out.nodes.append(
        timeless_node(agency, kid.AGENCY, {"code": code, "name": agency_name(row)}, run_id)
    )
    out.edges.append(
        _edge(
            kid.ISSUED_BY,
            kid.regulation_id(doc.doc_id),
            agency,
            {"doc_id": doc.doc_id},
            regulation_window(plan),
            run_id,
        )
    )


def version_supersedes(plan: Plan, run_id: str, out: RuleRows) -> None:
    doc_id = plan.doc.doc_id
    finals = plan.finals()
    conflict = WindowState.CONFLICT.value
    for old, new in zip(finals, finals[1:]):
        wo, wn = plan.vwin[old.version_id], plan.vwin[new.version_id]
        out.edges.append(
            _edge(
                kid.SUPERSEDES,
                kid.version_id_node(doc_id, new.version_id),
                kid.version_id_node(doc_id, old.version_id),
                {
                    "doc_id": doc_id,
                    "from_ver": old.version_id,
                    "to_ver": new.version_id,
                    "conflict": conflict in (wo.window_state, wn.window_state),
                },
                (wn.valid_from, wn.valid_to),
                run_id,
                rule=kid.VERSION_SUPERSEDES_RULE,
            )
        )


def replaces(
    plan: Plan,
    old_doc_ids: Sequence[str],
    stored: Mapping[str, tuple[int, int]],
    run_id: str,
    out: RuleRows,
) -> None:
    """`stored` = {old doc_id: (valid_from, valid_to) of its in_source Regulation node}."""
    doc_id = plan.doc.doc_id
    for old in sorted(set(old_doc_ids)):
        if old == doc_id:
            out.skipped.append("REPLACES " + doc_id + " -> itself")
            continue
        window = stored.get(old)
        if window is None:
            out.skipped.append("REPLACES " + doc_id + " -> " + old + " (not loaded)")
            continue
        out.edges.append(
            _edge(
                kid.REPLACES,
                kid.regulation_id(doc_id),
                kid.regulation_id(old),
                {"doc_id": doc_id},
                window,
                run_id,
            )
        )


def misfits(plan: Plan, edges: Sequence[Mapping[str, Any]], replaced: bool) -> list[str]:
    """Closed final versions outside every version SUPERSEDES (08 10.3); empty = fine."""
    if replaced or plan.repealed_date():
        return []
    ends: set[str] = set()
    for e in edges:
        if e["label"] == kid.SUPERSEDES and kid.label_of(e["src"]) == kid.REGULATION_VERSION:
            ends.update((e["src"], e["dst"]))
    out = []
    for v in plan.finals():
        w = plan.vwin[v.version_id]
        node = kid.version_id_node(plan.doc.doc_id, v.version_id)
        if w.window_state == WindowState.CLOSED.value and node not in ends:
            out.append("closed version outside SUPERSEDES: " + node)
    return out


def build(
    plan: Plan,
    run_id: str,
    agencies: Mapping[str, Mapping[str, Any]],
    old_doc_ids: Sequence[str] = (),
    stored: Optional[Mapping[str, tuple[int, int]]] = None,
) -> RuleRows:
    out = RuleRows()
    issued_by(plan, agencies, run_id, out)
    version_supersedes(plan, run_id, out)
    replaces(plan, old_doc_ids, stored or {}, run_id, out)
    return out
