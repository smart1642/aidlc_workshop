"""eval.ci_env (D-166): the eval job's environment from SSM /rqa/infra/* and secret ARNs, values
masked in GitHub Actions and never printed. Fake AWS callables, no AWS call."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import Any

import pytest

if sys.version_info < (3, 10):  # noqa: UP036 - make test-py39 collects every module
    pytest.skip("3.12-only tool (not Glue code)", allow_module_level=True)

from eval import ci_env as CE
from rqa_common.errors import ConfigError

REGION = "ap-northeast-2"
ARN_RO = "arn:aws:secretsmanager:ap-northeast-2:111111111111:secret:rqa/aurora-readonly-AbCdEf"
PARAMS = [
    ("/rqa/infra/data_bucket", "rqa-data-111111111111"),
    ("/rqa/infra/runtime_arn", "arn:aws:bedrock-agentcore:ap-northeast-2:111111111111:runtime/x"),
    ("/rqa/infra/not_a_setting", "v"),
]


class FakeAws:
    def __init__(self) -> None:
        self.paths: list[str] = []
        self.secrets: list[str] = []

    def __call__(self, region: str) -> tuple[Any, Any]:
        assert region == REGION
        return self.get_params, self.describe

    def get_params(self, path: str) -> list[tuple[str, str]]:
        self.paths.append(path)
        return PARAMS

    def describe(self, name: str) -> str:
        self.secrets.append(name)
        return ARN_RO if name == "rqa/aurora-readonly" else "arn:secret:" + name


def _main(tmp_path: Path, *argv: str, aws: Any = None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    old = sys.stderr
    sys.stderr = err
    try:
        code = CE.main(
            ["--region", REGION, "--out", str(tmp_path / "env"), *argv],
            out=out,
            aws=aws or FakeAws(),
        )
    finally:
        sys.stderr = old
    return code, out.getvalue(), err.getvalue()


def test_writes_infra_values_and_secret_arns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    aws = FakeAws()
    code, text, _ = _main(
        tmp_path,
        "--secret", "RQA_AURORA_READONLY_SECRET_ARN=rqa/aurora-readonly",
        "--secret", "RQA_CI_COGNITO_SECRET_ARN=rqa/ci-cognito",
        aws=aws,
    )  # fmt: skip
    assert code == 0
    assert aws.paths == ["/rqa/infra/"]
    assert aws.secrets == ["rqa/aurora-readonly", "rqa/ci-cognito"]
    lines = (tmp_path / "env").read_text(encoding="utf-8").splitlines()
    assert lines == [
        "RQA_AURORA_READONLY_SECRET_ARN=" + ARN_RO,
        "RQA_CI_COGNITO_SECRET_ARN=arn:secret:rqa/ci-cognito",
        "RQA_DATA_BUCKET=rqa-data-111111111111",
        "RQA_REGION=ap-northeast-2",
        "RQA_RUNTIME_ARN=" + PARAMS[1][1],
        "RQA_RUNTIME_PROFILE=aws",
    ]
    assert "::add-mask::" not in text
    assert "111111111111" not in text  # names only, never values
    assert "RQA_DATA_BUCKET" in text


def test_masks_every_value_in_github_actions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    code, text, _ = _main(tmp_path, "--secret", "RQA_AURORA_SECRET_ARN=rqa/aurora-logwriter")
    assert code == 0
    masks = [line for line in text.splitlines() if line.startswith("::add-mask::")]
    assert "::add-mask::rqa-data-111111111111" in masks
    assert "::add-mask::arn:secret:rqa/aurora-logwriter" in masks
    assert len(masks) == 5  # region, profile, 2 infra values, 1 secret
    # masks come before anything is written to the env file
    assert text.index("::add-mask::") < text.index("ci_env:")


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--secret", "RQA_NOPE=rqa/x"], "known RQA_ variable"),
        (["--secret", "RQA_AURORA_SECRET_ARN"], "known RQA_ variable"),
        (["--secret", "RQA_AURORA_SECRET_ARN=other/x"], "rqa/<name>"),
    ],
)
def test_bad_secret_arguments(tmp_path: Path, argv: list[str], message: str) -> None:
    code, _, err = _main(tmp_path, *argv)
    assert code == 2
    assert message in err
    assert not (tmp_path / "env").exists()


def test_bad_region_and_line_breaks() -> None:
    with pytest.raises(ConfigError, match="region"):
        CE.build_env("seoul", lambda p: [], lambda n: "", {})
    with pytest.raises(ConfigError, match="line break"):
        CE.write({"RQA_X": "a\nB=c"}, Path("unused"), actions=False, out=io.StringIO())


def test_aws_error_prints_only_its_type(tmp_path: Path) -> None:
    def boom(region: str) -> tuple[Any, Any]:
        def get_params(path: str) -> list[tuple[str, str]]:
            raise RuntimeError("AccessDenied for arn:aws:iam::111111111111:role/rqa-ci-github")

        return get_params, lambda n: ""

    code, _, err = _main(tmp_path, aws=boom)
    assert code == 2
    assert err.strip() == "ci_env: RuntimeError"


def test_infra_values_skip_unknown_keys() -> None:
    assert CE.infra_values([("/rqa/infra/odd", "v"), ("/other/x", "v")]) == {}
