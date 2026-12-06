"""Environment of the evaluation job (`.github/workflows/eval.yml`, D-166).

    uv run python -m eval.ci_env --region REGION --out "$GITHUB_ENV" \
        --secret RQA_AURORA_READONLY_SECRET_ARN=rqa/aurora-readonly \
        --secret RQA_AURORA_SECRET_ARN=rqa/aurora-logwriter \
        --secret RQA_CI_COGNITO_SECRET_ARN=rqa/ci-cognito

The same values a person's `make env` gives (13-infra-security-ops.md 4 rule 3: SSM
`/rqa/infra/*` is the one source), plus the full ARNs of the secrets the job reads (the Data API
takes a secret ARN, not a name). Runs with the evaluation role `rqa-ci-github`
(`ssm:GetParametersByPath` on `/rqa/infra`, `secretsmanager:DescribeSecret` on those secrets —
never their values). Unknown `/rqa/infra/*` keys are skipped.

In GitHub Actions (`GITHUB_ACTIONS=true`) every value is masked (`::add-mask::`) before it is
written, so account IDs and ARNs never reach the public log. The values themselves are never
printed; only the variable names are.

Exit: 0 written · 2 bad usage / configuration / AWS error.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from rqa_common.config import INFRA_SSM_PREFIX, infra_env_var, setting_vars
from rqa_common.errors import ConfigError, RqaError

SECRET_NAME_RE = re.compile(r"^rqa/[a-z0-9-]+$")
EXTRA_VARS = ("RQA_CI_COGNITO_SECRET_ARN",)  # read with environ.get (eval.runtime_target)
REGION_RE = re.compile(r"^[a-z]{2}(-[a-z]+)+-\d$")


def infra_values(params: Iterable[tuple[str, str]]) -> dict[str, str]:
    """`(name, value)` of `/rqa/infra/*` -> `{RQA_…: value}` (unknown keys skipped)."""
    out = {}
    for name, value in params:
        try:
            out[infra_env_var(name)] = value
        except ConfigError:
            continue
    return out


def parse_secret_args(items: Sequence[str]) -> dict[str, str]:
    """`VAR=rqa/name` -> `{VAR: rqa/name}`; only known variables and `rqa/` names."""
    out = {}
    known = set(setting_vars()) | set(EXTRA_VARS)
    for item in items:
        var, sep, name = item.partition("=")
        if not sep or var not in known:
            raise ConfigError("--secret takes VAR=rqa/name with a known RQA_ variable: " + item)
        if not SECRET_NAME_RE.match(name):
            raise ConfigError("--secret name must look like rqa/<name>: " + item)
        out[var] = name
    return out


def build_env(
    region: str,
    get_params: Callable[[str], Iterable[tuple[str, str]]],
    describe_secret: Callable[[str], str],
    secrets: Mapping[str, str],
) -> dict[str, str]:
    """`{RQA_REGION, RQA_… from SSM, secret ARN variables}`."""
    if not REGION_RE.match(region):
        raise ConfigError("--region is not a region name: " + repr(region))
    env = {"RQA_REGION": region, "RQA_RUNTIME_PROFILE": "aws"}
    env.update(infra_values(get_params(INFRA_SSM_PREFIX)))
    for var, name in secrets.items():
        env[var] = describe_secret(name)
    return env


def write(env: Mapping[str, str], path: Path, *, actions: bool, out: Any) -> None:
    for value in env.values():
        if "\n" in value or "\r" in value:
            raise ConfigError("a value holds a line break; refusing to write it")
    if actions:
        for value in env.values():
            out.write("::add-mask::" + value + "\n")
    with path.open("a", encoding="utf-8") as f:
        for var in sorted(env):
            f.write(var + "=" + env[var] + "\n")
    out.write("ci_env: " + str(len(env)) + " variables: " + " ".join(sorted(env)) + "\n")


def _aws(region: str) -> tuple[Callable[[str], list[tuple[str, str]]], Callable[[str], str]]:
    import boto3  # pragma: no cover - AWS only (the eval job)

    ssm = boto3.client("ssm", region_name=region)  # pragma: no cover
    sm = boto3.client("secretsmanager", region_name=region)  # pragma: no cover

    def get_params(path: str) -> list[tuple[str, str]]:  # pragma: no cover
        rows = []
        for page in ssm.get_paginator("get_parameters_by_path").paginate(Path=path):
            rows += [(p["Name"], p["Value"]) for p in page["Parameters"]]
        return rows

    def describe(name: str) -> str:  # pragma: no cover
        return str(sm.describe_secret(SecretId=name)["ARN"])

    return get_params, describe  # pragma: no cover


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.ci_env")
    p.add_argument("--region", required=True)
    p.add_argument("--out", required=True, help="file to append VAR=value lines ($GITHUB_ENV)")
    p.add_argument("--secret", action="append", default=[], help="VAR=rqa/name (repeat)")
    return p


def main(
    argv: Sequence[str] | None = None,
    *,
    out: Any = None,
    aws: Callable[[str], tuple[Any, Any]] | None = None,
) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        secrets = parse_secret_args(args.secret)
        get_params, describe = (aws or _aws)(args.region)
        env = build_env(args.region, get_params, describe, secrets)
        actions = os.environ.get("GITHUB_ACTIONS") == "true"
        write(env, Path(args.out), actions=actions, out=out)
    except RqaError as e:
        print("ci_env: " + e.code.value + ": " + str(e), file=sys.stderr)
        return 2
    except Exception as e:
        print("ci_env: " + type(e).__name__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
