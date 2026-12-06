"""RqaIngest collect part (13-infra-security-ops.md 3.5 · 5.2, 06-collect-dates.md 5 · 6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Synth

from rqa_cdk.config import ContextError
from rqa_cdk.constructs import roles
from rqa_cdk.constructs.sfn_collect import ASL_FILE, definition, item_states
from rqa_cdk.stacks import ingest

FUNCTIONS = [
    "rqa-collect-browser",
    "rqa-collect-discover",
    "rqa-collect-download",
    "rqa-collect-finalize",
    "rqa-collect-reason",
    "rqa-collect-targets",
]


def _functions(s: Synth) -> dict[str, dict[str, Any]]:
    out = {}
    for res in s.resources("RqaIngest", "AWS::Lambda::Function").values():
        name = res["Properties"].get("FunctionName", "")  # BucketDeployment's handler has none
        if name.startswith("rqa-collect-"):
            out[name] = res["Properties"]
    return out


def _role(s: Synth, name: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    res = s.resources("RqaIngest")
    (logical_id,) = [
        k
        for k, v in res.items()
        if v["Type"] == "AWS::IAM::Role" and v["Properties"].get("RoleName") == name
    ]
    statements = []
    for v in res.values():
        if v["Type"] == "AWS::IAM::Policy" and {"Ref": logical_id} in v["Properties"]["Roles"]:
            statements += v["Properties"]["PolicyDocument"]["Statement"]
    return res[logical_id]["Properties"], statements


def _actions(statements: list[dict[str, Any]]) -> set[str]:
    out: set[str] = set()
    for st in statements:
        a = st["Action"]
        out |= set(a if isinstance(a, list) else [a])
    return out


def test_collect_lambdas(dev: Synth) -> None:
    fns = _functions(dev)
    assert sorted(fns) == FUNCTIONS
    for name, props in fns.items():
        if name == "rqa-collect-browser":
            continue  # container image (test_browser_lambda)
        short = name.removeprefix("rqa-collect-")
        assert props["Handler"] == "ingest.collect.handlers." + short + ".handler"
        assert props["Runtime"] == "python3.12"
        assert props["Architectures"] == ["arm64"]
        env = props["Environment"]["Variables"]
        assert env["RQA_RUNTIME_PROFILE"] == "aws"
        assert env["RQA_BUNDLE_ROOT"] == "/var/task"
        assert "RQA_COLLECTOR_CONTACT" not in env  # no context value -> not set (D-028)
        assert env["RQA_COLLECT_BROWSER"] == "on"  # phase 2: feature playwright (Q03)
    assert fns["rqa-collect-download"]["MemorySize"] == 1024
    assert fns["rqa-collect-download"]["Timeout"] == 300
    # Q01: the reason Lambda runs inside the state machine task timeout (150 s)
    assert fns["rqa-collect-reason"]["Timeout"] == 120
    assert fns["rqa-collect-reason"]["Environment"]["Variables"]["RQA_REGION"] == "ap-northeast-2"


def test_contact_comes_from_context_only(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(collector_contact="ops@example.test")
    for name, props in _functions(s).items():
        env = props["Environment"]["Variables"]
        if name == "rqa-collect-reason":  # makes no HTTP request: no User-Agent contact
            assert "RQA_COLLECTOR_CONTACT" not in env
        else:
            assert env["RQA_COLLECTOR_CONTACT"] == "ops@example.test"


def test_state_machine_definition(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(map_concurrency="3")
    machines = s.resources("RqaIngest", "AWS::StepFunctions::StateMachine").values()
    (props,) = [
        m["Properties"] for m in machines if m["Properties"]["StateMachineName"] == "rqa-collect"
    ]
    subs = props["DefinitionSubstitutions"]
    assert set(subs) == {
        "TargetsFunctionArn",
        "DiscoverFunctionArn",
        "DownloadFunctionArn",
        "FinalizeFunctionArn",
        "ReasonFunctionArn",
        "BrowserFunctionArn",
        "IngestStateMachineArn",
        "CollectStateMachineArn",
        "DataBucket",
        "OpsTopicArn",
    }
    assert "stateMachine:rqa-ingest" in json.dumps(subs["IngestStateMachineArn"])
    # Q04: itself by name (no Ref: a self reference would be a cycle) and rqa-ops by name
    assert "stateMachine:rqa-collect" in json.dumps(subs["CollectStateMachineArn"])
    refs = json.dumps(subs["CollectStateMachineArn"]).count('"Ref"')
    assert refs == json.dumps(subs["CollectStateMachineArn"]).count("AWS::Partition")
    assert ":rqa-ops" in json.dumps(subs["OpsTopicArn"])
    assert "Ref" in json.dumps(subs["DataBucket"])
    body = props["DefinitionString"]
    text = body if isinstance(body, str) else json.dumps(body)
    assert '\\"MaxConcurrency\\":3' in text or '"MaxConcurrency":3' in text
    assert json.loads(definition(3))["States"]["Download"]["MaxConcurrency"] == 3
    assert json.loads(ASL_FILE.read_text())["States"]["Download"]["MaxConcurrency"] == 5


def test_ssm_collect_sfn_arn(dev: Synth) -> None:
    names = [
        r["Properties"]["Name"] for r in dev.resources("RqaIngest", "AWS::SSM::Parameter").values()
    ]
    assert sorted(names) == ["/rqa/infra/collect_sfn_arn", "/rqa/infra/ingest_sfn_arn"]


def test_collect_lambda_role(dev: Synth) -> None:
    props, statements = _role(dev, roles.COLLECT_LAMBDA_ROLE)
    trust = props["AssumeRolePolicyDocument"]["Statement"][0]
    assert trust["Principal"] == {"Service": "lambda.amazonaws.com"}
    assert "aws:SourceAccount" in json.dumps(trust["Condition"])
    actions = _actions(statements)
    assert {
        "s3:GetObject",
        "s3:PutObject",
        "dynamodb:PutItem",
        "dynamodb:ConditionCheckItem",
        "secretsmanager:GetSecretValue",
        "kms:Decrypt",
    } <= actions
    assert not any(a.startswith(("s3:Delete", "dynamodb:Delete", "dynamodb:Scan")) for a in actions)
    text = json.dumps(statements)
    for prefix in ("raw/*", "staging/crawl/*", "manifests/*"):
        assert prefix in text
    assert "review/*" not in text  # only the Q02 sub-prefix, write only (D-073)
    review = [s for s in statements if "review/same_label/*" in json.dumps(s)]
    assert len(review) == 1
    assert review[0]["Action"] == "s3:PutObject"


def test_collect_reason_role(dev: Synth) -> None:
    props, statements = _role(dev, roles.COLLECT_REASON_ROLE)
    assert props["AssumeRolePolicyDocument"]["Statement"][0]["Principal"] == {
        "Service": "lambda.amazonaws.com"
    }
    actions = _actions(statements)
    assert actions == {
        "s3:GetObject",
        "dynamodb:GetItem",
        "dynamodb:UpdateItem",
        "ssm:GetParameter",
        "bedrock:InvokeModel",
        "kms:Decrypt",
        "kms:GenerateDataKey",
        "logs:CreateLogStream",
        "logs:PutLogEvents",
    }
    text = json.dumps(statements)
    assert "parameter/rqa/models/reason" in text
    assert "inference-profile/global.anthropic" in text
    assert "secretsmanager" not in text  # no secret, no Aurora (D-102)
    assert "rds-data" not in text


def test_collect_sfn_role(dev: Synth) -> None:
    props, statements = _role(dev, roles.COLLECT_SFN_ROLE)
    assert props["AssumeRolePolicyDocument"]["Statement"][0]["Principal"] == {
        "Service": "states.amazonaws.com"
    }
    assert _actions(statements) == {
        "lambda:InvokeFunction",
        "states:StartExecution",
        "states:DescribeExecution",
        "states:StopExecution",
        "events:PutTargets",
        "events:PutRule",
        "events:DescribeRule",
        # Q04 (06 14.1): ItemReader / ResultWriter on staging/crawl/, the ops topic
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListMultipartUploadParts",
        "s3:AbortMultipartUpload",
        "kms:Decrypt",
        "kms:GenerateDataKey",
        "sns:Publish",
        *roles.SFN_OBSERVE_ACTIONS,  # Q18: execution logs and X-Ray
    }
    text = json.dumps(statements)
    assert "StepFunctionsGetEventsForStepFunctionsExecutionRule" in text
    assert "execution:rqa-collect:*" in text  # Distributed Map children
    s3 = [st for st in statements if "s3:PutObject" in st["Action"]]
    assert len(s3) == 1
    assert "staging/crawl/*" in json.dumps(s3[0]["Resource"])
    assert "raw/" not in json.dumps(s3[0]["Resource"])
    assert ":rqa-ops" in text


def _schedules(s: Synth) -> list[dict[str, Any]]:
    return [r["Properties"] for r in s.resources("RqaIngest", "AWS::Scheduler::Schedule").values()]


def test_schedule_is_synthesized_disabled(dev: Synth) -> None:
    (props,) = _schedules(dev)
    assert props["Name"] == "rqa-collect-daily"
    assert props["State"] == "DISABLED"  # H-43: people turn it on after the cost is measured
    assert props["ScheduleExpressionTimezone"] == "Asia/Seoul"
    assert props["ScheduleExpression"].startswith("cron(")
    assert props["FlexibleTimeWindow"] == {"Mode": "OFF"}
    target = props["Target"]
    assert target["RetryPolicy"]["MaximumRetryAttempts"] == 2
    assert json.loads(target["Input"]) == {
        "trigger": "schedule",
        "scheduled_time": "<aws.scheduler.scheduled-time>",
    }
    assert "CollectSfn" in json.dumps(target["Arn"])


def test_schedule_is_disabled_in_every_profile(prodlike: Synth) -> None:
    assert [p["State"] for p in _schedules(prodlike)] == ["DISABLED"]


def test_scheduler_role_starts_only_the_collect_machine(dev: Synth) -> None:
    props, statements = _role(dev, "rqa-scheduler")
    trust = props["AssumeRolePolicyDocument"]["Statement"][0]
    assert trust["Principal"] == {"Service": "scheduler.amazonaws.com"}
    assert "schedule/default/rqa-collect-daily" in json.dumps(trust["Condition"])
    assert "aws:SourceAccount" in json.dumps(trust["Condition"])
    assert _actions(statements) == {"states:StartExecution"}
    (st,) = statements
    assert "CollectSfn" in json.dumps(st["Resource"])


def test_schedule_follows_the_feature(synth) -> None:  # type: ignore[no-untyped-def]
    assert _schedules(synth(features="-scheduler")) == []
    assert _schedules(synth(phase="1")) == []


def test_feature_off_or_layer_off(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(phase="1", features="-collect_sfn,-ingest_sfn,-glue_load")
    s.template("RqaIngest").resource_count_is("AWS::Lambda::Function", 0)
    assert "RqaIngest" not in synth(layers="base,aurora").stack_ids()


def test_missing_bundle_stops_synth(tmp_path: Path) -> None:
    with pytest.raises(ContextError, match="make build-lambdas"):
        ingest.check_bundle(tmp_path)


def test_browser_lambda(synth) -> None:  # type: ignore[no-untyped-def]
    """Q03 (06-collect-dates.md 14.3): container arm64, same role, memory from context."""
    s = synth(collector_contact="ops@example.test")
    props = _functions(s)["rqa-collect-browser"]
    assert props["PackageType"] == "Image"
    assert "Handler" not in props
    assert props["Architectures"] == ["arm64"]
    assert (props["MemorySize"], props["Timeout"]) == (2048, ingest.BROWSER_TIMEOUT_S)
    assert props["EphemeralStorage"] == {"Size": ingest.BROWSER_EPHEMERAL_MB}
    env = props["Environment"]["Variables"]
    assert env["RQA_COLLECTOR_CONTACT"] == "ops@example.test"  # the User-Agent (D-028)
    assert "RQA_DATA_BUCKET" not in env  # renders only: no S3, no registry
    assert "RQA_REGISTRY_TABLE" not in env
    roles_of = {name: json.dumps(p["Role"]) for name, p in _functions(s).items() if "Role" in p}
    assert roles_of["rqa-collect-browser"] == roles_of["rqa-collect-download"]
    big = synth(browser_memory_mb="4096")
    assert _functions(big)["rqa-collect-browser"]["MemorySize"] == 4096
    with pytest.raises(ContextError, match="browser_memory_mb"):
        synth(browser_memory_mb="1024")


def _queue(asl: dict[str, Any]) -> dict[str, Any]:
    """The per-source line inside the Download Distributed Map child (Q04)."""
    child = asl["States"]["Download"]["ItemProcessor"]["States"]
    return dict(child["SourceQueue"]["Iterator"]["States"])


def test_harness_states_are_cut_without_a_harness() -> None:
    # Q05 states sit in the Q04 Distributed Map child, next to the browser states.
    on = _queue(json.loads(definition(5)))
    assert on["NeedsRender"]["Default"] == "NeedsAssist"
    assert on["AskHarness"]["Next"] == "DownloadDocument"
    off_text = definition(5, harness=False)
    off = _queue(json.loads(off_text))
    assert not {"NeedsAssist", "AskHarness"} & set(off)
    assert off["NeedsRender"]["Default"] == "NeedsReason"
    assert "HarnessArn" not in off_text
    assert "invokeHarness" not in off_text
    both = _queue(json.loads(definition(5, browser=False, harness=False)))
    assert both["Spacing"]["Next"] == "DownloadDocument"
    assert both["DownloadDocument"]["Next"] == "NeedsReason"
    assert set(both) == {
        "Spacing",
        "DownloadDocument",
        "NeedsReason",
        "ReasonSummary",
        "ReasonFailed",
        "Downloaded",
        "DownloadFailed",
    }
    # harness on, browser off: download goes straight to the assist choice
    no_browser = _queue(json.loads(definition(5, browser=False)))
    assert no_browser["DownloadDocument"]["Next"] == "NeedsAssist"


def test_item_states_finds_the_loop_by_name() -> None:
    nested = {"States": {"A": {"ItemProcessor": {"States": {"DownloadDocument": {}}}}}}
    assert set(item_states(nested)) == {"DownloadDocument"}
    assert item_states({"States": {"A": {"Type": "Pass"}}}) == {}


def test_browser_states_follow_the_feature(synth) -> None:  # type: ignore[no-untyped-def]
    on = json.loads(definition(5))
    queue = _queue(on)
    assert {"NeedsBrowser", "RenderPage", "NeedsRender"} <= set(queue)
    off = json.loads(definition(5, browser=False))
    queue = _queue(off)
    assert not {"NeedsBrowser", "RenderPage", "NeedsRender"} & set(queue)
    assert queue["Spacing"]["Next"] == "DownloadDocument"
    assert queue["DownloadDocument"]["Next"] == "NeedsAssist"  # Q05 states stay
    assert "BrowserFunctionArn" not in json.dumps(off)
    s = synth(features="-playwright")
    assert "rqa-collect-browser" not in _functions(s)
    for name, props in _functions(s).items():
        assert "RQA_COLLECT_BROWSER" not in props["Environment"]["Variables"], name
    machines = s.resources("RqaIngest", "AWS::StepFunctions::StateMachine").values()
    (props,) = [
        m["Properties"] for m in machines if m["Properties"]["StateMachineName"] == "rqa-collect"
    ]
    assert "BrowserFunctionArn" not in props["DefinitionSubstitutions"]
    assert "RenderPage" not in json.dumps(props["DefinitionString"])
