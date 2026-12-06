"""cd.yml and eval.yml (Q17, 13-infra-security-ops.md 9.1, 12-eval.md 9.3, D-088 · D-102).

Static checks of the workflow files: manual dispatch of `main` only, OIDC with job-level
`id-token: write`, no secret value in the file, secrets reach scripts through `env` only, one
run at a time, and the steps the baseline asks for. Running them is a person's (H-48 · H-49).
"""

from __future__ import annotations

import re
from typing import Any

import pytest
import yaml

from tests.unit.helpers import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github" / "workflows"
MANUAL = ("cd.yml", "eval.yml")
ACCOUNT_RE = re.compile(r"\b\d{12}\b")
ARN_RE = re.compile(r"arn:aws")


def _load(name: str) -> dict[Any, Any]:
    data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _triggers(data: dict[Any, Any]) -> dict[str, Any]:
    # YAML 1.1 reads the key `on` as True.
    on = data.get("on", data.get(True))
    return on if isinstance(on, dict) else {str(on): None}


def _steps(data: dict[Any, Any]) -> list[dict[str, Any]]:
    (job,) = data["jobs"].values()
    return list(job["steps"])


@pytest.mark.parametrize("name", MANUAL)
def test_manual_main_only_with_job_level_oidc(name: str) -> None:
    data = _load(name)
    assert list(_triggers(data)) == ["workflow_dispatch"]
    assert data["permissions"] == {"contents": "read"}
    assert data["concurrency"]["cancel-in-progress"] is False
    (job,) = data["jobs"].values()
    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    creds = [s for s in _steps(data) if "configure-aws-credentials" in str(s.get("uses"))]
    assert len(creds) == 1
    assert creds[0]["with"]["mask-aws-account-id"] is True
    assert str(creds[0]["with"]["role-to-assume"]).startswith("${{ secrets.")
    assert not any("aws-access-key-id" in str(s.get("with")) for s in _steps(data))


@pytest.mark.parametrize("name", MANUAL)
def test_no_values_and_no_secret_expansion_in_scripts(name: str) -> None:
    text = (WORKFLOWS / name).read_text(encoding="utf-8")
    assert not ACCOUNT_RE.search(text)
    assert not ARN_RE.search(text)
    for step in _steps(_load(name)):
        assert "${{" not in str(step.get("run", "")), step.get("name")


def test_cd_deploys_with_cdk_only_in_the_approval_environment() -> None:
    data = _load("cd.yml")
    (job,) = data["jobs"].values()
    assert job["environment"] == "rqa-deploy"
    assert job["runs-on"].endswith("-arm")
    assert job["env"]["PHASE"] == "2"
    script = "\n".join(str(s.get("run", "")) for s in _steps(data))
    assert "npx cdk deploy --all" in script
    assert "s3 sync" not in script
    for key in ("account", "allowed_accounts", "collector_contact", "alarm_email", "github_repo"):
        assert "-c " + key + "=" in script


def test_eval_runs_the_gate_on_the_runtime() -> None:
    data = _load("eval.yml")
    (job,) = data["jobs"].values()
    assert "environment" not in job  # the eval role's sub is the branch, not an environment
    script = "\n".join(str(s.get("run", "")) for s in _steps(data))
    assert "eval.run_qa --target runtime --split all --save all --yes" in script
    assert "eval.ci_env" in script
    assert "rqa/ci-cognito" in script
    assert "eval.gate" in script
    assert script.index("eval.run_qa") < script.index("eval.gate")
