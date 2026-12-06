"""Collect run CLI (06-collect-dates.md 6.5).

    python -m ingest.collect.cli plan --input config/s1_sample.csv --input config/golden_docs.csv \
        --run-id collect-2026-12-04            # agents and people: local files only, no AWS
    python -m ingest.collect.cli start --plan build/collect/collect-2026-12-04   # PEOPLE ONLY

`plan` writes `{out}/{run_id}.csv` (the union input, 4.4) and `{out}/input.json` (the state
machine input) and prints the target counts. `start` checks the caller account against
`allowed_accounts` of CDK_CTX (13 6.1, the same place `make` and CDK read) before it uploads the
CSV to manifests/input/{run_id}.csv and starts `rqa-collect` with execution name = run_id.
Agents never run `start` (AGENTS.md 7 "AWS").
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # `python ingest/collect/cli.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ingest.collect.config import load_sources
from ingest.collect.targets import build_targets, plan_counts, read_rows, rows_csv, union_rows
from rqa_common import ids
from rqa_common.config import bundle_path, infra_ssm_name
from rqa_common.errors import ConfigError, ForbiddenError, RqaError

SFN_ARN_PARAM = "/rqa/infra/collect_sfn_arn"
TARGETS = "config/targets_public.csv"


def inside(path: Path, root: Path | None = None) -> Path:
    """`path` resolved; it must be inside the working folder (AGENTS.md 2)."""
    base = (root or Path.cwd()).resolve()
    full = (base / path).resolve()
    if full != base and base not in full.parents:
        raise ForbiddenError("path is outside the working folder: " + str(path))
    return full


def allowed_accounts(env: Mapping[str, str] | None = None) -> list[str]:
    """`-c allowed_accounts=a,b` in CDK_CTX (13 6.1)."""
    env = os.environ if env is None else env
    words = shlex.split(env.get("CDK_CTX", ""))
    for i, word in enumerate(words):
        value = word[3:] if word.startswith("-c=") else word
        if word == "-c" and i + 1 < len(words):
            value = words[i + 1]
        if value.startswith("allowed_accounts="):
            return [a for a in value.split("=", 1)[1].split(",") if a]
    return []


def check_account(caller: Callable[[], str], env: Mapping[str, str] | None = None) -> str:
    """The caller's account, if it is in allowed_accounts; otherwise ForbiddenError."""
    allowed = allowed_accounts(env)
    if not allowed:
        raise ConfigError("CDK_CTX has no allowed_accounts (13-infra-security-ops.md 6.1)")
    account = caller()
    if account not in allowed:
        raise ForbiddenError("the caller account is not in allowed_accounts")
    return account


def plan(
    inputs: Sequence[Path],
    run_id: str,
    out: Path,
    *,
    start_ingest: bool = True,
    browser: bool = False,
) -> dict[str, Any]:
    ids.check("run_id", run_id)
    targets = read_rows(bundle_path(TARGETS).read_bytes())
    rows = union_rows(targets, *(read_rows(inside(p).read_bytes()) for p in inputs))
    counts = plan_counts(build_targets(load_sources(), rows, browser=browser))
    folder = inside(out)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (run_id + ".csv")).write_bytes(rows_csv(rows))
    event = {
        "run_id": run_id,
        "trigger": "manual",
        "input_csv": "manifests/input/" + run_id + ".csv",
        "start_ingest": start_ingest,
    }
    (folder / "input.json").write_text(
        json.dumps(event, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"run_id": run_id, "out": str(out), **counts}


def _session() -> Any:
    import boto3

    return boto3.session.Session()


def start(
    folder: Path, session: Any = None, env: Mapping[str, str] | None = None
) -> dict[str, Any]:
    """PEOPLE ONLY. Account check -> upload the input CSV -> StartExecution(name = run_id)."""
    env = os.environ if env is None else env
    session = session or _session()
    check_account(lambda: str(session.client("sts").get_caller_identity()["Account"]), env)
    base = inside(folder)
    event = json.loads((base / "input.json").read_text(encoding="utf-8"))
    run_id = ids.check("run_id", str(event["run_id"]))
    ssm = session.client("ssm")
    bucket = (
        env.get("RQA_DATA_BUCKET")
        or ssm.get_parameter(Name=infra_ssm_name("RQA_DATA_BUCKET"))["Parameter"]["Value"]
    )
    arn = ssm.get_parameter(Name=SFN_ARN_PARAM)["Parameter"]["Value"]
    session.client("s3").put_object(
        Bucket=bucket,
        Key=event["input_csv"],
        Body=(base / (run_id + ".csv")).read_bytes(),
        ContentType="text/csv",
    )
    resp = session.client("stepfunctions").start_execution(
        stateMachineArn=arn, name=run_id, input=json.dumps(event, ensure_ascii=False)
    )
    return {"run_id": run_id, "execution_arn": resp["executionArn"]}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="collect run CLI (06-collect-dates.md 6.5)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="union input CSV + run input JSON, local only")
    p.add_argument("--input", action="append", type=Path, required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--out", type=Path, help="default build/collect/{run_id}")
    p.add_argument(
        "--no-ingest",
        action="store_true",
        help="start_ingest=false (before rqa-ingest exists, P05)",
    )
    p.add_argument(
        "--browser",
        action="store_true",
        help="count browser rows as automatic (feature playwright deployed, Q03)",
    )
    s = sub.add_parser("start", help="PEOPLE ONLY: upload and start rqa-collect")
    s.add_argument("--plan", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "plan":
            out = args.out or Path("build/collect") / args.run_id
            result = plan(
                args.input,
                args.run_id,
                out,
                start_ingest=not args.no_ingest,
                browser=args.browser,
            )
        else:
            result = start(args.plan)
    except (RqaError, OSError, KeyError) as e:
        print("collect: " + str(e), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
