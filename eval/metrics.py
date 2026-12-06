"""Metric functions of the 1st phase (agent-docs/design/12-eval.md 6.1 · 6.2). Pure functions.

Populations: E = the scored items (check_gold passed, verified, in the split) · A = E without
`no_answer` · A_c = A with at least one `locator = clause` gold · N = E with `no_answer`.

Hit(c, g): `locator = clause` -> c's `doc_id` is g's doc and `norm(g.quote)` is inside the full
body of c (`clause_ver_id` unit); `locator = doc_meta` -> c's `doc_id` is g's doc. Strict uses
`gold`, lenient `gold + alt_gold`.

An item's `actual` holds `top5` (clause_ver_ids; agency_compare: the union over sub-questions),
`citations` (`final.citations`), `answer`, `cannot_answer`, `cannot_answer_reason`, `error`. An
item with an `error` stays in the denominators: misses, correctness 0, `cannot_answer = false`.
A division by zero gives null. Per metric the denominator is reported in `denominators`, and the
[numerator, denominator] of each proportion in `counts` (the Wilson interval of Q16); r@5 is
reference only when |A_c| is under `eval.min_denominator` (D-094).

Q16 (12-eval.md 9.1, D-145) adds, when the run stored them: `top10` (ranked, for r@10 and
MRR@10), `candidates` (the unique clauses after the re-check and before rerank: candidate recall,
the r@30 place) and the clause key accuracy (a cited clause has the `clause_key` of a strict
`locator = clause` gold).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agent.sanitize import norm
from eval.golden import LOCATOR_CLAUSE, LOCATOR_DOC_META, NO_ANSWER, locator
from eval.sources import contains
from rqa_common import ids
from rqa_common.dates import find_dates

Lookup = Callable[[str], Mapping[str, Any] | None]
_DATE_FACT_LEN = 10


def doc_of(clause_ver_id: str) -> str | None:
    try:
        clause_key, _ = ids.split_clause_ver_id(clause_ver_id)
    except Exception:  # an id the agent made up: no document, never a hit
        return None
    return ids.split_clause_key(clause_key)[1]


def hit(clause_ver_id: str, g: Mapping[str, Any], lookup: Lookup) -> bool:
    doc = g.get("doc")
    if not doc or doc_of(clause_ver_id) != doc:
        return False
    if locator(g) == LOCATOR_DOC_META:
        return True
    record = lookup(clause_ver_id)
    return record is not None and contains(str(g["quote"]), record)


def golds(item: Mapping[str, Any], lenient: bool) -> list[Mapping[str, Any]]:
    out = list(item.get("gold") or [])
    if lenient:
        out += list(item.get("alt_gold") or [])
    return out


def clause_golds(item: Mapping[str, Any], lenient: bool = False) -> list[Mapping[str, Any]]:
    return [g for g in golds(item, lenient) if locator(g) == LOCATOR_CLAUSE]


def any_hit(cvids: Iterable[str], gs: Sequence[Mapping[str, Any]], lookup: Lookup) -> bool:
    return any(hit(c, g, lookup) for c in cvids for g in gs)


def _docs(gs: Iterable[Mapping[str, Any]]) -> set[str]:
    return {str(g["doc"]) for g in gs if g.get("doc")}


def fact_in_answer(fact: str, answer: str) -> bool:
    """A YYYY-MM-DD fact matches a date in the answer read by rqa_common.dates (any written
    form); any other fact is a substring after `norm`."""
    if len(fact) == _DATE_FACT_LEN and fact[4] == "-" and fact[7] == "-":
        return fact in {f.value for f in find_dates(answer) if f.value}
    return norm(fact) in norm(answer)


def refused(actual: Mapping[str, Any]) -> bool:
    return bool(actual.get("cannot_answer")) and not actual.get("error")


@dataclass(frozen=True)
class ItemScores:
    """Per-item values (`app.eval_item.scores`)."""

    answerable: bool
    clause: bool
    r5_strict: bool | None = None
    r5_lenient: bool | None = None
    r5_all: bool | None = None
    doc5: bool | None = None
    cite_n: int = 0
    cite_hits_strict: int = 0
    cite_hits_lenient: int = 0
    gold_cited: bool | None = None
    cannot_answer: bool = False
    reason_match: bool | None = None
    fact_match: bool | None = None
    filter_loss: bool | None = None
    r10_strict: bool | None = None
    r10_lenient: bool | None = None
    mrr10_strict: float | None = None
    mrr10_lenient: float | None = None
    cand_strict: bool | None = None
    cand_lenient: bool | None = None
    n_candidates: int | None = None
    clause_key_ok: bool | None = None
    correctness: int | None = None
    groundedness: int | None = None
    judged: bool = False
    error: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ItemScores:
        """Back from `app.eval_item.scores` (other keys such as `grade` are ignored)."""
        names = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in names})


def reciprocal_rank(
    ranked: Sequence[str], gs: Sequence[Mapping[str, Any]], lookup: Lookup
) -> float:
    """1 / rank of the first clause that hits a gold (0 when none)."""
    for rank, cvid in enumerate(ranked, start=1):
        if any_hit([cvid], gs, lookup):
            return round(1.0 / rank, 4)
    return 0.0


def clause_key_of(clause_ver_id: str) -> str | None:
    try:
        return ids.split_clause_ver_id(clause_ver_id)[0]
    except Exception:  # an id the agent made up
        return None


def _ranked_scores(
    item: Mapping[str, Any], actual: Mapping[str, Any], lookup: Lookup, error: bool
) -> dict[str, Any]:
    """Q16 per-item retrieval values; empty when the item has no clause gold."""
    if not clause_golds(item):
        return {}
    strict, lenient = clause_golds(item), clause_golds(item, True)
    out: dict[str, Any] = {}
    if "top10" in actual or error:
        top10 = [] if error else [str(c) for c in actual.get("top10") or []]
        out["r10_strict"] = any_hit(top10, strict, lookup)
        out["r10_lenient"] = any_hit(top10, lenient, lookup)
        out["mrr10_strict"] = reciprocal_rank(top10, strict, lookup)
        out["mrr10_lenient"] = reciprocal_rank(top10, lenient, lookup)
    if "candidates" in actual or error:
        cands = [] if error else [str(c) for c in actual.get("candidates") or []]
        out["cand_strict"] = any_hit(cands, strict, lookup)
        out["cand_lenient"] = any_hit(cands, lenient, lookup)
        out["n_candidates"] = len(cands)
    keys = {str(g.get("clause_key")) for g in strict if g.get("clause_key")}
    cites = [] if error else [str(c["clause_ver_id"]) for c in actual.get("citations") or []]
    out["clause_key_ok"] = bool(keys) and any(clause_key_of(c) in keys for c in cites)
    return out


def score_item(
    item: Mapping[str, Any],
    actual: Mapping[str, Any],
    lookup: Lookup,
    grade: Mapping[str, Any] | None = None,
) -> ItemScores:
    """Code scores of one item; `grade` = {correctness, groundedness} when the judge ran."""
    answerable = item.get("type") != NO_ANSWER
    cannot = refused(actual)
    if not answerable:
        reason = item.get("expected_reason")
        return ItemScores(
            answerable=False,
            clause=False,
            cannot_answer=cannot,
            reason_match=(actual.get("cannot_answer_reason") == reason) if reason else None,
        )
    error = bool(actual.get("error"))
    top5 = [] if error else [str(c) for c in actual.get("top5") or []]
    cites = [] if error else [str(c["clause_ver_id"]) for c in actual.get("citations") or []]
    strict, lenient = golds(item, False), golds(item, True)
    clause = bool(clause_golds(item))
    r5_all = None
    if clause:
        r5_all = all(
            any_hit(top5, [g for g in strict if g.get("doc") == d], lookup) for d in _docs(strict)
        )
    facts = [str(f) for f in item.get("expected_facts") or []]
    answer = "" if error else str(actual.get("answer") or "")
    correctness = groundedness = None
    judged = False
    if grade is not None:
        correctness, groundedness, judged = (
            grade.get("correctness"),
            grade.get("groundedness"),
            True,
        )
    if cannot or error:
        correctness, groundedness = 0, None
    return ItemScores(
        answerable=True,
        clause=clause,
        r5_strict=any_hit(top5, clause_golds(item), lookup) if clause else None,
        r5_lenient=any_hit(top5, clause_golds(item, True), lookup) if clause else None,
        r5_all=r5_all,
        doc5=bool({doc_of(c) for c in top5} & _docs(strict)),
        cite_n=len(cites),
        cite_hits_strict=sum(1 for c in cites if any_hit([c], strict, lookup)),
        cite_hits_lenient=sum(1 for c in cites if any_hit([c], lenient, lookup)),
        gold_cited=(not cannot) and any_hit(cites, strict, lookup),
        cannot_answer=cannot,
        fact_match=all(fact_in_answer(f, answer) for f in facts) if facts else None,
        filter_loss=_filter_loss(item, actual),
        **_ranked_scores(item, actual, lookup, error),
        correctness=correctness,
        groundedness=groundedness,
        judged=judged,
        error=error,
    )


def _filter_loss(item: Mapping[str, Any], actual: Mapping[str, Any]) -> bool | None:
    """GR-14: the gold agencies are not all inside the applied agency filter (null: no filter)."""
    applied = actual.get("applied_agencies")
    if not applied:
        return None
    return not set(item.get("agency") or []) <= set(applied)


def passed(scores: ItemScores) -> bool:
    if not scores.answerable:
        return scores.cannot_answer
    if not scores.gold_cited:
        return False
    if scores.judged and (scores.correctness or 0) < 1:
        return False
    return scores.fact_match is not False


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def _mean(values: Sequence[float], places: int = 4) -> float | None:
    return round(sum(values) / len(values), places) if values else None


def summarize(rows: Sequence[ItemScores], *, min_denominator: int) -> dict[str, Any]:
    """Run metrics (12-eval.md 6.1 score keys) + denominators and counts."""
    a = [s for s in rows if s.answerable]
    ac = [s for s in a if s.clause]
    n = [s for s in rows if not s.answerable]
    cites = sum(s.cite_n for s in a)
    refused_a = [s for s in a if s.cannot_answer]
    # correctness: graded answers + refused / failed items as 0, only when the judge ran at all
    graded = any(s.judged for s in a)
    corr_pool = [s for s in a if s.cannot_answer or s.error or s.judged] if graded else []
    corr_den = len(corr_pool)
    grounded = [s for s in a if s.judged and not s.cannot_answer and s.groundedness is not None]
    with_reason = [s for s in n if s.reason_match is not None]
    with_facts = [s for s in a if s.fact_match is not None]
    with_filter = [s for s in a if s.filter_loss is not None]
    r5_hits = sum(1 for s in ac if s.r5_strict)
    r10 = [s for s in ac if s.r10_strict is not None]
    cand = [s for s in ac if s.cand_strict is not None]
    keyed = [s for s in ac if s.clause_key_ok is not None]
    counts = {  # proportion metric -> [numerator, denominator] (Wilson interval, Q16)
        "r5_strict": [r5_hits, len(ac)],
        "r5_lenient": [sum(1 for s in ac if s.r5_lenient), len(ac)],
        "r5_all": [sum(1 for s in ac if s.r5_all), len(ac)],
        "doc5": [sum(1 for s in a if s.doc5), len(a)],
        "gold_cited_rate": [sum(1 for s in a if s.gold_cited), len(a)],
        "cannot_answer_acc": [
            sum(1 for s in n if s.cannot_answer) + sum(1 for s in a if not s.cannot_answer),
            len(rows),
        ],
        "refusal_recall": [sum(1 for s in n if s.cannot_answer), len(n)],
        "false_refusal": [len(refused_a), len(a)],
        "reason_match": [sum(1 for s in with_reason if s.reason_match), len(with_reason)],
        "fact_match": [sum(1 for s in with_facts if s.fact_match), len(with_facts)],
        "filter_loss": [sum(1 for s in with_filter if s.filter_loss), len(with_filter)],
        "r10_strict": [sum(1 for s in r10 if s.r10_strict), len(r10)],
        "r10_lenient": [sum(1 for s in r10 if s.r10_lenient), len(r10)],
        "cand_recall_strict": [sum(1 for s in cand if s.cand_strict), len(cand)],
        "cand_recall_lenient": [sum(1 for s in cand if s.cand_lenient), len(cand)],
        "clause_key_acc": [sum(1 for s in keyed if s.clause_key_ok), len(keyed)],
    }
    metrics: dict[str, Any] = {
        "r5_strict": _ratio(r5_hits, len(ac)),
        "r5_lenient": _ratio(sum(1 for s in ac if s.r5_lenient), len(ac)),
        "r5_all": _ratio(sum(1 for s in ac if s.r5_all), len(ac)),
        "r5_hits": r5_hits,
        "doc5": _ratio(sum(1 for s in a if s.doc5), len(a)),
        "cite_precision_strict": _ratio(sum(s.cite_hits_strict for s in a), cites),
        "cite_precision_lenient": _ratio(sum(s.cite_hits_lenient for s in a), cites),
        "gold_cited_rate": _ratio(sum(1 for s in a if s.gold_cited), len(a)),
        "cannot_answer_acc": _ratio(
            sum(1 for s in n if s.cannot_answer) + sum(1 for s in a if not s.cannot_answer),
            len(rows),
        ),
        "refusal_recall": _ratio(sum(1 for s in n if s.cannot_answer), len(n)),
        "false_refusal": _ratio(len(refused_a), len(a)),
        "reason_match": _ratio(sum(1 for s in with_reason if s.reason_match), len(with_reason)),
        "fact_match": _ratio(sum(1 for s in with_facts if s.fact_match), len(with_facts)),
        "filter_loss": _ratio(sum(1 for s in with_filter if s.filter_loss), len(with_filter)),
        "correctness_mean": _ratio(sum(int(s.correctness or 0) for s in corr_pool), corr_den),
        "groundedness_mean": _ratio(sum(int(s.groundedness or 0) for s in grounded), len(grounded)),
        "r10_strict": _ratio(*counts["r10_strict"]),
        "r10_lenient": _ratio(*counts["r10_lenient"]),
        "mrr10_strict": _mean([float(s.mrr10_strict or 0) for s in r10]),
        "mrr10_lenient": _mean([float(s.mrr10_lenient or 0) for s in r10]),
        "cand_recall_strict": _ratio(*counts["cand_recall_strict"]),
        "cand_recall_lenient": _ratio(*counts["cand_recall_lenient"]),
        "candidates_mean": _mean([float(s.n_candidates or 0) for s in cand], 2),
        "clause_key_acc": _ratio(*counts["clause_key_acc"]),
        "n_items": len(rows),
        "n_answerable": len(a),
        "n_clause": len(ac),
        "n_no_answer": len(n),
        "denominators": {
            "r5": len(ac),
            "doc5": len(a),
            "cite": cites,
            "answerable": len(a),
            "no_answer": len(n),
            "reason": len(with_reason),
            "fact": len(with_facts),
            "filter": len(with_filter),
            "correctness": corr_den,
            "groundedness": len(grounded),
            "r10": len(r10),
            "cand": len(cand),
            "clause_key": len(keyed),
        },
        "counts": counts,
        "reference_only": len(ac) < min_denominator,
    }
    return metrics


def router_recall(expected: Sequence[str] | None, called: Sequence[str] | None) -> float | None:
    """Expected tool set recall of one item (12-eval.md 6.1 `router_ok`, D-070, Q12).

    None when the golden item has no `expected_tools`; tools the router LLM called (code calls do
    not count) over the expected set.
    """
    want = set(expected or [])
    if not want:
        return None
    return len(want & set(called or [])) / len(want)


def router_summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Run metrics over the items with `expected_tools`: mean recall, share of `router_ok`, n."""
    values = [float(r["scores"]["router_recall"]) for r in rows
              if r["scores"].get("router_recall") is not None]  # fmt: skip
    ok = [r for r in rows if r.get("router_ok") is not None]
    return {
        "router_recall": round(sum(values) / len(values), 4) if values else None,
        "router_ok_rate": _ratio(sum(1 for r in ok if r["router_ok"]), len(ok)),
        "router_n": len(values),
    }


def gate_check(
    metrics: Mapping[str, Any], gate: Mapping[str, Any], baseline: Mapping[str, Any] | None
) -> list[str]:
    """The Q17 gate values on one run (P08 computes it for the meta test; Q17 wires CI). A null
    gate metric fails (D-102)."""
    out = []
    checks = (
        ("gold_cited_rate", "<", "gold_cited_min"),
        ("refusal_recall", "<", "refusal_recall_min"),
        ("false_refusal", ">", "false_refusal_max"),
    )
    for key, op, limit_key in checks:
        value, limit = metrics.get(key), float(gate[limit_key])
        if value is None:
            out.append(key + " is null")
        elif (op == "<" and value < limit) or (op == ">" and value > limit):
            out.append(key + " " + str(value) + " " + op + " " + str(limit))
    if baseline is not None:
        drop = int(baseline.get("r5_hits") or 0) - int(metrics.get("r5_hits") or 0)
        if drop >= int(gate["r5_hit_drop"]):
            out.append("r5_hits dropped by " + str(drop))
    return out


def delta(
    metrics: Mapping[str, Any], baseline: Mapping[str, Any] | None, golden_sha: str
) -> dict[str, float] | None:
    """`summary.delta`: metric differences to the baseline; null when golden_sha differs."""
    if not baseline or baseline.get("golden_sha") != golden_sha:
        return None
    base = baseline.get("metrics") or {}
    out = {}
    for key, value in metrics.items():
        other = base.get(key)
        numbers = all(
            isinstance(v, int | float) and not isinstance(v, bool) for v in (value, other)
        )
        if numbers:
            out[key] = round(float(value) - float(other), 4)
    return out


def top_overlap(a: Sequence[str], b: Sequence[str]) -> float | None:
    """GR-17: |a & b| / |a | b| of two top-30 lists (null when both are empty)."""
    union = set(a) | set(b)
    return round(len(set(a) & set(b)) / len(union), 4) if union else None
