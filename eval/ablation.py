"""GR-17: SEMANTIC vs HYBRID from two stored runs (10-graphrag-review.md GR-17, 12-eval.md 11.1).

    uv run python -m eval.run_qa --split all --lang ko --top30 --search-type SEMANTIC ...  # run A
    uv run python -m eval.run_qa --split all --lang ko --top30 --search-type HYBRID ...    # run B
    uv run python -m eval.ablation RUN_A RUN_B          # (repeat with --lang en for the 4 cells)

Same golden file and the same plans (the plan cache is keyed by question and query prompt
version, so both runs use the same QueryPlan). Per cell (query language x document language) it
prints r@5 strict of both runs, the difference and the mean top-30 overlap |A & B| / |A | B|.
The document language is the `lang` of a stored clause text of the item's gold document.
Exit: 0 · 2 the runs do not fit together (other golden_sha) or bad usage.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from eval import metrics, runinfo, store
from rqa_common import ids
from rqa_common.errors import ConfigError, InvalidError, RqaError


def doc_lang(row: Mapping[str, Any]) -> str:
    docs = {str(g.get("doc")) for g in (row.get("expected") or {}).get("gold") or []}
    for cvid, rec in sorted(((row.get("actual") or {}).get("texts") or {}).items()):
        if metrics.doc_of(cvid) in docs and rec.get("lang"):
            return str(rec["lang"])
    return "unknown"


def compare(a: Mapping[str, Any], b: Mapping[str, Any]) -> dict[str, Any]:
    if a["run"]["summary"]["golden_sha"] != b["run"]["summary"]["golden_sha"]:
        raise ConfigError("the two runs used different golden files (golden_sha)")
    q_lang = str(a["run"]["summary"].get("lang"))
    rows_b = {r["q_id"]: r for r in b["items"]}
    cells: dict[str, dict[str, Any]] = {}
    for ra in a["items"]:
        rb = rows_b.get(ra["q_id"])
        sa, sb = ra["scores"].get("r5_strict"), (rb or {}).get("scores", {}).get("r5_strict")
        if rb is None or sa is None or sb is None:
            continue
        cell = cells.setdefault(q_lang + "->" + doc_lang(ra), {"n": 0, "a": 0, "b": 0, "ov": []})
        cell["n"] += 1
        cell["a"] += int(bool(sa))
        cell["b"] += int(bool(sb))
        top_a, top_b = ra["actual"].get("top30"), rb["actual"].get("top30")
        if top_a is not None and top_b is not None:
            overlap = metrics.top_overlap(top_a, top_b)
            if overlap is not None:
                cell["ov"].append(overlap)
    out = {}
    for name, c in sorted(cells.items()):
        out[name] = {
            "n": c["n"],
            "r5_a": round(c["a"] / c["n"], 4),
            "r5_b": round(c["b"] / c["n"], 4),
            "r5_b_minus_a": round((c["b"] - c["a"]) / c["n"], 4),
            "top30_overlap": round(sum(c["ov"]) / len(c["ov"]), 4) if c["ov"] else None,
        }
    return {
        "a": {"run_id": a["run"]["run_id"], "search_type": a["run"]["summary"].get("search_type")},
        "b": {"run_id": b["run"]["run_id"], "search_type": b["run"]["summary"].get("search_type")},
        "cells": out,
    }


def main(argv: Sequence[str] | None = None, *, out: Any = None) -> int:
    out = out or sys.stdout
    p = argparse.ArgumentParser(prog="python -m eval.ablation")
    p.add_argument("run_a")
    p.add_argument("run_b")
    args = p.parse_args(argv)
    try:
        for run_id in (args.run_a, args.run_b):
            if not ids.EVAL_RUN_ID_RE.match(run_id):
                raise InvalidError("not an eval run_id: " + run_id)
        a = runinfo.read_json(store.local_path(args.run_a))
        b = runinfo.read_json(store.local_path(args.run_b))
        result = compare(a, b)
    except RqaError as e:
        print("ablation: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (KeyError, TypeError) as e:
        print("ablation: not a run_qa result: " + str(e), file=sys.stderr)
        return 2
    out.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
