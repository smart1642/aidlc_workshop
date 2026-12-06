"""Small-set statistics of Q16 (agent-docs/design/12-eval.md 9.1 "설정 비교 검정" · "신뢰구간",
D-103): the Wilson score interval for a proportion and the exact McNemar test on paired items.

Nothing else: permutation and bootstrap tests are not used (D-103).

    uv run python -m eval.stats RUN_A RUN_B [--key r5_strict] [--out FILE]

compares two stored runs (`eval/out/{run_id}.json`) item by item on one boolean per-item score
(`scores.<key>`, or `passed`). Only items scored in both runs count. The runs must share
`golden_sha` (same golden file; same plan cache is the person's duty, 12-eval.md 4.2). With
`eval.compare.min_discordant` or fewer discordant items the verdict is "not significant" whatever
the p value (12-eval.md 9.1: 4 or fewer -> 유의하지 않음).

Exit: 0 done · 2 bad usage / configuration (golden_sha differs, unknown run, no shared item).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from eval import golden as G
from eval import runinfo, store
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, InvalidError, RqaError
from rqa_common.ids import EVAL_RUN_ID_RE


def wilson(k: int, n: int, z: float) -> tuple[float, float] | None:
    """Wilson score interval of k successes in n trials (None when n = 0)."""
    if n <= 0:
        return None
    if k < 0 or k > n:
        raise InvalidError("wilson needs 0 <= k <= n")
    p = k / n
    z2 = z * z
    den = 1 + z2 / n
    centre = (p + z2 / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / den
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p value: binomial(b + c, 0.5) on the discordant pairs."""
    if b < 0 or c < 0:
        raise InvalidError("discordant counts must not be negative")
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / float(1 << n)
    return round(min(1.0, 2 * tail), 6)


@dataclass(frozen=True)
class Paired:
    """The paired comparison of run A and run B on one per-item boolean."""

    key: str
    n_pairs: int
    both: int  # true in both
    neither: int  # false in both
    a_only: int  # b: true in A, false in B
    b_only: int  # c: false in A, true in B
    discordant: int
    p_value: float
    significant: bool
    verdict: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def paired(
    a: Mapping[str, bool], b: Mapping[str, bool], key: str, *, min_discordant: int, alpha: float
) -> Paired:
    """Items present in both maps (qid -> value). `min_discordant` or fewer discordant items is
    never significant."""
    shared = sorted(set(a) & set(b))
    both = sum(1 for q in shared if a[q] and b[q])
    neither = sum(1 for q in shared if not a[q] and not b[q])
    a_only = sum(1 for q in shared if a[q] and not b[q])
    b_only = sum(1 for q in shared if b[q] and not a[q])
    disc = a_only + b_only
    p = mcnemar_exact(a_only, b_only)
    significant = disc > min_discordant and p < alpha
    if disc <= min_discordant:
        verdict = "not_significant_few_discordant"
    elif significant:
        verdict = "a_better" if a_only > b_only else "b_better"
    else:
        verdict = "not_significant"
    return Paired(key, len(shared), both, neither, a_only, b_only, disc, p, significant, verdict)


def item_values(result: Mapping[str, Any], key: str) -> dict[str, bool]:
    """qid -> the boolean `scores.<key>` (or `passed`) of the items where it is not null."""
    out: dict[str, bool] = {}
    for row in result.get("items") or []:
        value = row.get("passed") if key == "passed" else (row.get("scores") or {}).get(key)
        if value is None:
            continue
        if not isinstance(value, bool):
            raise InvalidError("scores." + key + " is not a per-item boolean")
        out[str(row["q_id"])] = value
    return out


def compare(run_a: Mapping[str, Any], run_b: Mapping[str, Any], key: str) -> dict[str, Any]:
    """The comparison record of two stored results; ConfigError when golden_sha differs."""
    sha_a = run_a["run"]["summary"].get("golden_sha")
    sha_b = run_b["run"]["summary"].get("golden_sha")
    if sha_a != sha_b:
        raise ConfigError("golden_sha differs: compare only runs of the same golden file")
    t = thresholds()
    a, b = item_values(run_a, key), item_values(run_b, key)
    result = paired(
        a,
        b,
        key,
        min_discordant=t.get_int("eval.compare.min_discordant"),
        alpha=t.get_float("eval.compare.alpha"),
    )
    if not result.n_pairs:
        raise ConfigError("no item is scored on " + key + " in both runs")
    return {
        "run_a": run_a["run"]["run_id"],
        "run_b": run_b["run"]["run_id"],
        "golden_sha": sha_a,
        **result.to_dict(),
    }


def _load(run_id: str) -> dict[str, Any]:
    if not EVAL_RUN_ID_RE.match(run_id):
        raise InvalidError("not an eval run_id: " + run_id)
    path = store.local_path(run_id)
    if not path.exists():
        raise ConfigError("no stored run " + str(path))
    data: dict[str, Any] = runinfo.read_json(path)
    return data


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.stats")
    p.add_argument("run_a")
    p.add_argument("run_b")
    p.add_argument("--key", default="r5_strict")
    p.add_argument("--out")
    return p


def main(argv: Sequence[str] | None = None, *, out: Any = None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        result = compare(_load(args.run_a), _load(args.run_b), args.key)
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            path = G.inside(args.out)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    except RqaError as e:
        print("stats: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("stats: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    out.write(
        "stats: {key} · pairs {n_pairs} · A only {a_only} · B only {b_only} · discordant "
        "{discordant} · exact McNemar p {p_value} -> {verdict}\n".format(**result)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
