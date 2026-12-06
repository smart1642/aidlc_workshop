"""Which clause of the new version replaces which clause of the old one (07-parse-ingest-kb.md 16,
08-graph.md 4.4, GR-03, D-048 · D-127). Pure code, no model call.

1. Number: the same `clause_key` on both sides. A `stable` key (law_kr, law_cfr) is taken as is;
   a `positional` key only when the 3-gram Jaccard of the texts is at least `kg.pair_sim_min`,
   otherwise both clauses go to the pool (a moved number must not pair unrelated texts).
2. Similarity: pool pairs in descending Jaccard (ties: old position, then new position); a pair
   at or above `compare.sim_match_min` is taken when both sides are still free.
3. Ambiguous: a free new clause whose best free candidate is in
   [`compare.sim_llm_min`, `compare.sim_match_min`) is left for the model with its top
   `compare.llm_candidates` candidates (ingest/compare/classify.py decides).
4. The rest: new clauses are `added`, old clauses `deleted`.
A pool over `compare.pool_max` clauses per side skips steps 2~3 (every pool clause is added or
deleted) so one huge document cannot stall the Lambda.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from glue import abox_load as A
from glue import textsim
from rqa_common.config import Thresholds


@dataclass(frozen=True)
class Limits:
    pair_sim_min: float = 0.3
    sim_match_min: float = 0.5
    sim_llm_min: float = 0.2
    llm_candidates: int = 3
    pool_max: int = 400
    max_llm_calls: int = 200
    low_confidence: float = 0.7
    text_max_chars: int = 4000
    summary_max_chars: int = 300

    @classmethod
    def from_thresholds(cls, t: Thresholds) -> Limits:
        return cls(
            pair_sim_min=t.get_float("kg.pair_sim_min"),
            sim_match_min=t.get_float("compare.sim_match_min"),
            sim_llm_min=t.get_float("compare.sim_llm_min"),
            llm_candidates=t.get_int("compare.llm_candidates"),
            pool_max=t.get_int("compare.pool_max"),
            max_llm_calls=t.get_int("compare.max_llm_calls"),
            low_confidence=t.get_float("compare.low_confidence"),
            text_max_chars=t.get_int("compare.text_max_chars"),
            summary_max_chars=t.get_int("compare.summary_max_chars"),
        )


@dataclass(frozen=True)
class Match:
    new_key: str
    old_key: str
    method: str  # number | similarity | llm
    score: float


@dataclass
class Pairing:
    matches: list[Match] = field(default_factory=list)
    ambiguous: list[tuple[str, list[tuple[str, float]]]] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)


def _by_key(clauses: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    return {str(c["clause_key"]): c for c in clauses}


def pair_versions(
    old: Sequence[Mapping[str, Any]],
    new: Sequence[Mapping[str, Any]],
    method: str,
    stability: Mapping[str, str],
    limits: Limits,
) -> Pairing:
    """Steps 1~4 of the module docstring for one adjacent pair of final versions."""
    old_by, new_by = _by_key(old), _by_key(new)
    out = Pairing()
    pool_new: list[str] = []
    taken_old: set[str] = set()
    for c in new:
        key = str(c["clause_key"])
        o = old_by.get(key)
        if o is None:
            pool_new.append(key)
            continue
        sim = textsim.jaccard(str(o["text"]), str(c["text"]))
        if A.key_stability(method, key, stability) == A.STABLE or sim >= limits.pair_sim_min:
            out.matches.append(Match(key, key, "number", sim))
            taken_old.add(key)
        else:
            pool_new.append(key)
    pool_old = [str(c["clause_key"]) for c in old if str(c["clause_key"]) not in taken_old]
    if len(pool_new) > limits.pool_max or len(pool_old) > limits.pool_max:
        out.added, out.deleted = pool_new, pool_old
        return out
    grams_old = {k: textsim.grams(str(old_by[k]["text"])) for k in pool_old}
    grams_new = {k: textsim.grams(str(new_by[k]["text"])) for k in pool_new}
    pos_old = {k: i for i, k in enumerate(pool_old)}
    pos_new = {k: i for i, k in enumerate(pool_new)}
    scored = [
        (round(textsim.jaccard_grams(grams_new[n], grams_old[o]), 4), n, o)
        for n in pool_new
        for o in pool_old
    ]
    scored.sort(key=lambda t: (-t[0], pos_old[t[2]], pos_new[t[1]]))
    free_new, free_old = set(pool_new), set(pool_old)
    for sim, n, o in scored:
        if sim < limits.sim_match_min:
            break
        if n in free_new and o in free_old:
            out.matches.append(Match(n, o, "similarity", sim))
            free_new.discard(n)
            free_old.discard(o)
    for n in pool_new:
        if n not in free_new:
            continue
        cands = [(o, sim) for sim, nn, o in scored if nn == n and o in free_old]
        cands = [(o, sim) for o, sim in cands if sim >= limits.sim_llm_min]
        if cands:
            out.ambiguous.append((n, cands[: limits.llm_candidates]))
        else:
            out.added.append(n)
    out.deleted = [o for o in pool_old if o in free_old]
    order = {k: i for i, k in enumerate(new_by)}
    out.matches.sort(key=lambda m: order[m.new_key])
    return out
