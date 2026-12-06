"""Q09: Guardrails G3 (`rqa-ingest-guard` in RqaAgent, `rqa-guard-lambda` in RqaIngest), the
revision topic `rqa-revision` and the state machine's notice / held states (07-parse-ingest-kb.md
17, 13-infra-security-ops.md 3.4 · 3.5 · 5.1). No AWS call."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Synth

from rqa_cdk.config import ContextError
from rqa_cdk.constructs import roles
from rqa_cdk.constructs.sfn_ingest import NOTICE_STATES, definition
from rqa_cdk.stacks import ingest


def _fns(s: Synth) -> dict[str, dict[str, Any]]:
    return {
        r["Properties"].get("FunctionName"): r["Properties"]
        for r in s.resources("RqaIngest", "AWS::Lambda::Function").values()
    }


def _statements(s: Synth, stack: str, role_name: str) -> list[dict[str, Any]]:
    res = s.resources(stack)
    (logical_id,) = [
        k
        for k, v in res.items()
        if v["Type"] == "AWS::IAM::Role" and v["Properties"].get("RoleName") == role_name
    ]
    out: list[dict[str, Any]] = []
    for v in res.values():
        if v["Type"] == "AWS::IAM::Policy" and {"Ref": logical_id} in v["Properties"]["Roles"]:
            out += v["Properties"]["PolicyDocument"]["Statement"]
    return out


def _with(statements: list[dict[str, Any]], action: str) -> list[dict[str, Any]]:
    return [st for st in statements if action in json.dumps(st["Action"])]


def _machine(s: Synth) -> dict[str, Any]:
    (props,) = [
        m["Properties"]
        for m in s.resources("RqaIngest", "AWS::StepFunctions::StateMachine").values()
        if m["Properties"]["StateMachineName"] == "rqa-ingest"
    ]
    return dict(props)


def test_ingest_guardrail_is_prompt_attack_only_standard_tier(dev: Synth) -> None:
    guards = dev.resources("RqaAgent", "AWS::Bedrock::Guardrail")  # + Q14 G1 · G2 in phase 2
    ((logical_id, g),) = [
        (k, v) for k, v in guards.items() if v["Properties"]["Name"] == "rqa-ingest-guard"
    ]
    props = g["Properties"]
    assert props["Name"] == "rqa-ingest-guard"
    content = props["ContentPolicyConfig"]
    assert content["FiltersConfig"] == [
        {"Type": "PROMPT_ATTACK", "InputStrength": "HIGH", "OutputStrength": "NONE"}
    ]
    assert content["ContentFiltersTierConfig"] == {"TierName": "STANDARD"}
    assert "guardrail-profile/apac.guardrail.v1:0" in json.dumps(props["CrossRegionConfig"])
    for absent in ("SensitiveInformationPolicyConfig", "TopicPolicyConfig", "WordPolicyConfig"):
        assert absent not in props
    versions = dev.resources("RqaAgent", "AWS::Bedrock::GuardrailVersion").values()
    assert sum(logical_id in json.dumps(v["Properties"]) for v in versions) == 1


def test_guard_lambda_on_the_parse_role_with_the_guardrail(dev: Synth) -> None:
    fns = _fns(dev)
    guard = fns["rqa-guard-lambda"]
    assert guard["Handler"] == "ingest.guard.handler.handler"
    assert guard["Runtime"] == "python3.12"
    assert guard["Architectures"] == ["arm64"]
    assert guard["Role"] == fns["rqa-parse-lambda"]["Role"]
    assert guard["Timeout"] < 240  # inside the GuardMap task timeout
    env = guard["Environment"]["Variables"]
    assert "Fn::ImportValue" in json.dumps(env["RQA_INGEST_GUARD_ID"])  # from RqaAgent
    assert "RQA_INGEST_GUARD_VERSION" in env
    parse = _statements(dev, "RqaIngest", roles.PARSE_LAMBDA_ROLE)
    (apply,) = _with(parse, "bedrock:ApplyGuardrail")
    text = json.dumps(apply["Resource"])
    assert "Fn::ImportValue" in text
    assert "guardrail-profile/apac.guardrail.v1:0" in text
    assert "staging/parse/*" in json.dumps(parse)
    assert not _with(parse, "s3:DeleteObject")


def test_revision_topic_and_publishers(dev: Synth) -> None:
    (topic,) = dev.resources("RqaIngest", "AWS::SNS::Topic").values()
    assert topic["Properties"]["TopicName"] == "rqa-revision"
    assert "alias/aws/sns" in json.dumps(topic["Properties"]["KmsMasterKeyId"])
    assert not dev.resources("RqaIngest", "AWS::SNS::Subscription")  # the email is the person's
    (policy,) = dev.resources("RqaIngest", "AWS::SNS::TopicPolicy").values()
    assert "aws:SecureTransport" in json.dumps(policy)
    sfn = _statements(dev, "RqaIngest", roles.INGEST_SFN_ROLE)
    (publish,) = _with(sfn, "sns:Publish")
    text = json.dumps(publish["Resource"])
    assert ":rqa-revision" in text
    assert ":rqa-ops" in text
    for role in (roles.PARSE_LAMBDA_ROLE, roles.MANIFEST_LAMBDA_ROLE, roles.GLUE_ROLE):
        assert not _with(_statements(dev, "RqaIngest", role), "sns:Publish"), role
    subs = _machine(dev)["DefinitionSubstitutions"]
    assert "Guard" in json.dumps(subs["GuardFunctionArn"])
    assert ":rqa-revision" in json.dumps(subs["RevisionTopicArn"])
    assert ":rqa-ops" in json.dumps(subs["OpsTopicArn"])
    lam = _with(sfn, "lambda:InvokeFunction")
    assert "Guard" in json.dumps(lam)


def test_without_sns_revision_no_topic_and_no_notice_states(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(features="-sns_revision")
    assert not s.resources("RqaIngest", "AWS::SNS::Topic")
    text = json.dumps(_machine(s)["DefinitionString"])
    for name in NOTICE_STATES:
        assert name not in text
    sfn = _statements(s, "RqaIngest", roles.INGEST_SFN_ROLE)
    (publish,) = _with(sfn, "sns:Publish")
    assert ":rqa-revision" not in json.dumps(publish["Resource"])
    states = json.loads(definition(1, notice=False))["States"]
    assert states["HasNotice"] == {
        "Type": "Pass",
        "Comment": "feature sns_revision off: no revision notice",
        "Next": "ReleaseLock",
    }
    assert set(NOTICE_STATES) <= set(json.loads(definition(1))["States"])


def test_without_ingest_guard_the_lambda_answers_off(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(features="-ingest_guard,-map_b")
    guards = s.resources("RqaAgent", "AWS::Bedrock::Guardrail").values()
    assert "rqa-ingest-guard" not in {g["Properties"]["Name"] for g in guards}
    env = _fns(s)["rqa-guard-lambda"]["Environment"]["Variables"]
    assert "RQA_INGEST_GUARD_ID" not in env
    parse = _statements(s, "RqaIngest", roles.PARSE_LAMBDA_ROLE)
    assert not _with(parse, "bedrock:ApplyGuardrail")


def test_held_notice_topic_is_the_one_rqa_observability_makes(dev: Synth) -> None:
    """Q09 names `rqa-ops` by its name-rule ARN; Q18's RqaObservability creates that topic."""
    from rqa_cdk.stacks import observability

    assert ingest.OPS_TOPIC == observability.OPS_TOPIC
    topics = dev.resources("RqaObservability", "AWS::SNS::Topic").values()
    assert [t["Properties"]["TopicName"] for t in topics] == [ingest.OPS_TOPIC]
    assert ingest.OPS_TOPIC in json.dumps(
        dev.resources("RqaIngest", "AWS::StepFunctions::StateMachine")
    )


def test_phase1_has_no_q09_resources(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(phase="1")
    assert not s.resources("RqaIngest", "AWS::SNS::Topic")
    assert not s.resources("RqaAgent", "AWS::Bedrock::Guardrail")


def test_missing_guard_bundle_stops_synth(tmp_path: Path) -> None:
    with pytest.raises(ContextError, match="guard Lambda bundle"):
        ingest.check_guard_bundle(tmp_path)
