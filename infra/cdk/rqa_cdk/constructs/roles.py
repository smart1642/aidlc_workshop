"""Every IAM role of the app is defined here (13-infra-security-ops.md 5, AGENTS.md 2).

Rules: one service principal + aws:SourceAccount in the trust policy, actions listed one by one
(no `*` in an action), resources named (no bare `*`; ARN tails `/*` and `:*` are fine). The synth
test in infra/cdk/tests/test_iam.py checks every role made here. P01: `rqa-ddl-lambda` (AuroraDdl
custom resource handler). P02: `rqa-collect-lambda` (4 collect Lambdas) and `rqa-sfn-collect`
(state machine `rqa-collect`). Later cards add theirs.
"""

from __future__ import annotations

from collections.abc import Sequence

from aws_cdk import ArnFormat, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from constructs import Construct

from rqa_cdk import naming

DDL_LAMBDA_ROLE = naming.name("ddl", "lambda")
COLLECT_LAMBDA_ROLE = naming.name("collect", "lambda")
COLLECT_SFN_ROLE = naming.name("sfn", "collect")
# Item-level actions a TransactWriteItems call needs (there is no TransactWriteItems IAM action).
REGISTRY_ACTIONS = (
    "dynamodb:GetItem",
    "dynamodb:Query",
    "dynamodb:PutItem",
    "dynamodb:UpdateItem",
    "dynamodb:ConditionCheckItem",
)
# S3 prefixes the collect Lambdas write (13 5.2); manifests/input/* is read through manifests/*.
COLLECT_PREFIXES = ("raw/*", "staging/crawl/*", "manifests/*")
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


def collect_lambda_role(
    scope: Construct,
    *,
    bucket: s3.IBucket,
    table_arn: str,
    key: kms.IKey,
    law_secret_arn: str,
    log_groups: Sequence[logs.ILogGroup],
) -> iam.Role:
    """`rqa-collect-lambda`: raw/ (with raw/_quarantine/), staging/crawl/, manifests/, the registry
    items, the law API secret, KMS through S3 / DynamoDB / Secrets Manager (13 5.2)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "CollectLambdaRole",
        role_name=COLLECT_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="rqa-collect-* Lambdas (06-collect-dates.md 6)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject", "s3:PutObject"],
            resources=[bucket.arn_for_objects(p) for p in COLLECT_PREFIXES],
        )
    )
    role.add_to_policy(  # HeadObject of a missing robots copy needs ListBucket to answer 404
        iam.PolicyStatement(
            actions=["s3:ListBucket"],
            resources=[bucket.bucket_arn],
            conditions={"StringLike": {"s3:prefix": ["staging/crawl/*"]}},
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=list(REGISTRY_ACTIONS), resources=[table_arn, table_arn + "/index/*"]
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[law_secret_arn])
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["kms:Decrypt", "kms:GenerateDataKey"],
            resources=[key.key_arn],
            conditions={
                "StringEquals": {
                    "kms:ViaService": [
                        svc + "." + stack.region + ".amazonaws.com"
                        for svc in ("s3", "dynamodb", "secretsmanager")
                    ]
                }
            },
        )
    )
    for group in log_groups:
        role.add_to_policy(_log_statement(group))
    return role


def collect_sfn_role(
    scope: Construct, *, function_arns: Sequence[str], ingest_state_machine: str
) -> iam.Role:
    """`rqa-sfn-collect`: invoke the 4 collect Lambdas, run `rqa-ingest` with .sync:2 (13 5.2)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "CollectSfnRole",
        role_name=COLLECT_SFN_ROLE,
        assumed_by=_service(stack, "states.amazonaws.com"),
        description="state machine rqa-collect (06-collect-dates.md 5)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["lambda:InvokeFunction"],
            resources=[a for arn in function_arns for a in (arn, arn + ":*")],
        )
    )
    sm_arn = stack.format_arn(
        service="states",
        resource="stateMachine",
        resource_name=ingest_state_machine,
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )
    executions = stack.format_arn(
        service="states",
        resource="execution",
        resource_name=ingest_state_machine + ":*",
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )
    role.add_to_policy(iam.PolicyStatement(actions=["states:StartExecution"], resources=[sm_arn]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["states:DescribeExecution", "states:StopExecution"], resources=[executions]
        )
    )
    role.add_to_policy(  # the managed rule behind startExecution.sync
        iam.PolicyStatement(
            actions=["events:PutTargets", "events:PutRule", "events:DescribeRule"],
            resources=[
                stack.format_arn(
                    service="events",
                    resource="rule",
                    resource_name="StepFunctionsGetEventsForStepFunctionsExecutionRule",
                )
            ],
        )
    )
    return role
