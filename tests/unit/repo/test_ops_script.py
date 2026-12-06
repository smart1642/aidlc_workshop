"""scripts/ops.sh guards with a fake `aws` on PATH (no AWS call; the real targets are for people).

The script runs inside a throw-away git repository so outputs/env never touch this checkout.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.unit.helpers import REPO_ROOT

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")

ALLOWED = "111111111111"
OTHER = "123456789012"
FAKE_AWS = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_AWS_LOG"
case "$1 $2" in
  "sts get-caller-identity") echo "$FAKE_ACCOUNT" ;;
  "ssm get-parameters-by-path")
    printf '/rqa/infra/data_bucket\\trqa-data-x\\n/rqa/infra/odd_key\\tv\\n' ;;
  *) echo "unexpected aws call: $*" >&2; exit 99 ;;
esac
"""


def _run(
    tmp_path: Path, *args: str, account: str = ALLOWED, ctx: str | None = None
) -> subprocess.CompletedProcess[str]:
    root = tmp_path / "repo"
    if not root.exists():
        (root / "scripts").mkdir(parents=True)
        shutil.copy(REPO_ROOT / "scripts/ops.sh", root / "scripts/ops.sh")
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)  # noqa: S607
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        (bin_dir / "aws").write_text(FAKE_AWS, encoding="utf-8")
        (bin_dir / "aws").chmod(0o755)
    env = {
        "PATH": str(tmp_path / "bin") + os.pathsep + os.environ["PATH"],
        "HOME": str(tmp_path),
        "FAKE_ACCOUNT": account,
        "FAKE_AWS_LOG": str(tmp_path / "aws.log"),
        "OPS_PYTHON": sys.executable,
        "PYTHONPATH": str(REPO_ROOT / "common"),
    }
    if ctx is not None:
        env["CDK_CTX"] = ctx
    return subprocess.run(  # noqa: S603 - fixed script, test-only arguments
        ["bash", "scripts/ops.sh", *args],  # noqa: S607
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


CTX = f"-c account={ALLOWED} -c allowed_accounts={ALLOWED} -c env=dev -c phase=1"


def test_script_parses() -> None:
    script = str(REPO_ROOT / "scripts/ops.sh")
    subprocess.run(["bash", "-n", script], check=True)  # noqa: S603, S607


def test_unknown_target_and_missing_ctx(tmp_path: Path) -> None:
    result = _run(tmp_path, "nuke", ctx=CTX)
    assert result.returncode == 1
    assert "usage" in result.stderr
    result = _run(tmp_path, "outputs")
    assert result.returncode == 1
    assert "CDK_CTX is not set" in result.stderr


def test_other_account_stops_before_any_change(tmp_path: Path) -> None:
    result = _run(tmp_path, "deploy", account=OTHER, ctx=CTX)
    assert result.returncode == 1
    assert "not in allowed_accounts" in result.stderr
    assert OTHER not in result.stderr  # account values are not printed
    assert (tmp_path / "aws.log").read_text(encoding="utf-8").splitlines() == [
        "sts get-caller-identity --query Account --output text"
    ]


def test_ctx_without_allowed_accounts_or_other_account(tmp_path: Path) -> None:
    result = _run(tmp_path, "env", ctx="-c account=" + ALLOWED)
    assert "no allowed_accounts" in result.stderr
    ctx = f"-c account={OTHER} -c allowed_accounts={ALLOWED},{OTHER}"
    result = _run(tmp_path, "env", ctx=ctx)
    assert result.returncode == 1
    assert "account differs" in result.stderr


def test_outputs_and_env_from_ssm(tmp_path: Path) -> None:
    assert _run(tmp_path, "outputs", ctx=CTX).returncode == 0
    root = tmp_path / "repo"
    data = json.loads((root / "cdk-outputs.json").read_text(encoding="utf-8"))
    assert data == {"data_bucket": "rqa-data-x", "odd_key": "v"}
    result = _run(tmp_path, "env", ctx=CTX)
    assert result.returncode == 0, result.stderr
    lines = (root / ".env").read_text(encoding="utf-8").splitlines()
    assert "RQA_DATA_BUCKET=rqa-data-x" in lines
    assert "RQA_REGION=ap-northeast-2" in lines
    assert "# skipped unknown key odd_key" in lines


def test_down_all_refused_for_prodlike_and_user_needs_email(tmp_path: Path) -> None:
    result = _run(tmp_path, "down-all", ctx=CTX + " -c profile=prodlike")
    assert result.returncode == 1
    assert "refused for profile=prodlike" in result.stderr
    result = _run(tmp_path, "user", ctx=CTX)
    assert result.returncode == 1
    assert "RQA_USER_EMAIL" in result.stderr


def test_export_and_restore_are_guarded(tmp_path: Path) -> None:
    result = _run(tmp_path, "export", account=OTHER, ctx=CTX)
    assert result.returncode == 1
    assert "not in allowed_accounts" in result.stderr
    result = _run(tmp_path, "restore", ctx=CTX)
    assert result.returncode == 1
    assert "RQA_EXPORT_DIR" in result.stderr
    result = _run(tmp_path, "export-full", account=OTHER, ctx=CTX)  # Q18: guarded the same way
    assert result.returncode == 1
    assert "not in allowed_accounts" in result.stderr
    calls = (tmp_path / "aws.log").read_text(encoding="utf-8").splitlines()
    assert calls
    assert all(c.startswith("sts get-caller-identity") for c in calls)


def test_update_schedule_keeps_the_time_zone() -> None:
    """update-schedule replaces the whole schedule: without the time zone it falls back to UTC
    and rqa-collect-daily (Asia/Seoul, Q04) would move by nine hours."""
    text = (REPO_ROOT / "scripts/ops.sh").read_text(encoding="utf-8")
    calls = text.split("aws scheduler update-schedule")[1:]
    assert len(calls) == 2  # pause (off) and resume SCHEDULER=on
    for call in calls:
        block = call.split(">/dev/null", 1)[0]
        assert "--schedule-expression-timezone" in block
        assert "--target" in block
