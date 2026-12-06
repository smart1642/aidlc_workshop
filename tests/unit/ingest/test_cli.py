"""ingest/collect/cli.py: plan (local only) and start (moto) (06 6.5, 13 6.1)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ingest.collect import cli
from rqa_common.errors import ConfigError, ForbiddenError
from tests.unit.helpers import REPO_ROOT

RUN = "collect-2026-12-04"


def test_plan_writes_the_union_and_the_run_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    monkeypatch.chdir(REPO_ROOT)
    out = tmp_path / "plan"
    monkeypatch.setattr(cli, "inside", lambda p, root=None: Path(p).resolve())
    code = cli.main(
        [
            "plan",
            "--input",
            "config/s1_sample.csv",
            "--input",
            "config/golden_docs.csv",
            "--run-id",
            RUN,
            "--out",
            str(out),
        ]
    )
    assert code == 0
    printed = json.loads(capsys.readouterr().out)
    assert (printed["rows"], printed["auto"], printed["manual"]) == (64, 34, 30)
    event = json.loads((out / "input.json").read_text(encoding="utf-8"))
    assert event == {
        "run_id": RUN,
        "trigger": "manual",
        "input_csv": "manifests/input/" + RUN + ".csv",
        "start_ingest": True,
    }
    assert (out / (RUN + ".csv")).read_bytes().count(b"\n") == 65
    assert (
        cli.main(
            [
                "plan",
                "--input",
                "config/s1_sample.csv",
                "--run-id",
                RUN,
                "--out",
                str(out),
                "--no-ingest",
            ]
        )
        == 0
    )
    assert json.loads((out / "input.json").read_text(encoding="utf-8"))["start_ingest"] is False


def test_plan_errors(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("RQA_BUNDLE_ROOT", str(REPO_ROOT))
    monkeypatch.chdir(REPO_ROOT)
    assert cli.main(["plan", "--input", "config/s1_sample.csv", "--run-id", "bad id"]) == 2
    assert cli.main(["plan", "--input", "/etc/hostname", "--run-id", RUN]) == 2
    assert "outside the working folder" in capsys.readouterr().err


def test_inside(tmp_path: Path) -> None:
    assert cli.inside(Path("a/b.pdf"), tmp_path) == tmp_path.resolve() / "a/b.pdf"
    with pytest.raises(ForbiddenError):
        cli.inside(Path("../x"), tmp_path)


@pytest.mark.parametrize(
    ("ctx", "expected"),
    [
        (
            "-c account=111111111111 -c allowed_accounts=111111111111,123456789012",
            ["111111111111", "123456789012"],
        ),
        ("-c=allowed_accounts=111111111111", ["111111111111"]),
        ("-c account=111111111111", []),
        ("", []),
    ],
)
def test_allowed_accounts(ctx: str, expected: list[str]) -> None:
    assert cli.allowed_accounts({"CDK_CTX": ctx}) == expected


def test_check_account() -> None:
    env = {"CDK_CTX": "-c allowed_accounts=111111111111"}
    assert cli.check_account(lambda: "111111111111", env) == "111111111111"
    with pytest.raises(ForbiddenError):
        cli.check_account(lambda: "123456789012", env)
    with pytest.raises(ConfigError):
        cli.check_account(lambda: "111111111111", {})


def test_start_on_moto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("moto")
    import boto3

    from tests.unit.moto_aws import BUCKET, REGION, data_stack

    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "plan"
    folder.mkdir()
    (folder / (RUN + ".csv")).write_bytes(b"site_code\n")
    (folder / "input.json").write_text(
        json.dumps(
            {
                "run_id": RUN,
                "trigger": "manual",
                "input_csv": "manifests/input/" + RUN + ".csv",
                "start_ingest": True,
            }
        ),
        encoding="utf-8",
    )
    with data_stack(monkeypatch) as (_, s3):
        session = boto3.session.Session(region_name=REGION)
        sfn = session.client("stepfunctions")
        arn = sfn.create_state_machine(
            name="rqa-collect",
            roleArn="arn:aws:iam::123456789012:role/rqa-sfn-collect",
            definition=json.dumps({"StartAt": "S", "States": {"S": {"Type": "Succeed"}}}),
        )["stateMachineArn"]
        session.client("ssm").put_parameter(Name=cli.SFN_ARN_PARAM, Value=arn, Type="String")
        env: dict[str, Any] = {
            "CDK_CTX": "-c allowed_accounts=123456789012",
            "RQA_DATA_BUCKET": BUCKET,
        }
        out = cli.start(Path("plan"), session, env)
        assert out["run_id"] == RUN
        assert out["execution_arn"].endswith(":" + RUN)
        body = s3.get_object(Bucket=BUCKET, Key="manifests/input/" + RUN + ".csv")["Body"].read()
        assert body == b"site_code\n"
        with pytest.raises(ForbiddenError):
            cli.start(Path("plan"), session, {"CDK_CTX": "-c allowed_accounts=111111111111"})
