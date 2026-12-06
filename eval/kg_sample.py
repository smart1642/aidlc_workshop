"""REFERENCES / ABOUT sample judgement (08-graph.md 13.2, D-092, GR-36). A person judges (H-45).

    uv run python eval/kg_sample.py draw --edges eval/out/edges.jsonl --label REFERENCES \
        --run-id ingest-2026-12-07 --out eval/out/REFERENCES_ingest-2026-12-07.csv [--more]
    uv run python eval/kg_sample.py score --csv eval/out/REFERENCES_ingest-2026-12-07.csv

`--edges` is `edges.jsonl` of a graph export (`kg/export/run_id={id}/`, abox-load `--export true`),
copied to the working folder by the person. Only shown edges are drawn (`in_source`, not `draft`).

draw: strata = `cite_patterns` id x source (REFERENCES) or topic (ABOUT); edges in a stratum are
shuffled with the seed `{label}:{run_id}` and taken round-robin over the sorted strata, so the
order is the same for the same input. The first 20 rows are the first round; `--more` writes the
next 10 of the same order (the second round of the sequential rule). The CSV has an empty
`correct` column (y / n) and goes to S3 `kg/staging/samples/{label}_{run_id}.csv` (not
committed). REFERENCES rows also say whether the target was resolved to a clause (`resolved`),
for the resolution rate.

score: reads one or more judged CSVs (first round, then the extra rows) and applies the
sequential rule of 08 13.2 -> `enable` / `disable` / `more`. The rule's last step (30 rows)
equals the precision start value of `kg.gate.*` in config/thresholds.yaml (checked). The person
writes the numbers and `enabled` to docs/worklog.md.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rqa_common import s3keys
from rqa_common.config import thresholds

LABELS = ("REFERENCES", "ABOUT")
FIRST_ROUND = 20
SECOND_ROUND = 10
COLUMNS = (
    "label",
    "stratum",
    "edge_id",
    "src",
    "dst",
    "evidence",
    "cited_text",
    "resolved",
    "valid_from",
    "valid_to",
    "correct",
    "note",
)
YES = frozenset({"y", "yes", "1", "o", "맞음"})
NO = frozenset({"n", "no", "0", "x", "틀림"})


@dataclass(frozen=True)
class Rule:
    """08 13.2: on at `on_first` of 20, off at `off_first` or less, else 10 more and on at
    `on_second` of 30."""

    on_first: int
    off_first: int
    on_second: int
    threshold_key: str


RULES: dict[str, Rule] = {
    "REFERENCES": Rule(19, 15, 27, "kg.gate.references_precision"),
    "ABOUT": Rule(18, 13, 24, "kg.gate.about_precision"),
}


def inside(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise SystemExit("path leaves the working folder: " + str(path))
    return resolved


def check_rules(t: Mapping[str, Any]) -> None:
    """The 30-row step of each rule is ceil(precision x 30) of config/thresholds.yaml."""
    for label, rule in RULES.items():
        want = math.ceil(round(float(t[rule.threshold_key]) * (FIRST_ROUND + SECOND_ROUND), 6))
        if want != rule.on_second:
            raise SystemExit(
                label + ": " + rule.threshold_key + " gives " + str(want) + " of 30, the rule "
                "says " + str(rule.on_second) + " (change both, 08 13.2)"
            )


def _source_of(node_id: str) -> str:
    return node_id.split(":", 1)[-1].split("/", 1)[0]


def stratum(edge: Mapping[str, Any]) -> str:
    if edge["label"] == "REFERENCES":
        pattern = str(edge.get("evidence") or "").split(":", 1)[-1]
        return pattern + "|" + _source_of(str(edge["src"]))
    return str(edge["dst"]).split(":", 1)[-1]


def shown(edges: Iterable[Mapping[str, Any]], label: str) -> list[Mapping[str, Any]]:
    return [
        e
        for e in edges
        if e.get("label") == label and e.get("in_source", True) and not e.get("draft")
    ]


def ordered(edges: Iterable[Mapping[str, Any]], label: str, run_id: str) -> list[Mapping[str, Any]]:
    """Every shown edge of `label` in sample order (stratified round-robin, seeded)."""
    if label not in RULES:
        raise SystemExit("label must be one of " + ", ".join(LABELS) + ": " + label)
    rng = random.Random(label + ":" + run_id)  # noqa: S311 - a reproducible sample, not a secret
    by: dict[str, list[Mapping[str, Any]]] = {}
    for e in sorted(shown(edges, label), key=lambda e: str(e["id"])):
        by.setdefault(stratum(e), []).append(e)
    for rows in by.values():
        rng.shuffle(rows)
    out: list[Mapping[str, Any]] = []
    depth = max((len(v) for v in by.values()), default=0)
    for i in range(depth):
        for key in sorted(by):
            if i < len(by[key]):
                out.append(by[key][i])
    return out


def draw(
    edges: Iterable[Mapping[str, Any]], label: str, run_id: str, more: bool = False
) -> list[dict[str, Any]]:
    order = ordered(edges, label, run_id)
    start, size = (FIRST_ROUND, SECOND_ROUND) if more else (0, FIRST_ROUND)
    rows = []
    for e in order[start : start + size]:
        props = e.get("props") or {}
        rows.append(
            {
                "label": label,
                "stratum": stratum(e),
                "edge_id": e["id"],
                "src": e["src"],
                "dst": e["dst"],
                "evidence": e.get("evidence") or "",
                "cited_text": props.get("cited_text", "") if isinstance(props, Mapping) else "",
                "resolved": ""
                if label != "REFERENCES"
                else ("y" if str(e["dst"]).startswith("Clause:") else "n"),
                "valid_from": e.get("valid_from", ""),
                "valid_to": e.get("valid_to", ""),
                "correct": "",
                "note": "",
            }
        )
    return rows


def to_csv(rows: Sequence[Mapping[str, Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(COLUMNS), lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in COLUMNS})
    return buf.getvalue().encode("utf-8")


def read_csv(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))


def judged(rows: Sequence[Mapping[str, str]]) -> tuple[str, list[bool]]:
    labels = {r.get("label", "") for r in rows}
    if len(labels) != 1 or not labels <= set(LABELS):
        raise SystemExit("one label of " + ", ".join(LABELS) + " per score, got " + str(labels))
    marks: list[bool] = []
    seen: set[str] = set()
    for r in rows:
        if r["edge_id"] in seen:
            raise SystemExit("edge sampled twice: " + r["edge_id"])
        seen.add(r["edge_id"])
        mark = str(r.get("correct") or "").strip().lower()
        if mark not in YES | NO:
            raise SystemExit("row " + r["edge_id"] + ": correct must be y or n, got " + repr(mark))
        marks.append(mark in YES)
    return labels.pop(), marks


def decide(label: str, marks: Sequence[bool]) -> dict[str, Any]:
    """The sequential rule of 08 13.2 on rows in sample order."""
    rule = RULES[label]
    n = len(marks)
    if n not in (FIRST_ROUND, FIRST_ROUND + SECOND_ROUND):
        raise SystemExit(label + ": the rule needs 20 or 30 judged rows, got " + str(n))
    first = sum(marks[:FIRST_ROUND])
    out: dict[str, Any] = {"label": label, "n": n, "correct": sum(marks), "first_20": first}
    if first >= rule.on_first:
        out["decision"] = "enable"
    elif first <= rule.off_first:
        out["decision"] = "disable"
    elif n == FIRST_ROUND:
        out["decision"] = "more"
    else:
        out["decision"] = "enable" if sum(marks) >= rule.on_second else "disable"
    out["precision"] = round(sum(marks) / n, 3)
    return out


def resolution_rate(rows: Sequence[Mapping[str, str]]) -> Any:
    """REFERENCES: share of rows resolved to a clause (08 13.2: below 0.9 -> fix the patterns)."""
    marks = [r.get("resolved") for r in rows if r.get("resolved") in ("y", "n")]
    return round(sum(1 for m in marks if m == "y") / len(marks), 3) if marks else None


def main(argv: Sequence[str] | None = None, root: Path | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--edges", type=Path, required=True)
    d.add_argument("--label", required=True, choices=LABELS)
    d.add_argument("--run-id", required=True)
    d.add_argument("--out", type=Path, required=True)
    d.add_argument("--more", action="store_true")
    s = sub.add_parser("score")
    s.add_argument("--csv", type=Path, nargs="+", required=True)
    args = p.parse_args(argv)
    base = root or Path.cwd()
    check_rules(thresholds())
    if args.cmd == "draw":
        text = inside(args.edges, base).read_text(encoding="utf-8")
        edges = [json.loads(line) for line in text.splitlines() if line.strip()]
        rows = draw(edges, args.label, args.run_id, more=args.more)
        out = inside(args.out, base)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(to_csv(rows))
        key = s3keys.kg_sample_key(args.label, args.run_id)
        print(json.dumps({"rows": len(rows), "out": str(out), "s3_key": key}))
        return 0
    rows = [r for f in args.csv for r in read_csv(inside(f, base).read_text(encoding="utf-8"))]
    label, marks = judged(rows)
    result = decide(label, marks)
    if label == "REFERENCES":
        result["resolution_rate"] = resolution_rate(rows)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
