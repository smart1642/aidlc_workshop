"""IAM: roles only from constructs/roles.py, no wildcards (13-infra-security-ops.md 5)."""

from __future__ import annotations

from typing import Any

from conftest import Synth

from rqa_cdk.constructs import roles

# CDK's own internal roles, excluded by logical id prefix (13 5: "CDK가 스스로 만드는 내부 역할").
# A new role outside roles.py and outside this list fails the test.
CDK_INTERNAL_ROLE_PREFIXES = (
    "CustomS3AutoDeleteObjectsCustomResourceProviderRole",  # bucket auto delete (dev)
    "AuroraDdlProviderframeworkonEventServiceRole",  # custom resource Provider framework
    "CustomCDKBucketDeployment",  # BucketDeployment of glue-assets/ (P05) and the SPA (P07)
    "CognitoCallbackProviderframeworkonEventServiceRole",  # Provider framework (P07)
    "GatewayServiceRole",  # Gateway L2 (Q13): lambda:InvokeFunction on the two tool functions
    "QaMemoryServiceRole",  # agentcore.Memory L2 execution role for its built-in strategy (Q14)
    "AWS679f53fac002430cb0da5b7982bd2287",  # AwsCustomResource reading the M2M secret (Q17)
)
RQA_ROLES = {
    roles.DDL_LAMBDA_ROLE,
    roles.COLLECT_LAMBDA_ROLE,
    roles.COLLECT_SFN_ROLE,
    roles.COLLECT_REASON_ROLE,
    roles.MANIFEST_LAMBDA_ROLE,
    roles.PARSE_LAMBDA_ROLE,
    roles.GLUE_ROLE,
    roles.INGEST_SFN_ROLE,
    roles.KB_MAIN_ROLE,
    roles.QA_RUNTIME_ROLE,
    roles.TOOL_LAMBDA_ROLE,
    roles.PRETOKEN_LAMBDA_ROLE,
    roles.WEB_API_ROLE,
    roles.WEBCFG_LAMBDA_ROLE,
    roles.SCHEDULER_ROLE,
    roles.CI_GITHUB_ROLE,  # Q17 (phase 2 feature oidc_ci)
    roles.CD_GITHUB_ROLE,
}
# Actions that only accept Resource "*" (13 5). P06: X-Ray, the ECR login token and
# PutMetricData (namespace condition) of `rqa-qa-runtime`.
# Actions without a resource-level ARN: the runtime's list and Textract async (Q06, H-102).
# Q18: state machine log delivery and X-Ray of the 2 state machine roles.
STAR_RESOURCE_ACTIONS: frozenset[str] = frozenset(
    (*roles.QA_RUNTIME_STAR_ACTIONS, *roles.TEXTRACT_ACTIONS, *roles.SFN_OBSERVE_ACTIONS)
)


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def _policies_by_role(synth: Synth, stack_id: str) -> dict[str, list[dict[str, Any]]]:
    resources = synth.resources(stack_id)
    out: dict[str, list[dict[str, Any]]] = {
        k: [] for k, v in resources.items() if v["Type"] == "AWS::IAM::Role"
    }
    for logical_id, res in resources.items():
        props = res.get("Properties", {})
        if res["Type"] == "AWS::IAM::Role":
            for policy in props.get("Policies", []):
                out[logical_id].extend(_as_list(policy["PolicyDocument"]["Statement"]))
        if res["Type"] == "AWS::IAM::Policy":
            for ref in props.get("Roles", []):
                out[ref["Ref"]].extend(_as_list(props["PolicyDocument"]["Statement"]))
    return out


def test_roles_are_from_roles_py_or_cdk_internal(dev: Synth) -> None:
    for stack_id in dev.stack_ids():
        for logical_id, res in dev.resources(stack_id, "AWS::IAM::Role").items():
            name = res["Properties"].get("RoleName")
            if name:
                assert name in RQA_ROLES, name
            else:
                assert logical_id.startswith(CDK_INTERNAL_ROLE_PREFIXES), logical_id


def _check_statement(statement: dict[str, Any]) -> list[str]:
    problems = []
    actions = _as_list(statement.get("Action", []))
    for action in actions:
        if "*" in action:
            problems.append("action wildcard " + action)
    for resource in _as_list(statement.get("Resource", [])):
        if resource == "*" and not set(actions) <= STAR_RESOURCE_ACTIONS:
            problems.append("Resource * for " + ",".join(actions))
    return problems


def test_rqa_roles_have_no_wildcards(dev: Synth) -> None:
    checked = 0
    for stack_id in dev.stack_ids():
        role_resources = dev.resources(stack_id, "AWS::IAM::Role")
        for logical_id, statements in _policies_by_role(dev, stack_id).items():
            if not role_resources[logical_id]["Properties"].get("RoleName", "").startswith("rqa-"):
                continue
            for statement in statements:
                assert _check_statement(statement) == [], (logical_id, statement)
                checked += 1
    assert checked >= 4


def test_wildcard_check_catches_bad_statements() -> None:
    assert _check_statement({"Action": "s3:*", "Resource": "arn:aws:s3:::b/*"}) == [
        "action wildcard s3:*"
    ]
    assert _check_statement({"Action": ["s3:GetObject"], "Resource": "*"}) == [
        "Resource * for s3:GetObject"
    ]
    assert (
        _check_statement({"Action": "logs:PutLogEvents", "Resource": "arn:x:log-group:g:*"}) == []
    )


def test_ddl_role_trust_and_permissions(dev: Synth) -> None:
    resources = dev.resources("RqaData")
    (logical_id,) = [
        k
        for k, v in resources.items()
        if v["Type"] == "AWS::IAM::Role" and v["Properties"].get("RoleName") == "rqa-ddl-lambda"
    ]
    trust = resources[logical_id]["Properties"]["AssumeRolePolicyDocument"]["Statement"]
    assert trust == [
        {
            "Action": "sts:AssumeRole",
            "Condition": {"StringEquals": {"aws:SourceAccount": "111111111111"}},
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
        }
    ]
    assert "ManagedPolicyArns" not in resources[logical_id]["Properties"]
    statements = _policies_by_role(dev, "RqaData")[logical_id]
    actions = sorted(a for s in statements for a in _as_list(s["Action"]))
    assert actions == sorted(
        [
            "secretsmanager:GetSecretValue",
            *roles.RDS_DATA_ACTIONS,
            "kms:Decrypt",
            "logs:CreateLogStream",
            "logs:PutLogEvents",
        ]
    )
    (secrets,) = [s for s in statements if s["Action"] == "secretsmanager:GetSecretValue"]
    assert len(secrets["Resource"]) == 6  # master + 5 DB users, not rqa/law-api
