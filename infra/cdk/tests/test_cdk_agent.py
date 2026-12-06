"""RqaAgent (Runtime, SSM models) and Cognito in RqaData (13 3.3 · 3.4, 09 6 · 7 · 8, P06)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from aws_cdk import App, Stack
from conftest import ACCOUNT, GITHUB_REPO, Synth

from rqa_cdk import models, naming
from rqa_cdk.config import ContextError, Ctx
from rqa_common.models import ssm_parameter_values


def _one(s: Synth, stack_id: str, type_: str) -> dict[str, Any]:
    found = list(s.resources(stack_id, type_).values())
    assert len(found) == 1, type_
    return dict(found[0]["Properties"])


def test_runtime_properties(dev: Synth) -> None:
    props = _one(dev, "RqaAgent", "AWS::BedrockAgentCore::Runtime")
    assert props["AgentRuntimeName"] == "rqa_qa_runtime"
    assert props["NetworkConfiguration"] == {"NetworkMode": "PUBLIC"}
    assert props["ProtocolConfiguration"] == "HTTP"
    assert props["RequestHeaderConfiguration"] == {"RequestHeaderAllowlist": ["Authorization"]}
    assert props["LifecycleConfiguration"] == {
        "IdleRuntimeSessionTimeout": 900,
        "MaxLifetime": 28800,
    }
    jwt = props["AuthorizerConfiguration"]["CustomJWTAuthorizer"]
    assert "UserPoolSpaClient" in json.dumps(jwt["AllowedClients"])
    assert "/.well-known/openid-configuration" in json.dumps(jwt["DiscoveryUrl"])
    env = props["EnvironmentVariables"]
    assert set(env) == {
        "RQA_ENV",
        "RQA_RUNTIME_PROFILE",
        "RQA_REGION",
        "RQA_KB_ID",
        "RQA_AURORA_CLUSTER_ARN",
        "RQA_AURORA_SECRET_ARN",
        "RQA_AURORA_READONLY_SECRET_ARN",
        "RQA_AURORA_DATABASE",
        "RQA_LOG_LEVEL",
        "RQA_RERANK_REGION",  # phase 2 default: Q11 rerank is on (D-130)
        "RQA_RERANK_MODEL_ARN",
        "RQA_GUARDRAIL_INPUT_ID",  # phase 2 default: Q14 guardrails and memory are on (D-144)
        "RQA_GUARDRAIL_INPUT_VERSION",
        "RQA_GUARDRAIL_OUTPUT_ID",
        "RQA_GUARDRAIL_OUTPUT_VERSION",
        "RQA_MEMORY_ID",
        "RQA_MEMORY_CLIENT_IDS",
    }
    assert env["RQA_RUNTIME_PROFILE"] == "aws"
    assert "logwriter" in json.dumps(env["RQA_AURORA_SECRET_ARN"])
    assert "readonly" in json.dumps(env["RQA_AURORA_READONLY_SECRET_ARN"])
    assert "RQA_AUTH_MODE" not in env
    assert "Fn::Sub" in props["AgentRuntimeArtifact"]["ContainerConfiguration"]["ContainerUri"]


def test_runtime_context_values(synth: Any) -> None:
    s = synth(runtime_idle_seconds=600, runtime_max_lifetime_seconds=3600)
    props = _one(s, "RqaAgent", "AWS::BedrockAgentCore::Runtime")
    assert props["LifecycleConfiguration"] == {
        "IdleRuntimeSessionTimeout": 600,
        "MaxLifetime": 3600,
    }


def test_ssm_models_and_runtime_arn(dev: Synth) -> None:
    params = {
        p["Properties"]["Name"]: p["Properties"]["Value"]
        for p in dev.resources("RqaAgent", "AWS::SSM::Parameter").values()
    }
    expected = ssm_parameter_values()
    assert {k: v for k, v in params.items() if k.startswith("/rqa/models/")} == expected
    assert set(expected) == {
        "/rqa/models/" + n
        for n in (
            "query",
            "router",
            "compose",
            "grader",
            "evaluate",
            "reason",
            "compare",
            "kg_propose",
            "kg_verify",
        )
    }
    assert "/rqa/infra/runtime_arn" in params


def test_runtime_role_models_and_scope(dev: Synth) -> None:
    text = json.dumps(dev.raw("RqaAgent"))
    allowed = models.load_models()["allowed"]
    grader = models.load_models()["nodes"]["grader"]["model_id"].split("/", 1)[1]
    assert "inference-profile/" + grader not in text  # Opus is the eval script's, not the Runtime's
    assert sum(1 for m in allowed if "inference-profile/" + m.split("/", 1)[1] in text) == 2
    assert "rqa/aurora-etl" not in text
    for banned in ("temperature", "topP", "top_p"):
        assert banned not in text


def test_cognito_in_data(dev: Synth) -> None:
    pool = _one(dev, "RqaData", "AWS::Cognito::UserPool")
    assert pool["UserPoolName"] == "rqa-users"
    assert pool["AdminCreateUserConfig"]["AllowAdminCreateUserOnly"] is True
    assert pool["MfaConfiguration"] == "OPTIONAL"
    assert pool["EnabledMfas"] == ["SOFTWARE_TOKEN_MFA"]
    clients = {
        c["Properties"]["ClientName"]: dict(c["Properties"])
        for c in dev.resources("RqaData", "AWS::Cognito::UserPoolClient").values()
    }
    assert set(clients) == {"rqa-spa", "rqa-ci-m2m"}  # + the eval M2M client (Q17, phase 2)
    client = clients["rqa-spa"]
    assert client["GenerateSecret"] is False
    assert client["AllowedOAuthFlows"] == ["code"]
    assert client["CallbackURLs"] == ["http://localhost:5173/"]
    assert client["LogoutURLs"] == ["http://localhost:5173/"]
    assert client["AccessTokenValidity"] == 30
    assert client["RefreshTokenValidity"] == 480
    groups = dev.resources("RqaData", "AWS::Cognito::UserPoolGroup").values()
    ranks = {g["Properties"]["GroupName"]: g["Properties"]["Precedence"] for g in groups}
    assert ranks == {"admin": 0, "dev": 1, "reviewer": 2, "user": 3}
    domain = _one(dev, "RqaData", "AWS::Cognito::UserPoolDomain")
    assert domain["Domain"] == "rqa-dev-" + ACCOUNT[-4:]
    data = dev.stack("RqaData")
    digest = data.spa_client_config_hash  # type: ignore[attr-defined]
    assert isinstance(digest, str)
    assert len(digest) == 64


def test_cognito_domain_prefix_override_and_checks(synth: Any) -> None:
    s = synth(cognito_domain_prefix="rqa-test-login")
    assert _one(s, "RqaData", "AWS::Cognito::UserPoolDomain")["Domain"] == "rqa-test-login"
    base = {"account": ACCOUNT, "allowed_accounts": ACCOUNT, "github_repo": GITHUB_REPO}
    for bad in ("Rqa-Upper", "my-cognito-x", "-x", "a" * 64):
        with pytest.raises(ContextError, match="cognito_domain_prefix"):
            Ctx.from_mapping({**base, "cognito_domain_prefix": bad})
    for idle, life in ((30, 900), (1000, 900), (900, 99999)):
        with pytest.raises(ContextError, match="runtime"):
            Ctx.from_mapping(
                {**base, "runtime_idle_seconds": idle, "runtime_max_lifetime_seconds": life}
            )


def test_agent_layer_and_feature_switches(synth: Any) -> None:
    # phase 1 shapes: phase 2 features of the agent layer (ingest_guard) would be missing
    assert "RqaAgent" not in synth(phase="1", layers="base,aurora,kb,ingest").stack_ids()
    with pytest.raises(ContextError, match="ingest_guard"):
        synth(layers="base,aurora,kb,ingest")  # phase 2: map_b needs ingest_guard
    # RqaWeb's API (P07), Rerank (Q11), Guardrails and Memory (Q14) need the Runtime
    s = synth(features="-runtime,-web_api,-rerank,-guardrails,-memory")
    assert s.resources("RqaAgent", "AWS::BedrockAgentCore::Runtime") == {}
    assert len(s.resources("RqaAgent", "AWS::SSM::Parameter")) == len(ssm_parameter_values())
    with pytest.raises(ContextError, match="cognito"):
        synth(features="-cognito")
    with pytest.raises(ContextError, match="kb_main"):
        synth(features="-kb_main,-ingest_sfn")
    s = synth(
        features="-cognito,-runtime,-web_api,-rerank,-guardrails,-memory,-spa",
        layers="base,aurora,kb,agent,ingest",
    )
    assert s.resources("RqaData", "AWS::Cognito::UserPool") == {}


def test_runtime_model_ids_and_errors(tmp_path: Path) -> None:
    ids = models.runtime_model_ids()
    assert ids
    assert all(not m.startswith("bedrock/") for m in ids)
    bad = tmp_path / "m.yaml"
    bad.write_text("nodes: {}\n", encoding="utf-8")
    with pytest.raises(ContextError, match="allowed"):
        models.runtime_model_ids(bad)
    bad.write_text(
        "nodes:\n  query: {model_id: bedrock/x}\nallowed: [bedrock/y]\n", encoding="utf-8"
    )
    with pytest.raises(ContextError, match="not in allowed"):
        models.runtime_model_ids(bad)


def test_invoke_arns_forms() -> None:
    stack = Stack(App(), "S", env={"account": ACCOUNT, "region": "ap-northeast-2"})
    arns = [
        stack.resolve(a) for a in models.invoke_arns(stack, ["global.v.m-1", "apac.v.m-2", "v.m-3"])
    ]
    text = json.dumps(arns)
    assert "inference-profile/global.v.m-1" in text
    assert ":bedrock:::foundation-model/v.m-1" in text
    assert "inference-profile/apac.v.m-2" in text
    assert ":bedrock:*::foundation-model/v.m-2" in text
    assert "foundation-model/v.m-3" in text
    assert len(arns) == 6


def test_naming_constants() -> None:
    assert naming.USER_POOL == "rqa-users"
    assert naming.SPA_CLIENT == "rqa-spa"
    assert naming.RUNTIME_NAME.replace("_", "").isalnum()


# --- Q11 rerank (D-130) -------------------------------------------------------------------------


def _policy_statements(s: Synth) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for pol in s.resources("RqaAgent", "AWS::IAM::Policy").values():
        if "QaRuntimeRole" in json.dumps(pol["Properties"].get("Roles")):
            out.extend(pol["Properties"]["PolicyDocument"]["Statement"])
    return out


def test_rerank_feature_adds_region_condition_model_and_env(synth: Any) -> None:
    s = synth(features="+rerank")
    env = _one(s, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    assert env["RQA_RERANK_REGION"] == "ap-northeast-1"
    model_id = models.rerank_model_id()
    assert "ap-northeast-1::foundation-model/" + model_id in json.dumps(env["RQA_RERANK_MODEL_ARN"])
    stmts = _policy_statements(s)
    rerank = [st for st in stmts if st["Action"] == "bedrock:Rerank"]
    assert len(rerank) == 1
    assert rerank[0]["Resource"] == "*"
    assert rerank[0]["Condition"] == {"StringEquals": {"aws:RequestedRegion": "ap-northeast-1"}}
    invoke = [st for st in stmts if st["Action"] == "bedrock:InvokeModel"]
    assert any(model_id in json.dumps(st["Resource"]) for st in invoke)


def test_rerank_is_off_in_phase_1_and_the_region_is_a_context_value(dev: Synth, synth: Any) -> None:
    phase1 = synth(phase="1")  # phase 1 shapes name the phase (D-123)
    env = _one(phase1, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    assert "RQA_RERANK_REGION" not in env
    assert not any(st["Action"] == "bedrock:Rerank" for st in _policy_statements(phase1))
    # phase 2 (the default) turns rerank on in the default rerank region
    env = _one(dev, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    assert env["RQA_RERANK_REGION"] == "ap-northeast-1"
    assert any(st["Action"] == "bedrock:Rerank" for st in _policy_statements(dev))
    s = synth(features="+rerank", rerank_region="us-west-2")
    env = _one(s, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    assert env["RQA_RERANK_REGION"] == "us-west-2"
    with pytest.raises(ContextError, match="rerank_region"):
        synth(features="+rerank", rerank_region="tokyo")
    with pytest.raises(ContextError, match="runtime"):
        synth(features="-runtime,-web_api,+rerank")


def test_rerank_model_id_errors(tmp_path: Path) -> None:
    bad = tmp_path / "m.yaml"
    bad.write_text("nodes: {}\n", encoding="utf-8")
    with pytest.raises(ContextError, match="rerank"):
        models.rerank_model_id(bad)
    bad.write_text("rerank: {model_id: bedrock/x}\n", encoding="utf-8")
    with pytest.raises(ContextError, match="rerank"):
        models.rerank_model_id(bad)


# --- Q14 Guardrails G1 · G2 and Memory (D-142 · D-143 · D-144) -------------------------------


def _resources(s: Synth, type_: str) -> dict[str, dict[str, Any]]:
    return {k: dict(v["Properties"]) for k, v in s.resources("RqaAgent", type_).items()}


def test_guardrails_feature_makes_two_standard_guards_with_versions(synth: Any) -> None:
    # Q09's ingest guard (feature ingest_guard, map_b needs it) is a third one: off here
    s = synth(features="+guardrails,-ingest_guard,-map_b", nag_level="error")
    guards = {p["Name"]: p for p in _resources(s, "AWS::Bedrock::Guardrail").values()}
    assert set(guards) == {"rqa-input-guard", "rqa-output-guard"}
    assert len(_resources(s, "AWS::Bedrock::GuardrailVersion")) == 2
    g1, g2 = guards["rqa-input-guard"], guards["rqa-output-guard"]
    assert g1["ContentPolicyConfig"]["FiltersConfig"] == [
        {"InputStrength": "HIGH", "OutputStrength": "NONE", "Type": "PROMPT_ATTACK"}
    ]
    assert g1["ContentPolicyConfig"]["ContentFiltersTierConfig"] == {"TierName": "STANDARD"}
    pii = g1["SensitiveInformationPolicyConfig"]["PiiEntitiesConfig"]
    assert sorted((p["Type"], p["Action"]) for p in pii) == [
        ("EMAIL", "ANONYMIZE"),
        ("PHONE", "ANONYMIZE"),
    ]
    grounding = g2["ContextualGroundingPolicyConfig"]["FiltersConfig"]
    assert grounding == [{"Action": "NONE", "Enabled": True, "Threshold": 0.7, "Type": "GROUNDING"}]
    assert g2["TopicPolicyConfig"]["TopicsConfig"][0]["Type"] == "DENY"
    assert g2["TopicPolicyConfig"]["TopicsTierConfig"] == {"TierName": "STANDARD"}
    assert g2["WordPolicyConfig"] == {"ManagedWordListsConfig": [{"Type": "PROFANITY"}]}
    for guard in (g1, g2):
        profile = json.dumps(guard["CrossRegionConfig"]["GuardrailProfileArn"])
        assert "guardrail-profile/apac.guardrail.v1:0" in profile
    env = _one(s, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    for name in ("INPUT", "OUTPUT"):
        assert "GuardrailId" in json.dumps(env["RQA_GUARDRAIL_" + name + "_ID"])
        assert "Version" in json.dumps(env["RQA_GUARDRAIL_" + name + "_VERSION"])
    apply = [st for st in _policy_statements(s) if st["Action"] == "bedrock:ApplyGuardrail"]
    assert len(apply) == 1
    resources = json.dumps(apply[0]["Resource"])
    assert "InputGuard" in resources
    assert "OutputGuard" in resources
    assert "guardrail-profile/apac.guardrail.v1:0" in resources
    assert "*" not in resources


def test_memory_feature_keeps_user_preference_only(synth: Any) -> None:
    s = synth(features="+memory", nag_level="error")
    (mem,) = _resources(s, "AWS::BedrockAgentCore::Memory").values()
    assert mem["Name"] == "rqa_qa_memory"
    assert mem["EventExpiryDuration"] == 30
    kinds = [next(iter(strategy)) for strategy in mem["MemoryStrategies"]]
    assert kinds == ["UserPreferenceMemoryStrategy"]  # no SUMMARIZATION / SEMANTIC (D-084)
    env = _one(s, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    assert "MemoryId" in json.dumps(env["RQA_MEMORY_ID"])
    assert "UserPoolSpaClient" in json.dumps(env["RQA_MEMORY_CLIENT_IDS"])
    actions = {
        a
        for st in _policy_statements(s)
        for a in (st["Action"] if isinstance(st["Action"], list) else [st["Action"]])
        if a.startswith("bedrock-agentcore:") and "Event" in a
    }
    assert {"bedrock-agentcore:CreateEvent", "bedrock-agentcore:ListEvents"} <= actions
    assert not any("Delete" in a or "MemoryRecord" in a for a in actions)


def test_q14_is_off_in_phase_1_and_context_values_are_checked(dev: Synth, synth: Any) -> None:
    p1 = synth(phase="1")
    assert _resources(p1, "AWS::Bedrock::Guardrail") == {}
    assert _resources(p1, "AWS::BedrockAgentCore::Memory") == {}
    env = _one(p1, "RqaAgent", "AWS::BedrockAgentCore::Runtime")["EnvironmentVariables"]
    assert not any(k.startswith(("RQA_GUARDRAIL_", "RQA_MEMORY_")) for k in env)
    # phase 2 (the default since Q01, D-123): both guards and the memory are on
    names = {p["Name"] for p in _resources(dev, "AWS::Bedrock::Guardrail").values()}
    assert names == {"rqa-input-guard", "rqa-output-guard", "rqa-ingest-guard"}  # + Q09 G3
    assert len(_resources(dev, "AWS::BedrockAgentCore::Memory")) == 1
    s = synth(
        features="+guardrails,+memory", guardrail_profile="us.guardrail.v1:0", memory_expiry_days=90
    )
    (mem,) = _resources(s, "AWS::BedrockAgentCore::Memory").values()
    assert mem["EventExpiryDuration"] == 90
    profiles = json.dumps(list(_resources(s, "AWS::Bedrock::Guardrail").values()))
    assert "guardrail-profile/us.guardrail.v1:0" in profiles
    with pytest.raises(ContextError, match="guardrail_profile"):
        synth(features="+guardrails", guardrail_profile="apac")
    with pytest.raises(ContextError, match="memory_expiry_days"):
        synth(features="+memory", memory_expiry_days=3)
    with pytest.raises(ContextError, match="runtime"):
        synth(features="-runtime,-web_api,-rerank,-guardrails,+memory")
