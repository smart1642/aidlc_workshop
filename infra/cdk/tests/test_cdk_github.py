"""Q17: GitHub OIDC provider and roles, the CI M2M client, the Runtime JWT clients and the rerank
values of `/rqa/infra/*` (13-infra-security-ops.md 3.3 · 5.2 · 9.1, D-166 · D-168)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import ACCOUNT, GITHUB_REPO, Synth
from test_cdk_iam import _check_statement, _policies_by_role

from rqa_cdk import models, naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.constructs import roles

OIDC = "+oidc_ci"
PROVIDER_ARN = "arn:aws:iam::" + ACCOUNT + ":oidc-provider/token.actions.githubusercontent.com"


@pytest.fixture(scope="module")
def oidc() -> Synth:
    return Synth(features=OIDC + ",+rerank")


def _ctx(**raw: Any) -> Ctx:
    return Ctx.from_mapping({"account": ACCOUNT, "allowed_accounts": ACCOUNT, **raw})


def _role(s: Synth, name: str) -> tuple[str, dict[str, Any]]:
    found = [
        (k, v["Properties"])
        for k, v in s.resources("RqaSecurity", "AWS::IAM::Role").items()
        if v["Properties"].get("RoleName") == name
    ]
    assert len(found) == 1, name
    return found[0]


def _statements(s: Synth, name: str) -> list[dict[str, Any]]:
    logical_id, _ = _role(s, name)
    return _policies_by_role(s, "RqaSecurity")[logical_id]


def _actions(statement: dict[str, Any]) -> list[str]:
    action = statement["Action"]
    return action if isinstance(action, list) else [action]


# --- context -------------------------------------------------------------------------------------


def test_github_repo_is_required_only_while_oidc_ci_is_on() -> None:
    with pytest.raises(ContextError, match="github_repo"):
        _ctx()  # phase 2 is the default and turns oidc_ci on
    with pytest.raises(ContextError, match="github_repo"):
        _ctx(phase="1", features=OIDC)
    assert not _ctx(phase="2", features="-oidc_ci").feature("oidc_ci")
    c = _ctx(phase="2", github_repo=GITHUB_REPO)
    assert c.feature("oidc_ci")
    assert (c.github_repo, c.github_env, c.github_oidc_provider_arn) == (
        GITHUB_REPO,
        "rqa-deploy",
        "",
    )
    assert _ctx(phase="1").github_repo == ""  # phase 1 has no OIDC roles


@pytest.mark.parametrize(
    ("raw", "match"),
    [
        ({"github_repo": "no-slash"}, "owner/repo"),
        ({"github_repo": "-bad/repo"}, "owner/repo"),
        ({"github_repo": "owner/repo/extra"}, "owner/repo"),
        ({"github_repo": GITHUB_REPO, "github_env": "has space"}, "github_env"),
        ({"github_repo": GITHUB_REPO, "github_oidc_provider_arn": "arn:aws:iam::1:x"}, "provider"),
        (
            {
                "github_repo": GITHUB_REPO,
                "github_oidc_provider_arn": PROVIDER_ARN.replace("token.actions", "evil"),
            },
            "provider",
        ),
    ],
)
def test_bad_github_values_stop_synth(raw: dict[str, Any], match: str) -> None:
    with pytest.raises(ContextError, match=match):
        _ctx(**raw)


def test_github_values_are_taken_as_given() -> None:
    c = _ctx(
        features=OIDC,
        github_repo=" " + GITHUB_REPO + " ",
        github_env="prod.deploy_1",
        github_oidc_provider_arn=PROVIDER_ARN,
    )
    assert (c.github_repo, c.github_env, c.github_oidc_provider_arn) == (
        GITHUB_REPO,
        "prod.deploy_1",
        PROVIDER_ARN,
    )


def test_eval_model_ids(tmp_path: Path) -> None:
    ids = models.eval_model_ids()
    assert ids
    assert all(not i.startswith("bedrock/") for i in ids)
    assert len(ids) == len(set(ids))
    bad = tmp_path / "m.yaml"
    bad.write_text("nodes: {query: {model_id: bedrock/x}}\n", encoding="utf-8")
    with pytest.raises(ContextError, match="grader"):
        models.eval_model_ids(bad)
    bad.write_text("nodes: {query: {model_id: ''}, grader: {model_id: x}}\n", encoding="utf-8")
    with pytest.raises(ContextError, match="query"):
        models.eval_model_ids(bad)
    good = tmp_path / "ok.yaml"
    good.write_text(
        "nodes: {query: {model_id: bedrock/a}, grader: {model_id: a}}\n", encoding="utf-8"
    )
    assert models.eval_model_ids(good) == ["a"]


# --- RqaSecurity: provider and roles -------------------------------------------------------------


def test_without_oidc_ci_there_are_no_github_resources(synth: Any) -> None:
    s = synth(features="-oidc_ci", github_repo=None)
    assert s.resources("RqaSecurity", "AWS::IAM::OIDCProvider") == {}
    assert not any(
        str(v["Properties"].get("RoleName", "")).endswith("-github")
        for v in s.resources("RqaSecurity", "AWS::IAM::Role").values()
    )
    assert s.resources("RqaData", "AWS::Cognito::UserPoolResourceServer") == {}
    allowed = _runtime(s)["AuthorizerConfiguration"]["CustomJWTAuthorizer"]["AllowedClients"]
    assert len(allowed) == 1


def test_provider_and_exact_sub_trust(oidc: Synth) -> None:
    (provider,) = oidc.resources("RqaSecurity", "AWS::IAM::OIDCProvider").values()
    assert provider["Properties"]["Url"] == "https://token.actions.githubusercontent.com"
    assert provider["Properties"]["ClientIdList"] == ["sts.amazonaws.com"]
    subs = {
        roles.CI_GITHUB_ROLE: "repo:" + GITHUB_REPO + ":ref:refs/heads/main",
        roles.CD_GITHUB_ROLE: "repo:" + GITHUB_REPO + ":environment:rqa-deploy",
    }
    for name, sub in subs.items():
        _, props = _role(oidc, name)
        assert props["MaxSessionDuration"] == 3600
        (trust,) = props["AssumeRolePolicyDocument"]["Statement"]
        assert trust["Action"] == "sts:AssumeRoleWithWebIdentity"
        assert trust["Condition"] == {
            "StringEquals": {
                "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                "token.actions.githubusercontent.com:sub": sub,
            }
        }
        assert "*" not in json.dumps(trust["Condition"])


def test_existing_provider_is_reused(synth: Any) -> None:
    s = synth(features=OIDC, github_oidc_provider_arn=PROVIDER_ARN, github_env="prod")
    assert s.resources("RqaSecurity", "AWS::IAM::OIDCProvider") == {}
    _, props = _role(s, roles.CD_GITHUB_ROLE)
    (trust,) = props["AssumeRolePolicyDocument"]["Statement"]
    assert trust["Principal"] == {"Federated": PROVIDER_ARN}
    assert trust["Condition"]["StringEquals"]["token.actions.githubusercontent.com:sub"].endswith(
        ":environment:prod"
    )


def test_ci_role_permissions(oidc: Synth) -> None:
    stmts = _statements(oidc, roles.CI_GITHUB_ROLE)
    text = json.dumps(stmts)
    for secret in ("rqa/aurora-readonly-??????", "rqa/aurora-logwriter-??????"):
        assert secret in text
    assert naming.CI_COGNITO_SECRET + "-??????" in text
    for forbidden in ("aurora-app", "aurora-etl", "aurora-kb", "law-api", "s3:DeleteObject"):
        assert forbidden not in text
    by_action = {a: st for st in stmts for a in _actions(st)}
    assert "cluster:rqa-aurora" in json.dumps(by_action["rds-data:ExecuteStatement"]["Resource"])
    assert json.dumps(by_action["s3:PutObject"]["Resource"]).endswith('/eval/*"]]}')
    assert json.dumps(by_action["s3:GetObject"]["Resource"]).endswith('/raw/*"]]}')
    rerank = by_action["bedrock:Rerank"]
    assert rerank["Condition"] == {"StringEquals": {"aws:RequestedRegion": "ap-northeast-1"}}
    kms = by_action["kms:Decrypt"]
    assert kms["Condition"]["ForAnyValue:StringEquals"] == {
        "kms:ResourceAliases": naming.DATA_KEY_ALIAS
    }
    for model_id in models.eval_model_ids():
        assert model_id in text
    # No action wildcard; Resource "*" only for Rerank (allowed list of test_cdk_iam)
    assert [p for st in stmts for p in _check_statement(st)] == []
    assert [st for st in stmts if st["Resource"] == "*"] == [rerank]


def test_ci_role_without_rerank(synth: Any) -> None:
    s = synth(features="-rerank")
    actions = [a for st in _statements(s, roles.CI_GITHUB_ROLE) for a in _actions(st)]
    assert "bedrock:Rerank" not in actions
    assert "bedrock:Retrieve" in actions


def test_cd_role_only_assumes_bootstrap_roles(oidc: Synth) -> None:
    stmts = _statements(oidc, roles.CD_GITHUB_ROLE)
    assert sorted(a for st in stmts for a in _actions(st)) == [
        "ssm:GetParameter",
        "ssm:GetParametersByPath",
        "sts:AssumeRole",
        "sts:TagSession",
    ]
    text = json.dumps(stmts)
    for kind in roles.CDK_BOOTSTRAP_ROLES:
        assert "role/cdk-hnb659fds-" + kind + "-" + ACCOUNT + "-ap-northeast-2" in text
    assert "lookup-role" not in text
    assert all(_check_statement(st) == [] for st in stmts)


def test_oidc_stacks_pass_nag_at_error_level(synth: Any) -> None:
    s = synth(features=OIDC + ",+rerank", nag_level="error", profile="prodlike")
    assert "RqaSecurity" in s.stack_ids()


# --- RqaData: M2M client --------------------------------------------------------------------------


def test_ci_m2m_client_and_secret(oidc: Synth) -> None:
    (server,) = oidc.resources("RqaData", "AWS::Cognito::UserPoolResourceServer").values()
    assert server["Properties"]["Identifier"] == naming.API_RESOURCE_SERVER
    assert [sc["ScopeName"] for sc in server["Properties"]["Scopes"]] == ["invoke"]
    clients = {
        v["Properties"]["ClientName"]: v["Properties"]
        for v in oidc.resources("RqaData", "AWS::Cognito::UserPoolClient").values()
    }
    m2m = clients[naming.CI_M2M_CLIENT]
    assert m2m["AllowedOAuthFlows"] == ["client_credentials"]
    assert m2m["GenerateSecret"] is True
    assert m2m["AccessTokenValidity"] == 60
    assert "ExplicitAuthFlows" not in m2m
    assert clients["rqa-spa"]["GenerateSecret"] is False
    secrets = [
        v["Properties"]
        for v in oidc.resources("RqaData", "AWS::SecretsManager::Secret").values()
        if v["Properties"].get("Name") == naming.CI_COGNITO_SECRET
    ]
    assert len(secrets) == 1
    body = json.dumps(secrets[0]["SecretString"])
    for key in ("client_id", "client_secret", "rqa-api/invoke"):
        assert key in body
    assert "KmsKeyId" in secrets[0]


# --- RqaAgent: JWT clients and rerank values -----------------------------------------------------


def _runtime(s: Synth) -> dict[str, Any]:
    (runtime,) = s.resources("RqaAgent", "AWS::BedrockAgentCore::Runtime").values()
    return dict(runtime["Properties"])


def test_runtime_accepts_spa_and_ci_clients(oidc: Synth) -> None:
    allowed = _runtime(oidc)["AuthorizerConfiguration"]["CustomJWTAuthorizer"]["AllowedClients"]
    text = json.dumps(allowed)
    assert len(allowed) == 2
    assert "SpaClient" in text
    assert "CiM2mClient" in text


def test_rerank_values_go_to_ssm_infra(oidc: Synth, synth: Any) -> None:
    def names(s: Synth) -> set[str]:
        return {
            v["Properties"]["Name"] for v in s.resources("RqaAgent", "AWS::SSM::Parameter").values()
        }

    assert {"/rqa/infra/rerank_region", "/rqa/infra/rerank_model_arn"} <= names(oidc)
    assert not any("rerank" in n for n in names(synth(features="-rerank")))


def test_memory_is_for_the_spa_client_only(synth: Any) -> None:
    # Q14 Memory + Q17 M2M: the eval client is allowed in but never writes Memory (D-084, H-140)
    s = synth(features=OIDC + ",+memory")
    env = _runtime(s)["EnvironmentVariables"]
    ids = json.dumps(env["RQA_MEMORY_CLIENT_IDS"])
    assert "SpaClient" in ids
    assert "CiM2mClient" not in ids
    allowed = _runtime(s)["AuthorizerConfiguration"]["CustomJWTAuthorizer"]["AllowedClients"]
    assert "CiM2mClient" in json.dumps(allowed)


def _gateway_and_policies(s: Synth) -> tuple[dict[str, Any], list[str]]:
    (gw,) = s.resources("RqaAgent", "AWS::BedrockAgentCore::Gateway").values()
    statements = [
        json.dumps(v["Properties"])
        for v in s.resources("RqaAgent").values()
        if "Policy" in v["Type"] and "BedrockAgentCore" in v["Type"]
    ]
    return dict(gw["Properties"]), statements


def test_gateway_and_cedar_p2_accept_the_eval_client(dev: Synth, synth: Any) -> None:
    # --target runtime: the Runtime calls the Gateway with the M2M token (Wiring.for_token)
    gw, statements = _gateway_and_policies(dev)
    allowed = json.dumps(gw["AuthorizerConfiguration"])
    assert "SpaClient" in allowed
    assert "CiM2mClient" in allowed
    p2 = [st for st in statements if "client_id" in st and "permit" in st]
    assert len(p2) == 1
    assert "CiM2mClient" in p2[0]
    off = synth(features="-oidc_ci", github_repo=None)
    gw, statements = _gateway_and_policies(off)
    assert "CiM2mClient" not in json.dumps(gw["AuthorizerConfiguration"])
    assert not any("client_id" in st and "permit" in st for st in statements)
