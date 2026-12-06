"""`python -m kg.lint` — checks the YAML TBox (08-graph.md 7.5, KG-05). Runs in PR CI without AWS.

Errors (exit 1): a file breaks its schema · a vocab `node` is not its idRule form · normalized
aliases collide · an agency code outside the `source` grammar · a topic `broader` that points
nowhere, a cycle or depth 3 · a citation regex that does not compile or a target variable that
is neither a named group nor a reserved variable · an idRule variable missing from `props` · an
unknown `from`/`to` label · `how`/`source` outside the enums · labels, edge names or value lists
that differ from kg/ids.py · a gate threshold that differs from config/thresholds.yaml.
Warnings (exit 0): a topic count outside 20~30. Python 3.9 syntax.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Optional

from kg import cite, tbox
from kg import ids as kid
from rqa_common.errors import ConfigError, RqaError

TOPIC_MIN, TOPIC_MAX, TOPIC_DEPTH = 20, 30, 2
# edge label -> config/thresholds.yaml key of its inclusion precision (08 2.2 · 13.2)
GATE_KEYS = {
    kid.REFERENCES: "kg.gate.references_precision",
    kid.ABOUT: "kg.gate.about_precision",
}
HASH_VAR = "hash"


def vocab_problems(t: tbox.TBox) -> list[str]:
    out = []
    seen_ids: set[str] = set()
    seen_alias: dict[str, str] = {}
    for v in t.reg_vocab:
        vid, kind = str(v["id"]), str(v["kind"])
        if vid in seen_ids:
            out.append("reg_vocab: duplicate id " + vid)
        seen_ids.add(vid)
        prefix = {"agency": "agency.", "doc_type": "doctype.", "regulation": "regulation."}[kind]
        if not vid.startswith(prefix):
            out.append("reg_vocab: " + vid + " does not start with " + prefix)
        node, value = v.get("node"), v.get("value")
        if kind == "doc_type":
            if value is None or node is not None:
                out.append("reg_vocab: " + vid + " needs value and no node")
        elif node is None or value is not None:
            out.append("reg_vocab: " + vid + " needs node and no value")
        else:
            label, _, ident = str(node).partition(":")
            try:
                rebuilt = kid.agency_id(ident) if kind == "agency" else kid.regulation_id(ident)
            except RqaError as e:
                out.append("reg_vocab: " + vid + " node " + str(node) + ": " + str(e))
                rebuilt = None
            want = kid.AGENCY if kind == "agency" else kid.REGULATION
            if label != want or (rebuilt is not None and rebuilt != node):
                out.append("reg_vocab: " + vid + " node is not the idRule form " + want + ":…")
        for alias in v["aliases"]:
            norm = tbox.normalize_term(str(alias))
            if norm in seen_alias and seen_alias[norm] != vid:
                out.append("reg_vocab: alias " + repr(alias) + " of " + vid + " collides")
            seen_alias[norm] = vid
    return out


def topic_problems(t: tbox.TBox) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    ids = [str(x["id"]) for x in t.topics]
    if len(set(ids)) != len(ids):
        errors.append("topics: duplicate id")
    parent = {str(x["id"]): x["broader"] for x in t.topics}
    for slug, up in parent.items():
        if up is not None and up not in parent:
            errors.append("topics: " + slug + " broader points nowhere: " + str(up))
            continue
        depth, cur, seen = 1, up, {slug}
        while cur is not None and cur in parent:
            if cur in seen:
                errors.append("topics: broader cycle through " + slug)
                break
            seen.add(cur)
            depth += 1
            cur = parent[cur]
        if depth > TOPIC_DEPTH and cur is None:
            errors.append("topics: " + slug + " is deeper than " + str(TOPIC_DEPTH))
    if not TOPIC_MIN <= len(ids) <= TOPIC_MAX:
        warnings.append("topics: " + str(len(ids)) + " items (20~30 expected)")
    return errors, warnings


def cite_problems(t: tbox.TBox) -> list[str]:
    out = []
    seen: set[str] = set()
    for row in t.cite_patterns:
        if row["id"] in seen:
            out.append("cite_patterns: duplicate id " + str(row["id"]))
        seen.add(str(row["id"]))
        out += ["cite_patterns: " + p for p in cite.problems(row)]
    return out


def schema_problems(t: tbox.TBox, gates: Optional[dict[str, float]] = None) -> list[str]:
    out = []
    enums = t.enums
    nodes, edges = t.nodes, t.edges
    if set(nodes) != set(kid.ALL_NODE_LABELS):
        out.append("kg_schema: node labels differ from kg/ids.py: " + repr(sorted(nodes)))
    if set(edges) != set(kid.ALL_EDGE_LABELS):
        out.append("kg_schema: edge names differ from kg/ids.py: " + repr(sorted(edges)))
    for name, want in (
        ("window_state", kid.WINDOW_STATE_VALUES),
        ("how", kid.HOW_VALUES),
        ("source", kid.SOURCE_VALUES),
        ("l3_status", kid.L3_VALUES),
        ("verdict", kid.VERDICT_VALUES),
    ):
        if tuple(enums[name]) != tuple(want):
            out.append("kg_schema: enums." + name + " differs from kg/ids.py")
    for label, spec in nodes.items():
        for var in tbox.ID_VAR_RE.findall(spec["idRule"]):
            if var != HASH_VAR and var not in spec["props"]:
                out.append("kg_schema: " + label + " idRule variable not in props: " + var)
        if not str(spec["idRule"]).startswith(label + ":"):
            out.append("kg_schema: " + label + " idRule does not start with " + label + ":")
        out += _type_problems(label, spec["props"], enums)
    for label, spec in edges.items():
        for side in ("from", "to"):
            for x in spec[side]:
                if x not in nodes:
                    out.append("kg_schema: " + label + " " + side + " label unknown: " + x)
        for key in ("how", "source"):
            bad = [x for x in spec[key] if x not in enums[key]]
            if bad:
                out.append("kg_schema: " + label + " " + key + " outside enums: " + repr(bad))
        if spec["confidence"]["min"] > spec["confidence"]["max"]:
            out.append("kg_schema: " + label + " confidence min > max")
        if spec["asOf"] not in enums["as_of"]:
            out.append("kg_schema: " + label + " asOf outside enums")
        out += _type_problems(label, spec["props"], enums)
        gate = spec["gate"]
        gate_key = GATE_KEYS.get(label)
        if gate_key and gates is not None:
            if gate is None:
                out.append("kg_schema: " + label + " needs a gate (" + gate_key + ")")
            elif abs(float(gate["threshold"]) - gates[gate_key]) > 1e-9:
                out.append("kg_schema: " + label + " gate threshold differs from " + gate_key)
    return out


def _type_problems(label: str, props: dict[str, str], enums: dict[str, list[str]]) -> list[str]:
    out = []
    for name, spec in props.items():
        try:
            kind, enum_name, _ = tbox.parse_type(spec)
        except ConfigError as e:
            out.append("kg_schema: " + label + "." + name + ": " + str(e))
            continue
        if kind == "enum" and enum_name not in enums:
            out.append("kg_schema: " + label + "." + name + " enum unknown: " + str(enum_name))
    return out


def gate_thresholds() -> dict[str, float]:
    from rqa_common.config import thresholds

    t = thresholds()
    return {key: float(t[key]) for key in GATE_KEYS.values()}


def run(
    path: Optional[str] = None, gates: Optional[dict[str, float]] = None
) -> tuple[list[str], list[str]]:
    """(errors, warnings) of the TBox at `path` (default: the kg package)."""
    try:
        t = tbox.load(path)
    except ConfigError as e:
        return [str(e)], []
    topic_errors, warnings = topic_problems(t)
    errors = vocab_problems(t) + topic_errors + cite_problems(t) + schema_problems(t, gates)
    return errors, warnings


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m kg.lint", description=__doc__.split("\n")[0])
    ap.add_argument("--path", help="folder with the four YAML files and schema/ (default: kg/)")
    args = ap.parse_args(argv)
    errors, warnings = run(args.path, gate_thresholds())
    for w in warnings:
        print("warning: " + w)
    for e in errors:
        print("error: " + e)
    if errors:
        print("kg.lint: " + str(len(errors)) + " error(s)")
        return 1
    print("kg.lint: OK (" + str(len(warnings)) + " warning(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
