"""CI evaluation gate (agent-docs/design/12-eval.md 9.3, EV-11, D-087 · D-102 · D-167).

    uv run python -m eval.gate --run eval/out/<run_id>.json \
        [--baseline eval/baselines/qa_all.json] [--injection FILE] [--out FILE]

Reads one stored run of `python -m eval.run_qa` (its `summary.gate_keys`, Q16), the committed
baseline (`eval.store.baseline_record`, H-143) and the injection result, and applies the gate
values `eval.gate.*` of config/thresholds.yaml:

| check | fails when |
| --- | --- |
| r@5 regression | the baseline's `r5_hits` minus this run's is `r5_hit_drop` or more |
| gold citation rate | `gold_cited_rate` < `gold_cited_min` |
| refusal recall | `refusal_recall` < `refusal_recall_min` |
| false refusal | `false_refusal` > `false_refusal_max` |
| injection set | failed cases > `promptfoo_fail_max` |

- A gate metric that is null fails (a golden-set error, e.g. no no_answer item).
- `reference_only` (|A_c| below `eval.min_denominator`): the r@5 check is left out with a warning.
- A different `golden_sha` than the baseline: the r@5 check is skipped with a warning.
- No baseline file: the gate fails with the reason (a person commits it, H-143). The run must be
  `--split all` (the gate's split) and its status `ok`.
- The injection result is the JSON of `python -m eval.injection --out` (`summary.failed`) or of
  `promptfoo eval -o` (`results.stats.failures`); without one, `gate_keys.promptfoo_fail` of the
  run (null -> fail).

Exit: 0 passed · 1 the gate failed (release on hold, the cause is a person's call) · 2 bad usage.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from eval import golden as G
from eval import metrics, store
from rqa_common.config import thresholds
from rqa_common.errors import ConfigError, RqaError

GATE_SPLIT = "all"
GATE_KEYS = ("gold_cited_min", "refusal_recall_min", "false_refusal_max", "r5_hit_drop")


@dataclass
class GateResult:
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        return {"passed": self.passed, "failures": self.failures, "warnings": self.warnings}


def gate_values() -> dict[str, float]:
    """`eval.gate.*` (thresholds() raises ConfigError on a missing key)."""
    t = thresholds()
    out = {k: float(t["eval.gate." + k]) for k in GATE_KEYS}
    out["promptfoo_fail_max"] = float(t["eval.gate.promptfoo_fail_max"])
    return out


def injection_failures(data: Mapping[str, Any]) -> int:
    """Failed cases of an injection result: eval.injection (`summary.failed`) or promptfoo
    (`results.stats.failures`)."""
    summary = data.get("summary")
    if isinstance(summary, Mapping) and isinstance(summary.get("failed"), int):
        return int(summary["failed"])
    results = data.get("results")
    stats = results.get("stats") if isinstance(results, Mapping) else None
    if isinstance(stats, Mapping) and isinstance(stats.get("failures"), int):
        return int(stats["failures"])
    raise ConfigError("injection result has neither summary.failed nor results.stats.failures")


def check(
    run: Mapping[str, Any],
    baseline: Mapping[str, Any] | None,
    *,
    gate: Mapping[str, float],
    promptfoo_fail: int | None = None,
    baseline_name: str = "eval/baselines/qa_all.json",
) -> GateResult:
    """The gate on one stored run (`{run, items, metrics}`); `promptfoo_fail` overrides the
    run's `gate_keys.promptfoo_fail`."""
    out = GateResult()
    summary = run["run"]["summary"]
    keys = dict(summary.get("gate_keys") or {})
    if not keys:
        out.failures.append("the run has no summary.gate_keys (run it with eval.run_qa of Q16+)")
        return out
    if summary.get("split") != GATE_SPLIT:
        out.failures.append(
            "the gate takes a --split all run, got split " + repr(summary.get("split"))
        )
    if summary.get("status") != "ok":
        out.failures.append("run status " + repr(summary.get("status")) + " (not ok)")
    if summary.get("fake"):
        out.warnings.append("a --fake run: fake corpus and rule model, not the deployed agent")
    # gold_cited_rate · refusal_recall · false_refusal (null fails) through the P08 function
    out.failures.extend(metrics.gate_check(keys, gate, None))
    if baseline is None:
        out.failures.append(
            "no baseline file " + baseline_name + ": the r@5 regression cannot be checked "
            "(a person commits it from a reference run, H-143)"
        )
    elif keys.get("reference_only"):
        out.warnings.append(
            "r@5 is reference only (clause items below eval.min_denominator): not gated"
        )
    elif baseline.get("golden_sha") != summary.get("golden_sha"):
        out.warnings.append(
            "baseline golden_sha "
            + str(baseline.get("golden_sha"))
            + " differs from the run's "
            + str(summary.get("golden_sha"))
            + ": r@5 regression skipped (commit a new baseline)"
        )
    else:
        base_hits = (baseline.get("metrics") or {}).get("r5_hits")
        hits = keys.get("r5_hits")
        if base_hits is None or hits is None:
            out.failures.append("r5_hits is null (run or baseline)")
        else:
            drop = int(base_hits) - int(hits)
            if drop >= int(gate["r5_hit_drop"]):
                out.failures.append(
                    "r5_hits "
                    + str(hits)
                    + " is "
                    + str(drop)
                    + " below the baseline "
                    + str(base_hits)
                )
    fails = promptfoo_fail if promptfoo_fail is not None else keys.get("promptfoo_fail")
    if fails is None:
        out.failures.append("promptfoo_fail is null (no injection result was given)")
    elif fails > gate["promptfoo_fail_max"]:
        out.failures.append("injection set: " + str(fails) + " failed case(s)")
    return out


def _read_json(path: Path, what: str) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(what + " not found: " + str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError(what + " must be a JSON object: " + str(path))
    return data


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.gate")
    p.add_argument("--run", required=True, help="stored run JSON of eval.run_qa (eval/out/…)")
    p.add_argument("--baseline", help="default eval/baselines/qa_all.json")
    p.add_argument("--injection", help="eval.injection --out JSON or promptfoo -o JSON")
    p.add_argument("--out", help="write the gate result as JSON")
    return p


def main(argv: Sequence[str] | None = None, *, out: Any = None, root: Path | None = None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        run = _read_json(G.inside(args.run, root), "run file")
        if "run" not in run or "summary" not in run["run"]:
            raise ConfigError("not a stored eval.run_qa result: " + args.run)
        if args.baseline:
            base_path = G.inside(args.baseline, root)
        else:
            base_path = store.baseline_path("qa", GATE_SPLIT)
        baseline = store.load_baseline(base_path)
        fails = None
        if args.injection:
            fails = injection_failures(_read_json(G.inside(args.injection, root), "injection"))
        result = check(
            run, baseline, gate=gate_values(), promptfoo_fail=fails, baseline_name=str(base_path)
        )
        if args.out:
            path = G.inside(args.out, root)
            path.parent.mkdir(parents=True, exist_ok=True)
            body = {"run_id": run["run"].get("run_id"), **result.to_dict()}
            path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", "utf-8")
    except RqaError as e:
        print("gate: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print("gate: " + type(e).__name__ + ": " + str(e), file=sys.stderr)
        return 2
    out.write("gate: " + str(run["run"].get("run_id")) + "\n")
    for line in result.warnings:
        out.write("  warning: " + line + "\n")
    for line in result.failures:
        out.write("  FAIL: " + line + "\n")
    out.write("gate: " + ("passed" if result.passed else "FAILED (release on hold)") + "\n")
    return 0 if result.passed else 1


if __name__ == "__main__":
    sys.exit(main())
