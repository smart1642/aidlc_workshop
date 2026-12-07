"""RqaWeb synth (11-web.md 6 · 14, 13-infra-security-ops.md 3.6): Function URL AWS_IAM +
RESPONSE_STREAM with both CloudFront permissions, `/api/*` behavior, security headers, no custom
error responses, no RQA_AUTH_MODE, CognitoCallback, /config.json deployment, SSM web_url."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Synth

from rqa_cdk import naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.stacks import web
from rqa_cdk.stacks.web import content_security_policy

CACHING_DISABLED = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
ALL_VIEWER_EXCEPT_HOST = "b689b0a8-53d0-40ab-baf2-68738e2966ac"


def _one(s: Synth, kind: str) -> dict[str, Any]:
    found = s.resources("RqaWeb", kind)
    assert len(found) == 1, (kind, list(found))
    return next(iter(found.values()))["Properties"]


def _distribution(s: Synth) -> dict[str, Any]:
    return _one(s, "AWS::CloudFront::Distribution")["DistributionConfig"]


def test_function_url_iam_streaming_and_both_permissions(dev: Synth) -> None:
    url = _one(dev, "AWS::Lambda::Url")
    assert url["AuthType"] == "AWS_IAM"
    assert url["InvokeMode"] == "RESPONSE_STREAM"
    perms = [p["Properties"] for p in dev.resources("RqaWeb", "AWS::Lambda::Permission").values()]
    cloudfront = [p for p in perms if p["Principal"] == "cloudfront.amazonaws.com"]
    actions = sorted(p["Action"] for p in cloudfront)
    assert actions == ["lambda:InvokeFunction", "lambda:InvokeFunctionUrl"]
    for p in cloudfront:
        assert "SourceArn" in p
        assert "Distribution" in json.dumps(p["SourceArn"])


def test_web_api_lambda(dev: Synth) -> None:
    functions = dev.resources("RqaWeb", "AWS::Lambda::Function")
    api = [
        f["Properties"]
        for f in functions.values()
        if f["Properties"].get("FunctionName") == naming.WEB_API_FUNCTION
    ]
    assert len(api) == 1
    props = api[0]
    assert props["PackageType"] == "Image"
    assert props["Architectures"] == ["arm64"]
    assert props["Timeout"] == 120
    assert props["ReservedConcurrentExecutions"] == 10
    env = props["Environment"]["Variables"]
    assert "RQA_AUTH_MODE" not in env
    assert env["RQA_RUNTIME_PROFILE"] == "aws"
    assert {
        "RQA_RUNTIME_ARN",
        "RQA_COGNITO_USER_POOL_ID",
        "RQA_COGNITO_CLIENT_ID",
        "RQA_REGISTRY_TABLE",
        "RQA_AURORA_SECRET_ARN",
    } <= set(env)
    assert "Secretrqaapp" in json.dumps(env["RQA_AURORA_SECRET_ARN"])


def test_no_function_anywhere_has_rqa_auth_mode(dev: Synth) -> None:
    for stack_id in dev.stack_ids():
        assert "RQA_AUTH_MODE" not in json.dumps(dev.raw(stack_id)), stack_id


def test_api_behavior_and_no_custom_error_responses(dev: Synth) -> None:
    config = _distribution(dev)
    assert "CustomErrorResponses" not in config
    assert config["DefaultRootObject"] == "index.html"
    (api,) = config["CacheBehaviors"]
    assert api["PathPattern"] == "/api/*"
    assert api["CachePolicyId"] == CACHING_DISABLED
    assert api["OriginRequestPolicyId"] == ALL_VIEWER_EXCEPT_HOST
    assert len(api["AllowedMethods"]) == 7
    assert api["Compress"] is False
    default = config["DefaultCacheBehavior"]
    assert default["FunctionAssociations"][0]["EventType"] == "viewer-request"
    oacs = [
        o["Properties"]["OriginAccessControlConfig"]
        for o in dev.resources("RqaWeb", "AWS::CloudFront::OriginAccessControl").values()
    ]
    assert sorted(o["OriginAccessControlOriginType"] for o in oacs) == ["lambda", "s3"]
    assert all(o["SigningBehavior"] == "always" for o in oacs)


def test_security_headers(dev: Synth) -> None:
    policy = _one(dev, "AWS::CloudFront::ResponseHeadersPolicy")["ResponseHeadersPolicyConfig"]
    headers = policy["SecurityHeadersConfig"]
    csp = json.dumps(headers["ContentSecurityPolicy"]["ContentSecurityPolicy"])
    assert "cognito-idp.ap-northeast-2.amazonaws.com" in csp
    assert "frame-ancestors 'none'" in csp
    assert "auth.ap-northeast-2.amazoncognito.com" in csp
    assert headers["StrictTransportSecurity"]["AccessControlMaxAgeSec"] == 31536000
    assert headers["ContentTypeOptions"]["Override"] is True


def test_csp_text() -> None:
    assert content_security_policy("x.auth.r.amazoncognito.com", "r") == (
        "default-src 'self'; connect-src 'self' https://x.auth.r.amazoncognito.com "
        "https://cognito-idp.r.amazonaws.com; frame-ancestors 'none'"
    )


def test_spa_bucket_callback_config_and_ssm(dev: Synth) -> None:
    buckets = dev.resources("RqaWeb", "AWS::S3::Bucket")
    names = [b["Properties"].get("BucketName") for b in buckets.values()]
    assert "rqa-web-111111111111" in names
    callback = _one(dev, "Custom::CognitoCallback")
    assert callback["Url"]["Fn::Join"][1][0] == "https://"
    assert callback["ConfigHash"]
    raw = json.dumps(dev.raw("RqaWeb"))
    assert "/rqa/infra/web_url" in raw
    deployments = dev.resources("RqaWeb", "Custom::CDKBucketDeployment")
    config = [
        d["Properties"] for d in deployments.values() if d["Properties"].get("Prune") is False
    ]
    assert len(config) == 1
    assert config[0]["SystemMetadata"]["cache-control"] == "no-cache"
    assert config[0]["DistributionPaths"] == ["/config.json"]


def test_spa_assets_deployed_only_when_the_build_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "index.html").write_text("<!doctype html>", encoding="utf-8")
    monkeypatch.setattr(web, "SPA_DIST", tmp_path)
    s = Synth()
    deployments = s.resources("RqaWeb", "Custom::CDKBucketDeployment")
    assert len(deployments) == 2
    assets = [
        d["Properties"] for d in deployments.values() if d["Properties"].get("Prune") is not False
    ]
    assert assets[0]["DistributionPaths"] == ["/*"]


def test_webcfg_role_is_scoped_to_one_pool(dev: Synth) -> None:
    raw = json.dumps(dev.raw("RqaWeb"))
    assert "cognito-idp:UpdateUserPoolClient" in raw
    assert "cognito-idp:*" not in raw
    assert "bedrock-agentcore:InvokeAgentRuntime" not in raw
    assert "s3:GetObject" not in json.dumps(_role_policies(dev, "rqa-web-api"))


def _role_policies(s: Synth, role_name: str) -> list[Any]:
    resources = s.resources("RqaWeb")
    logical = [
        k
        for k, v in resources.items()
        if v["Type"] == "AWS::IAM::Role" and v["Properties"].get("RoleName") == role_name
    ]
    assert len(logical) == 1
    return [
        v["Properties"]["PolicyDocument"]
        for v in resources.values()
        if v["Type"] == "AWS::IAM::Policy"
        and {"Ref": logical[0]} in v["Properties"].get("Roles", [])
    ]


def test_web_api_role_actions(dev: Synth) -> None:
    text = json.dumps(_role_policies(dev, "rqa-web-api"))
    for action in (
        "rds-data:ExecuteStatement",
        "dynamodb:Query",
        "dynamodb:GetItem",
        "ssm:GetParameter",
        "kms:Decrypt",
        "secretsmanager:GetSecretValue",
    ):
        assert action in text
    assert "/index/*" in text
    assert "dynamodb:PutItem" not in text


def test_web_context_values(synth: Any) -> None:
    s = synth(web_reserved_concurrency=3, web_origin="https://d111111abcdef8.cloudfront.net/")
    fn = [
        f["Properties"]
        for f in s.resources("RqaWeb", "AWS::Lambda::Function").values()
        if f["Properties"].get("FunctionName") == naming.WEB_API_FUNCTION
    ]
    assert fn[0]["ReservedConcurrentExecutions"] == 3
    client = next(iter(s.resources("RqaData", "AWS::Cognito::UserPoolClient").values()))[
        "Properties"
    ]
    assert client["CallbackURLs"] == [
        "http://localhost:5173/",
        "https://d111111abcdef8.cloudfront.net/",
    ]


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("web_reserved_concurrency", -1),
        ("web_reserved_concurrency", 101),
        ("web_origin", "http://d1.cloudfront.net/"),
        ("web_origin", "https://d1.cloudfront.net"),
    ],
)
def test_web_context_errors(key: str, value: Any) -> None:
    with pytest.raises(ContextError):
        Ctx.from_mapping(
            {"account": "111111111111", "allowed_accounts": "111111111111", key: value}
        )


def test_web_layer_needs_cognito_and_runtime(synth: Any) -> None:
    assert "RqaWeb" not in synth(layers="base,aurora,kb,agent,ingest").stack_ids()
    with pytest.raises(ContextError, match="runtime"):
        synth(features="-runtime,-rerank,-guardrails,-memory")  # web_api still needs the Runtime
    with pytest.raises(ContextError, match="cognito"):
        synth(features="-cognito,-runtime,-web_api,-rerank,-guardrails,-memory")
    only_api = synth(features="-spa")
    assert only_api.resources("RqaWeb", "AWS::S3::Bucket") == {}
    assert "CacheBehaviors" not in _distribution(only_api)
