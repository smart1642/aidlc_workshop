"""Parse golden set: `expected.yaml` and the three P08 comparison functions (12-eval.md 1.3 · 9.1).

P08 builds the format (`tests/golden/schema/parse.schema.json`, template) and the comparisons:
clause count, clause boundaries (P · R · F1) and missing clause keys; plus the body match on
`text_sha`, which is one line more. The cases themselves and parse-ci are Q07 (D-101).

- boundary: a predicted clause matches a gold clause when the `clause_key` is the same and the
  normalized predicted body starts with the normalized gold `start_text` (the first 30 characters).
- count error: |predicted - gold| / gold (null when the gold list is empty).
- missing: gold `clause_key`s with no predicted clause.
- body match: share of key-matched clauses with a gold `text_sha` whose predicted `text_sha` is
  the same (clauses without a gold `text_sha` are left out; null when none is left).

Thresholds `parse.gold.boundary_f1_min` · `count_tolerance` · `body_match_min`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from agent.sanitize import norm
from eval.golden import inside, schema_errors
from rqa_common.errors import InvalidError

START_CHARS = 30


def load_expected(path: str | Path, root: Path | None = None) -> dict[str, Any]:
    full = inside(path, root)
    try:
        data = yaml.safe_load(full.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise InvalidError("cannot read " + str(path) + ": " + str(e)) from e
    errors = schema_errors("parse", data)
    if errors:
        raise InvalidError(str(path) + ": " + "; ".join(errors[:5]))
    return dict(data)


def _start(text: Any) -> str:
    return norm(str(text or ""))[:START_CHARS]


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def boundaries(
    gold: Sequence[Mapping[str, Any]], predicted: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    by_key: dict[str, list[str]] = {}
    for p in predicted:
        by_key.setdefault(str(p.get("clause_key")), []).append(norm(str(p.get("text") or "")))
    hits = 0
    for g in gold:
        start = _start(g.get("start_text"))
        if start and any(t.startswith(start) for t in by_key.get(str(g["clause_key"]), [])):
            hits += 1
    precision, recall = _ratio(hits, len(predicted)), _ratio(hits, len(gold))
    f1 = None
    if precision is not None and recall is not None:
        f1 = round(2 * precision * recall / (precision + recall), 4) if hits else 0.0
    return {"hits": hits, "precision": precision, "recall": recall, "f1": f1}


def count_error(gold: Sequence[Any], predicted: Sequence[Any]) -> float | None:
    return round(abs(len(predicted) - len(gold)) / len(gold), 4) if gold else None


def missing_keys(
    gold: Sequence[Mapping[str, Any]], predicted: Sequence[Mapping[str, Any]]
) -> list[str]:
    have = {str(p.get("clause_key")) for p in predicted}
    return [str(g["clause_key"]) for g in gold if str(g["clause_key"]) not in have]


def body_match(
    gold: Sequence[Mapping[str, Any]], predicted: Sequence[Mapping[str, Any]]
) -> float | None:
    sha = {str(p.get("clause_key")): p.get("text_sha") for p in predicted}
    pairs = [g for g in gold if g.get("text_sha") and str(g["clause_key"]) in sha]
    return _ratio(sum(1 for g in pairs if sha[str(g["clause_key"])] == g["text_sha"]), len(pairs))


def compare_case(
    expected: Mapping[str, Any], predicted: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    gold = list(expected.get("clauses") or [])
    return {
        "n_gold": len(gold),
        "n_predicted": len(predicted),
        "count_error": count_error(gold, predicted),
        "boundary": boundaries(gold, predicted),
        "missing": missing_keys(gold, predicted),
        "body_match": body_match(gold, predicted),
    }


def case_problems(result: Mapping[str, Any], limits: Mapping[str, float]) -> list[str]:
    """What fails the `parse.gold.*` starting values (null values are not judged here)."""
    out = []
    f1 = result["boundary"]["f1"]
    if f1 is not None and f1 < limits["boundary_f1_min"]:
        out.append("boundary f1 " + str(f1) + " < " + str(limits["boundary_f1_min"]))
    err = result["count_error"]
    if err is not None and err > limits["count_tolerance"]:
        out.append("clause count error " + str(err) + " > " + str(limits["count_tolerance"]))
    if result["missing"]:
        out.append("missing clause keys: " + ", ".join(result["missing"][:5]))
    body = result["body_match"]
    if body is not None and body < limits["body_match_min"]:
        out.append("body match " + str(body) + " < " + str(limits["body_match_min"]))
    return out
