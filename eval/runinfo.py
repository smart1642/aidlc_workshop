"""Run bookkeeping shared by the evaluation scripts (agent-docs/design/12-eval.md 4.1 · 6.3).

- `git_sha()`: HEAD of the repository (`RQA_GIT_SHA` wins, e.g. in CI); `0000000` when unknown.
- `new_run_id(kind)`: `eval-{kind}-{UTC time}-{git_sha 7}` (rqa_common.ids, D-120).
- `out_dir()`: `eval/out/` (git-ignored); `RQA_EVAL_OUT` moves it (tests use a temporary folder).
- `write_json(path, data)`: UTF-8, Korean kept, keys in insertion order, newline at the end;
  refuses to overwrite (a stored run is never replaced, 12-eval.md 4.1).
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rqa_common.errors import ConfigError
from rqa_common.ids import make_eval_run_id

REPO = Path(__file__).resolve().parents[1]
UNKNOWN_SHA = "0000000"


def git_sha() -> str:
    env = os.environ.get("RQA_GIT_SHA")
    if env:
        return env
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],  # noqa: S607 - git from PATH
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return UNKNOWN_SHA
    return out.stdout.strip() or UNKNOWN_SHA


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_run_id(kind: str, now: Callable[[], datetime] = utc_now) -> str:
    return make_eval_run_id(kind, now(), git_sha())


def out_dir() -> Path:
    return Path(os.environ.get("RQA_EVAL_OUT") or REPO / "eval" / "out")


def dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n"


def write_json(path: Path, data: Any) -> Path:
    if path.exists():
        raise ConfigError(str(path) + " already exists: a stored run is never replaced")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(data), encoding="utf-8")
    return path


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigError("cannot read " + str(path) + ": " + str(e)) from e
