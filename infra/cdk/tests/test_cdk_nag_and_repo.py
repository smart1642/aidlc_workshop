"""cdk-nag warn-only, no 12-digit account values in infra/cdk, migrations bundle (13 1.1 · 1.3)."""

from __future__ import annotations

import io
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from aws_cdk import App, Stack
from aws_cdk import aws_s3 as s3
from conftest import ACCOUNT, CDK_DIR, GITHUB_REPO, OTHER_ACCOUNT, Synth

from rqa_cdk.config import Ctx
from rqa_cdk.constructs.aurora_ddl import RQA_COMMON_FILES, build_bundle
from rqa_cdk.nag import WarnOnly, acknowledge, apply_nag

PLACEHOLDERS = {ACCOUNT, OTHER_ACCOUNT}
TWELVE_DIGITS = re.compile(r"(?<![0-9])[0-9]{12}(?![0-9])")


def _app_with_open_bucket(level: str) -> tuple[App, object]:
    app = App()
    stack = Stack(app, "S")
    s3.Bucket(stack, "B")  # no SSL policy, no access logs: AwsSolutions findings
    plugin = apply_nag(
        app,
        Ctx.from_mapping(
            {
                "account": ACCOUNT,
                "allowed_accounts": ACCOUNT,
                "github_repo": GITHUB_REPO,
                "nag_level": level,
            }
        ),
    )
    return app, plugin


def test_nag_warn_level_reports_but_synth_passes() -> None:
    app, plugin = _app_with_open_bucket("warn")
    assert isinstance(plugin, WarnOnly)
    plugin._out = io.StringIO()  # keep test output quiet
    app.synth()
    assert any("AwsSolutions-S10" in f for f in plugin.findings)


def test_nag_error_level_fails_synth() -> None:
    app, plugin = _app_with_open_bucket("error")
    assert not isinstance(plugin, WarnOnly)
    with pytest.raises(Exception, match="AwsSolutions-S10"):
        app.synth()


def test_acknowledge_needs_reason_and_rule() -> None:
    app = App()
    stack = Stack(app, "S")
    with pytest.raises(ValueError, match="reason"):
        acknowledge(stack, " ", "AwsSolutions-S1")
    with pytest.raises(ValueError, match="reason"):
        acknowledge(stack, "why")


def test_project_stacks_pass_nag_at_error_level(
    prodlike: Synth, synth: Callable[..., Synth]
) -> None:
    # Synth with nag_level=error fails on any unacknowledged finding, so building is the check.
    stacks = [
        "RqaAgent",
        "RqaData",
        "RqaIngest",
        "RqaNetwork",
        "RqaObservability",
        "RqaSecurity",
        "RqaWeb",
    ]
    assert prodlike.stack_ids() == stacks
    assert synth(nag_level="error").stack_ids() == stacks


def test_no_account_values_in_infra_cdk() -> None:
    offenders = []
    for path in CDK_DIR.rglob("*"):
        if path.is_dir() or "node_modules" in path.parts or "cdk.out" in path.parts:
            continue
        if path.suffix not in {".py", ".json", ".md", ".toml"} or path.name == "package-lock.json":
            continue
        for number in TWELVE_DIGITS.findall(path.read_text(encoding="utf-8")):
            in_tests = "tests" in path.relative_to(CDK_DIR).parts
            if number in PLACEHOLDERS and (in_tests or path.suffix == ".md"):
                continue  # documented fakes, never in app code or cdk.json
            offenders.append(f"{path.relative_to(CDK_DIR)}: {number}")
    assert offenders == []


def test_region_string_only_in_ctx_default() -> None:
    hits = []
    for path in (CDK_DIR / "rqa_cdk").rglob("*.py"):
        if "ap-northeast-" in path.read_text(encoding="utf-8"):
            hits.append(path.name)
    assert hits == ["config.py"]
    assert "ap-northeast-" not in (CDK_DIR / "app.py").read_text(encoding="utf-8")
    assert "ap-northeast-" not in (CDK_DIR / "cdk.json").read_text(encoding="utf-8")


def test_ddl_bundle_imports_without_cdk_or_pydantic(tmp_path: Path) -> None:
    bundle = build_bundle(tmp_path / "bundle")
    assert sorted(p.name for p in (bundle / "rqa_common").iterdir()) == sorted(RQA_COMMON_FILES)
    assert sorted(p.name for p in (bundle / "db" / "migrations").iterdir()) == sorted(
        p.name for p in (CDK_DIR.parents[1] / "db" / "migrations").iterdir()
    )
    code = (
        "import sys; sys.modules['aws_cdk'] = None; sys.modules['pydantic'] = None; "
        "import rqa_cdk.ddl.handler as h; print(h.migrations_dir())"
    )
    out = subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-c", code],
        cwd=bundle,
        env={"RQA_BUNDLE_ROOT": str(bundle), "PYTHONPATH": str(bundle)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == str(bundle / "db" / "migrations")
