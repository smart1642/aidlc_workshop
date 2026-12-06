"""Every IAM role of the app is defined here (13-infra-security-ops.md 5, AGENTS.md 2).

Rules: one service principal + aws:SourceAccount in the trust policy, actions listed one by one
(no `*` in an action), resources named (no bare `*`; ARN tails `/*` and `:*` are fine). The synth
test in infra/cdk/tests/test_iam.py checks every role made here. P01 has one role:
`rqa-ddl-lambda` (AuroraDdl custom resource handler); later cards add theirs.
"""

from __future__ import annotations

from collections.abc import Sequence

from aws_cdk import Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_logs as logs
from constructs import Construct

from rqa_cdk import naming

DDL_LAMBDA_ROLE = naming.name("ddl", "lambda")
RDS_DATA_ACTIONS = (
    "rds-data:ExecuteStatement",
    "rds-data:BatchExecuteStatement",
    "rds-data:BeginTransaction",
    "rds-data:CommitTransaction",
    "rds-data:RollbackTransaction",
)


def _service(stack: Stack, service: str) -> iam.IPrincipal:
    return iam.PrincipalWithConditions(
        iam.ServicePrincipal(service),
        {"StringEquals": {"aws:SourceAccount": stack.account}},
    )


def _log_statement(log_group: logs.ILogGroup) -> iam.PolicyStatement:
    return iam.PolicyStatement(
        actions=["logs:CreateLogStream", "logs:PutLogEvents"],
        resources=[log_group.log_group_arn, log_group.log_group_arn + ":*"],
    )


def ddl_lambda_role(
    scope: Construct,
    *,
    cluster_arn: str,
    secret_arns: Sequence[str],
    key: kms.IKey,
    log_group: logs.ILogGroup,
) -> iam.Role:
    """`rqa-ddl-lambda`: master + 5 DB user secrets, Data API on one cluster, KMS via SM/RDS."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "DdlLambdaRole",
        role_name=DDL_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="AuroraDdl custom resource handler (runs at deploy time only)",
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=list(secret_arns))
    )
    role.add_to_policy(iam.PolicyStatement(actions=list(RDS_DATA_ACTIONS), resources=[cluster_arn]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["kms:Decrypt"],
            resources=[key.key_arn],
            conditions={
                "StringEquals": {
                    "kms:ViaService": [
                        "secretsmanager." + stack.region + ".amazonaws.com",
                        "rds." + stack.region + ".amazonaws.com",
                    ]
                }
            },
        )
    )
    role.add_to_policy(_log_statement(log_group))
    return role
