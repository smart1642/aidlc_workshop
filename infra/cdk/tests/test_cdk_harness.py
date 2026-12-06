"""Q05 Harness rqa_collect_harness and its wiring into the collect state machine (06 14.4)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from conftest import Synth
from test_cdk_iam import _as_list, _check_statement, _policies_by_role

from rqa_cdk.config import ContextError
from rqa_cdk.constructs import harness as harness_construct
from rqa_cdk.constructs import roles
from rqa_cdk.models import harness_model

HARNESS_ON = {
    "layers": "base,aurora,kb,agent,ingest,web,obs,harness",
    "features": "+harness",
}


@pytest.fixture(scope="module")
def on() -> Synth:
    return Synth(**HARNESS_ON)


def _one(s: Synth, stack: str, type_: str) -> dict[str, Any]:
    (res,) = s.resources(stack, type_).values()
    return dict(res["Properties"])


def _collect_machine(s: Synth) -> dict[str, Any]:
    machines = s.resources("RqaIngest", "AWS::StepFunctions::StateMachine").values()
    (props,) = [
        m["Properties"] for m in machines if m["Properties"]["StateMachineName"] == "rqa-collect"
    ]
    return dict(props)


def _role(s: Synth, stack: str, name: str) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    resources = s.resources(stack)
    (logical_id,) = [
        k
        for k, v in resources.items()
        if v["Type"] == "AWS::IAM::Role" and v["Properties"].get("RoleName") == name
    ]
    statements = _policies_by_role(s, stack)[logical_id]
    return logical_id, resources[logical_id]["Properties"], statements


def test_harness_resource(on: Synth) -> None:
    props = _one(on, "RqaAgent", "AWS::BedrockAgentCore::Harness")
    assert props["HarnessName"] == "rqa_collect_harness"
    assert props["Tools"] == [{"Type": "agentcore_browser", "Name": "browser"}]
    assert props["AllowedTools"] == ["@browser"]  # no shell, files or web_fetch
    assert props["TimeoutSeconds"] == 600
    assert props["TimeoutSeconds"] <= 900
    assert props["MaxIterations"] == 30
    model_id, max_tokens = harness_model()
    assert props["Model"] == {"BedrockModelConfig": {"ModelId": model_id}}
    assert props["MaxTokens"] == max_tokens
    text, version = harness_construct.system_prompt()
    assert props["SystemPrompt"] == [{"Text": text}]
    assert version == "harness@1"
    assert "Memory" not in props
    assert "AuthorizerConfiguration" not in props  # IAM callers only
    assert props["Tags"]  # the common tags reach the L1 (03 4.1)


def test_context_limits_reach_the_harness() -> None:
    s = Synth(**HARNESS_ON, harness_timeout_seconds="900", harness_max_iterations="50")
    props = _one(s, "RqaAgent", "AWS::BedrockAgentCore::Harness")
    assert (props["TimeoutSeconds"], props["MaxIterations"]) == (900, 50)


def test_collect_runtime_role_has_no_data_access(on: Synth) -> None:
    _, props, statements = _role(on, "RqaAgent", roles.COLLECT_RUNTIME_ROLE)
    (trust,) = props["AssumeRolePolicyDocument"]["Statement"]
    assert trust["Principal"] == {"Service": "bedrock-agentcore.amazonaws.com"}
    assert trust["Condition"]["StringEquals"] == {"aws:SourceAccount": "111111111111"}
    actions = {a for s in statements for a in _as_list(s["Action"])}
    assert not {
        a for a in actions if a.split(":")[0] in ("s3", "dynamodb", "secretsmanager", "kms")
    }
    assert "bedrock-agentcore:InvokeAgentRuntimeCommand" not in actions
    assert "bedrock-agentcore:ConnectBrowserLiveViewStream" not in actions
    assert set(roles.BROWSER_ACTIONS) <= actions
    assert {"bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"} <= actions
    for statement in statements:
        problems = _check_statement(statement)
        stars = set(_as_list(statement["Action"])) <= set(roles.COLLECT_RUNTIME_STAR_ACTIONS)
        assert problems == [] or stars, statement
    (browser,) = [s for s in statements if "bedrock-agentcore:StartBrowserSession" in s["Action"]]
    assert ":aws:browser/*" in json.dumps(browser["Resource"])
    (metrics,) = [s for s in statements if s["Action"] == "cloudwatch:PutMetricData"]
    assert metrics["Condition"] == {"StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"}}


def test_state_machine_asks_the_harness(on: Synth) -> None:
    props = _collect_machine(on)
    subs = props["DefinitionSubstitutions"]
    assert "HarnessArn" in subs
    assert "Fn::ImportValue" in json.dumps(subs["HarnessArn"])  # RqaAgent -> RqaIngest (13 4)
    assert "AskHarness" in json.dumps(props["DefinitionString"])
    _, _, statements = _role(on, "RqaIngest", roles.COLLECT_SFN_ROLE)
    (invoke,) = [s for s in statements if "bedrock-agentcore:InvokeHarness" in s["Action"]]
    assert sorted(invoke["Action"]) == sorted(roles.INVOKE_HARNESS_ACTIONS)
    assert "Fn::ImportValue" in json.dumps(invoke["Resource"])
    for name, fn in on.resources("RqaIngest", "AWS::Lambda::Function").items():
        env = fn["Properties"].get("Environment", {}).get("Variables", {})
        fn_name = fn["Properties"].get("FunctionName", "")
        if fn_name == "rqa-collect-browser":
            # the renderer gets an allowlisted env and never asks the Harness
            assert "RQA_COLLECT_HARNESS" not in env, name
        elif fn_name.startswith("rqa-collect-"):
            assert env.get("RQA_COLLECT_HARNESS") == "on", name


def test_harness_off_is_the_default(dev: Synth) -> None:
    assert dev.resources("RqaAgent", "AWS::BedrockAgentCore::Harness") == {}
    names = {
        r["Properties"].get("RoleName")
        for r in dev.resources("RqaAgent", "AWS::IAM::Role").values()
    }
    assert roles.COLLECT_RUNTIME_ROLE not in names
    props = _collect_machine(dev)
    assert "HarnessArn" not in props["DefinitionSubstitutions"]
    assert "invokeHarness" not in json.dumps(props["DefinitionString"])
    _, _, statements = _role(dev, "RqaIngest", roles.COLLECT_SFN_ROLE)
    assert not [s for s in statements if "bedrock-agentcore:InvokeHarness" in s["Action"]]
    for fn in dev.resources("RqaIngest", "AWS::Lambda::Function").values():
        env = fn["Properties"].get("Environment", {}).get("Variables", {})
        assert "RQA_COLLECT_HARNESS" not in env


def test_harness_without_ingest_layer(synth: Callable[..., Synth]) -> None:
    s = synth(layers="base,aurora,kb,agent,web,harness", features="+harness")
    assert s.resources("RqaAgent", "AWS::BedrockAgentCore::Harness")
    assert "RqaIngest" not in s.stack_ids()


def test_harness_model_checks(tmp_path: Path) -> None:
    def write(text: str) -> Path:
        path = tmp_path / "models.yaml"
        path.write_text(text, encoding="utf-8")
        return path

    ok = write(
        "harness: {provider: bedrock, model_id: bedrock/global.x.m-1, max_tokens: 10}\n"
        "allowed: [bedrock/global.x.m-1]\n"
    )
    assert harness_model(ok) == ("global.x.m-1", 10)
    for text, message in [
        ("allowed: [a]\n", "harness"),
        ("harness: {provider: bedrock, model_id: b, max_tokens: 1}\nallowed: [a]\n", "allowed"),
        ("harness: {provider: bedrock, model_id: a}\nallowed: [a]\n", "max_tokens"),
    ]:
        with pytest.raises(ContextError, match=message):
            harness_model(write(text))


def test_changed_prompt_stops_synth(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    src = harness_construct.PROMPTS_INIT.parent
    for name in ("__init__.py", "versions.lock", "harness.md"):
        (tmp_path / name).write_bytes((src / name).read_bytes())
    (tmp_path / "harness.md").write_text("changed", encoding="utf-8")
    monkeypatch.setattr(harness_construct, "PROMPTS_INIT", tmp_path / "__init__.py")
    with pytest.raises(ContextError, match=r"harness\.md"):
        harness_construct.system_prompt()
