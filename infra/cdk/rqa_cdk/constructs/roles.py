"""Every IAM role of the app is defined here (13-infra-security-ops.md 5, AGENTS.md 2).

Rules: one service principal + aws:SourceAccount in the trust policy, actions listed one by one
(no `*` in an action), resources named (no bare `*`; ARN tails `/*` and `:*` are fine). The synth
test in infra/cdk/tests/test_iam.py checks every role made here. P01: `rqa-ddl-lambda` (AuroraDdl
custom resource handler). P02: `rqa-collect-lambda` (4 collect Lambdas) and `rqa-sfn-collect`
(state machine `rqa-collect`). P05: `rqa-manifest-lambda`, `rqa-parse-lambda`, `rqa-glue`,
`rqa-sfn-ingest` and `rqa-kb-main` (13 5.1). P06: `rqa-qa-runtime` (AgentCore Runtime). P07:
`rqa-web-api` (FastAPI Lambda) and `rqa-webcfg-lambda` (CognitoCallback). Q08: Map B
`rqa-compare-lambda` runs on `rqa-parse-lambda` (13 3.5) with `add_compare_permissions`.
Later cards add theirs.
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
COLLECT_REASON_ROLE = naming.name("collect", "reason")  # Q01 (06 14.5): own role, no network
MANIFEST_LAMBDA_ROLE = naming.name("manifest", "lambda")
PARSE_LAMBDA_ROLE = naming.name("parse", "lambda")
GLUE_ROLE = naming.name("glue")
INGEST_SFN_ROLE = naming.name("sfn", "ingest")
KB_MAIN_ROLE = naming.name("kb", "main")
QA_RUNTIME_ROLE = naming.name("qa", "runtime")
TOOL_LAMBDA_ROLE = naming.name("tool", "lambda")  # Q13: rqa-tools-search · rqa-tools-graph
WEB_API_ROLE = naming.name("web", "api")
WEBCFG_LAMBDA_ROLE = naming.name("webcfg", "lambda")
PRETOKEN_LAMBDA_ROLE = naming.name("pretoken", "lambda")  # Q13: logs only
# Actions AWS only grants on Resource "*" (13 5): the ECR login token and CloudWatch metrics
# (namespace condition) added here, and X-Ray, which the Runtime L2 adds to the role itself
# together with its log group, metrics (namespace bedrock-agentcore) and workload token grants.
QA_RUNTIME_STAR_ACTIONS = (
    "bedrock:Rerank",  # Q11: Resource * only, condition aws:RequestedRegion = rerank_region (13 5)
    "ecr:GetAuthorizationToken",
    "cloudwatch:PutMetricData",
    "xray:PutTraceSegments",
    "xray:PutTelemetryRecords",
    "xray:GetSamplingRules",
    "xray:GetSamplingTargets",
)
METRIC_NAMESPACE = "RQA"  # rqa_common.logging EMF namespace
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
# Q02 (06 14.2, D-073): same-label bodies held for review, written only (PutObject).
COLLECT_REVIEW_PREFIX = "review/same_label/*"
# Prefixes the parse Lambda reads / writes (07 3: parsed/ is immutable, no DeleteObject).
PARSE_READ_PREFIXES = ("raw/*", "parsed/*")
PARSE_WRITE_PREFIXES = ("parsed/*", "staging/review/*")
# Map B (Q08, 07 16) on the parse role: Map A results in, change files out (review lines go to
# staging/review/*, already in PARSE_WRITE_PREFIXES).
COMPARE_READ_PREFIXES = ("staging/parse/*",)
COMPARE_WRITE_PREFIXES = ("staging/change/*",)
# rqa-load (07 9): reads parsed/, staging/ (results, review lines), glue-assets/, curated/kb/.
# Q10: kg/staging/ holds the vocabulary queue that abox-load merges (08 6-2).
GLUE_READ_PREFIXES = ("parsed/*", "staging/*", "glue-assets/*", "curated/kb/*", "kg/staging/*")
GLUE_WRITE_PREFIXES = ("curated/kb/*", "kg/*", "staging/load/*")
# ListBucket prefixes: a GetObject / HeadObject of a missing key answers 404 (not 403) only with
# ListBucket; the load lists curated/kb/ and staging/review/ (D-115) and, from Q08, the Map B
# files in staging/change/.
GLUE_LIST_PREFIXES = (
    "curated/kb/*",
    "staging/review/*",
    "parsed/*",
    "staging/change/*",
    "kg/staging/*",
)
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
    items, the law API secret, KMS through S3 / DynamoDB / Secrets Manager (13 5.2), and PutObject
    on review/same_label/ (Q02, D-073)."""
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
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:PutObject"], resources=[bucket.arn_for_objects(COLLECT_REVIEW_PREFIX)]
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


def collect_reason_role(
    scope: Construct,
    *,
    bucket: s3.IBucket,
    table_arn: str,
    key: kms.IKey,
    model_arns: Sequence[str],
    log_group: logs.ILogGroup,
) -> iam.Role:
    """`rqa-collect-reason` (Q01, 06 14.5): read raw/, update the version item and the result row
    (GetItem + UpdateItem), SSM `/rqa/models/reason`, InvokeModel of the allowed models, KMS
    through S3 / DynamoDB. No secret, no S3 write, no Aurora (D-102)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "CollectReasonRole",
        role_name=COLLECT_REASON_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="rqa-collect-reason Lambda (06-collect-dates.md 14.5)",
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["s3:GetObject"], resources=[bucket.arn_for_objects("raw/*")])
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["dynamodb:GetItem", "dynamodb:UpdateItem"], resources=[table_arn]
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParameter"],
            resources=[
                stack.format_arn(
                    service="ssm", resource="parameter", resource_name="rqa/models/reason"
                )
            ],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["bedrock:InvokeModel"], resources=list(model_arns))
    )
    role.add_to_policy(
        _kms_via(stack, key, ["s3", "dynamodb"], "kms:Decrypt", "kms:GenerateDataKey")
    )
    role.add_to_policy(_log_statement(log_group))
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


def _kms_via(
    stack: Stack, key: kms.IKey, services: Sequence[str], *actions: str
) -> iam.PolicyStatement:
    return iam.PolicyStatement(
        actions=list(actions),
        resources=[key.key_arn],
        conditions={
            "StringEquals": {
                "kms:ViaService": [svc + "." + stack.region + ".amazonaws.com" for svc in services]
            }
        },
    )


def _list_bucket(bucket: s3.IBucket, prefixes: Sequence[str]) -> iam.PolicyStatement:
    return iam.PolicyStatement(
        actions=["s3:ListBucket"],
        resources=[bucket.bucket_arn],
        conditions={"StringLike": {"s3:prefix": list(prefixes)}},
    )


def manifest_lambda_role(
    scope: Construct, *, bucket: s3.IBucket, key: kms.IKey, log_group: logs.ILogGroup
) -> iam.Role:
    """`rqa-manifest-lambda`: read manifests/ (13 5.1)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "ManifestLambdaRole",
        role_name=MANIFEST_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="rqa-manifest-lambda: ValidateManifest of rqa-ingest (07 8.2)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"], resources=[bucket.arn_for_objects("manifests/*")]
        )
    )
    role.add_to_policy(_kms_via(stack, key, ["s3"], "kms:Decrypt"))
    role.add_to_policy(_log_statement(log_group))
    return role


def parse_lambda_role(
    scope: Construct,
    *,
    bucket: s3.IBucket,
    table_arn: str,
    key: kms.IKey,
    log_group: logs.ILogGroup,
) -> iam.Role:
    """`rqa-parse-lambda`: raw/ + parsed/ read, parsed/ + staging/review/ write (no delete),
    registry GetItem / Query (13 5.1)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "ParseLambdaRole",
        role_name=PARSE_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="rqa-parse-lambda (07 3)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"],
            resources=[bucket.arn_for_objects(p) for p in PARSE_READ_PREFIXES],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:PutObject"],
            resources=[bucket.arn_for_objects(p) for p in PARSE_WRITE_PREFIXES],
        )
    )
    role.add_to_policy(_list_bucket(bucket, PARSE_WRITE_PREFIXES))  # exists() of parsed/ keys
    role.add_to_policy(
        iam.PolicyStatement(actions=["dynamodb:GetItem", "dynamodb:Query"], resources=[table_arn])
    )
    role.add_to_policy(
        _kms_via(stack, key, ["s3", "dynamodb"], "kms:Decrypt", "kms:GenerateDataKey")
    )
    role.add_to_policy(_log_statement(log_group))
    return role


def add_compare_permissions(
    role: iam.Role,
    *,
    bucket: s3.IBucket,
    model_arns: Sequence[str],
    model_nodes: Sequence[str],
    log_group: logs.ILogGroup,
) -> None:
    """Q08: what `rqa-compare-lambda` needs beyond the parse role (07 16, 13 3.5): Map A results
    (staging/parse/), its change files (staging/change/), the `compare` model through Bedrock and
    its `/rqa/models/{node}` parameter, and its own log group. No Aurora, no registry writes."""
    stack = Stack.of(role)
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"],
            resources=[bucket.arn_for_objects(p) for p in COMPARE_READ_PREFIXES],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:PutObject"],
            resources=[bucket.arn_for_objects(p) for p in COMPARE_WRITE_PREFIXES],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["bedrock:InvokeModel"], resources=list(model_arns))
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParameter"],
            resources=[
                stack.format_arn(
                    service="ssm", resource="parameter", resource_name="rqa/models/" + node
                )
                for node in model_nodes
            ],
        )
    )
    role.add_to_policy(_log_statement(log_group))


def add_glue_model_permissions(
    role: iam.Role, *, model_arns: Sequence[str], model_nodes: Sequence[str]
) -> None:
    """Q10 U3: `rqa-glue-kg-propose` calls the `kg_propose` / `kg_verify` models through Bedrock
    and reads their `/rqa/models/{node}` parameters (08 9 · 11, D-077). Same shape as the compare
    grant; the other Glue jobs share the role but make no model call."""
    stack = Stack.of(role)
    role.add_to_policy(
        iam.PolicyStatement(actions=["bedrock:InvokeModel"], resources=list(model_arns))
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParameter"],
            resources=[
                stack.format_arn(
                    service="ssm", resource="parameter", resource_name="rqa/models/" + node
                )
                for node in model_nodes
            ],
        )
    )


def glue_role(
    scope: Construct,
    *,
    bucket: s3.IBucket,
    table_arn: str,
    key: kms.IKey,
    cluster_arn: str,
    etl_secret_arn: str,
) -> iam.Role:
    """`rqa-glue` (Glue `rqa-glue-abox-load` and `rqa-glue-curated-build`, 07 9 · 16, 13 5.1).
    No AWSGlueServiceRole."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "GlueRole",
        role_name=GLUE_ROLE,
        assumed_by=_service(stack, "glue.amazonaws.com"),
        description="Glue jobs rqa-glue-abox-load and rqa-glue-curated-build (07 16)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"],
            resources=[bucket.arn_for_objects(p) for p in GLUE_READ_PREFIXES],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:PutObject"],
            resources=[bucket.arn_for_objects(p) for p in GLUE_WRITE_PREFIXES],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:DeleteObject"], resources=[bucket.arn_for_objects("curated/kb/*")]
        )
    )
    role.add_to_policy(_list_bucket(bucket, GLUE_LIST_PREFIXES))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["dynamodb:GetItem", "dynamodb:Query", "dynamodb:UpdateItem"],
            resources=[table_arn],
        )
    )
    role.add_to_policy(iam.PolicyStatement(actions=list(RDS_DATA_ACTIONS), resources=[cluster_arn]))
    role.add_to_policy(
        iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[etl_secret_arn])
    )
    role.add_to_policy(
        _kms_via(
            stack, key, ["s3", "dynamodb", "secretsmanager"], "kms:Decrypt", "kms:GenerateDataKey"
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
            resources=[
                stack.format_arn(
                    service="logs",
                    resource="log-group",
                    resource_name="/aws-glue/*",
                    arn_format=ArnFormat.COLON_RESOURCE_NAME,
                )
            ],
        )
    )
    return role


def ingest_sfn_role(
    scope: Construct,
    *,
    function_arns: Sequence[str],
    glue_job_names: Sequence[str],
    kb_arn: str,
    bucket: s3.IBucket,
    table_arn: str,
    key: kms.IKey,
) -> iam.Role:
    """`rqa-sfn-ingest`: the Lambdas (manifest, parse, compare), the Glue jobs .sync (Q08:
    abox-load, curated-build), KB ingestion, manifests/ +
    staging/, the lock and registry finishing items (13 5.1)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "IngestSfnRole",
        role_name=INGEST_SFN_ROLE,
        assumed_by=_service(stack, "states.amazonaws.com"),
        description="state machine rqa-ingest (07 8)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["lambda:InvokeFunction"],
            resources=[a for arn in function_arns for a in (arn, arn + ":*")],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=[
                "glue:StartJobRun",
                "glue:GetJobRun",
                "glue:GetJobRuns",
                "glue:BatchStopJobRun",
            ],
            resources=[
                stack.format_arn(service="glue", resource="job", resource_name=job)
                for job in glue_job_names
            ],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["bedrock:StartIngestionJob", "bedrock:GetIngestionJob"], resources=[kb_arn]
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject", "s3:PutObject"],
            resources=[bucket.arn_for_objects(p) for p in ("manifests/*", "staging/*")],
        )
    )
    role.add_to_policy(_list_bucket(bucket, ("manifests/*", "staging/*")))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["dynamodb:PutItem", "dynamodb:DeleteItem", "dynamodb:UpdateItem"],
            resources=[table_arn],
        )
    )
    role.add_to_policy(
        _kms_via(stack, key, ["s3", "dynamodb"], "kms:Decrypt", "kms:GenerateDataKey")
    )
    return role


def kb_main_role(
    scope: Construct,
    *,
    bucket: s3.IBucket,
    key: kms.IKey,
    cluster_arn: str,
    kb_secret_arn: str,
    embedding_model_arn: str,
) -> iam.Role:
    """`rqa-kb-main`: the KB service role (bedrock, aws:SourceAccount + aws:SourceArn of a
    knowledge base in this account; the KB's own ARN would be a cycle) (13 5.1)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "KbMainRole",
        role_name=KB_MAIN_ROLE,
        assumed_by=iam.PrincipalWithConditions(
            iam.ServicePrincipal("bedrock.amazonaws.com"),
            {
                "StringEquals": {"aws:SourceAccount": stack.account},
                "ArnLike": {
                    "aws:SourceArn": stack.format_arn(
                        service="bedrock", resource="knowledge-base", resource_name="*"
                    )
                },
            },
        ),
        description="Bedrock KB rqa-kb-main (07 12)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"], resources=[bucket.arn_for_objects("curated/kb/*")]
        )
    )
    role.add_to_policy(_list_bucket(bucket, ("curated/kb/*",)))
    role.add_to_policy(
        iam.PolicyStatement(actions=["bedrock:InvokeModel"], resources=[embedding_model_arn])
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["rds-data:ExecuteStatement", "rds-data:BatchExecuteStatement"],
            resources=[cluster_arn],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["rds:DescribeDBClusters"], resources=[cluster_arn])
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[kb_secret_arn])
    )
    role.add_to_policy(_kms_via(stack, key, ["s3", "secretsmanager"], "kms:Decrypt"))
    return role


def qa_runtime_role(
    scope: Construct,
    *,
    model_arns: Sequence[str],
    kb_arn: str | None,
    cluster_arn: str,
    logwriter_secret_arn: str,
    readonly_secret_arn: str | None,
    key: kms.IKey,
    repository_arn: str,
) -> iam.Role:
    """`rqa-qa-runtime` (13 5.1): models of the Runtime, `/rqa/models/*`, Data API with the
    logwriter secret, metrics in namespace RQA, one ECR repository. Phase 1 (in-process tools)
    also KB Retrieve + the readonly secret; behind the Gateway (Q13, `kb_arn` and
    `readonly_secret_arn` None) neither (D-079). Logs and X-Ray are added by the Runtime L2."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "QaRuntimeRole",
        role_name=QA_RUNTIME_ROLE,
        assumed_by=iam.PrincipalWithConditions(
            iam.ServicePrincipal("bedrock-agentcore.amazonaws.com"),
            {
                "StringEquals": {"aws:SourceAccount": stack.account},
                "ArnLike": {
                    "aws:SourceArn": stack.format_arn(
                        service="bedrock-agentcore", resource="*", resource_name=None
                    )
                },
            },
        ),
        description="AgentCore Runtime rqa_qa_runtime (09 8.2)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=list(model_arns),
        )
    )
    if kb_arn is not None:
        role.add_to_policy(iam.PolicyStatement(actions=["bedrock:Retrieve"], resources=[kb_arn]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParameter"],
            resources=[
                stack.format_arn(service="ssm", resource="parameter", resource_name="rqa/models/*")
            ],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["rds-data:ExecuteStatement", "rds-data:BatchExecuteStatement"],
            resources=[cluster_arn],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"],
            resources=[a for a in (logwriter_secret_arn, readonly_secret_arn) if a is not None],
        )
    )
    role.add_to_policy(_kms_via(stack, key, ["secretsmanager"], "kms:Decrypt"))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"],
            resources=[repository_arn],
        )
    )
    role.add_to_policy(iam.PolicyStatement(actions=["ecr:GetAuthorizationToken"], resources=["*"]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["cloudwatch:PutMetricData"],
            resources=["*"],
            conditions={"StringEquals": {"cloudwatch:namespace": METRIC_NAMESPACE}},
        )
    )
    return role


def tool_lambda_role(
    scope: Construct,
    *,
    kb_arn: str,
    cluster_arn: str,
    readonly_secret_arn: str,
    bucket: s3.IBucket,
    table_arn: str,
    key: kms.IKey,
    log_groups: Sequence[logs.ILogGroup],
) -> iam.Role:
    """`rqa-tool-lambda` (13 5.1, Q13): KB Retrieve, Data API with `rqa/aurora-readonly` only,
    registry GetItem / Query (list_sources · get_revision_history), `kg/presence.json` (D-079),
    KMS through S3 / Secrets Manager / DynamoDB, its log groups. Rerank: `add_rerank`."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "ToolLambdaRole",
        role_name=TOOL_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="rqa-tools-search / rqa-tools-graph behind the Gateway rqa-gw (09 3.5)",
    )
    role.add_to_policy(iam.PolicyStatement(actions=["bedrock:Retrieve"], resources=[kb_arn]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["rds-data:ExecuteStatement", "rds-data:BatchExecuteStatement"],
            resources=[cluster_arn],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue"], resources=[readonly_secret_arn]
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["dynamodb:GetItem", "dynamodb:Query"], resources=[table_arn])
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"], resources=[bucket.arn_for_objects("kg/presence.json")]
        )
    )
    role.add_to_policy(_kms_via(stack, key, ["s3", "secretsmanager", "dynamodb"], "kms:Decrypt"))
    for group in log_groups:
        role.add_to_policy(_log_statement(group))
    return role


def add_rerank(role: iam.Role, *, region: str, model_arn: str) -> None:
    """Q11 (D-130): the search tool reranks in the rerank region. `bedrock:Rerank` takes
    Resource * only (region condition); InvokeModel is limited to the rerank model. On the
    Runtime role in phase 1, on `rqa-tool-lambda` behind the Gateway (Q13)."""
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["bedrock:Rerank"],
            resources=["*"],
            conditions={"StringEquals": {"aws:RequestedRegion": region}},
        )
    )
    role.add_to_policy(iam.PolicyStatement(actions=["bedrock:InvokeModel"], resources=[model_arn]))


def web_api_role(
    scope: Construct,
    *,
    cluster_arn: str,
    app_secret_arn: str,
    table_arn: str,
    key: kms.IKey,
    log_group: logs.ILogGroup,
) -> iam.Role:
    """`rqa-web-api` (13 5.1, 11-web.md 3): Data API with `rqa/aurora-app` (read), registry
    GetItem / Query (table + indexes: GSI2 for the result CSV), `/rqa/models/*` read, KMS via
    Secrets Manager / DynamoDB. No S3 (D-102) and no InvokeAgentRuntime (Bearer call)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "WebApiRole",
        role_name=WEB_API_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="FastAPI Lambda rqa-web-api (11-web.md)",
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["rds-data:ExecuteStatement"], resources=[cluster_arn])
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[app_secret_arn])
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["dynamodb:GetItem", "dynamodb:Query"],
            resources=[table_arn, table_arn + "/index/*"],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParameter"],
            resources=[
                stack.format_arn(service="ssm", resource="parameter", resource_name="rqa/models/*")
            ],
        )
    )
    role.add_to_policy(_kms_via(stack, key, ["secretsmanager", "dynamodb"], "kms:Decrypt"))
    role.add_to_policy(_log_statement(log_group))
    return role


def pretoken_lambda_role(scope: Construct, *, log_group: logs.ILogGroup) -> iam.Role:
    """`rqa-pretoken-lambda` (Q13): the Pre token generation trigger writes its log only; the
    groups come in the event (13 2.2 feature `pretoken_lambda`)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "PretokenLambdaRole",
        role_name=PRETOKEN_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="rqa-users Pre token generation: rqa_role claim (09 10)",
    )
    role.add_to_policy(_log_statement(log_group))
    return role


def webcfg_lambda_role(
    scope: Construct, *, user_pool_arn: str, log_group: logs.ILogGroup
) -> iam.Role:
    """`rqa-webcfg-lambda` (13 5.1): read and update the SPA client of one User Pool."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "WebCfgLambdaRole",
        role_name=WEBCFG_LAMBDA_ROLE,
        assumed_by=_service(stack, "lambda.amazonaws.com"),
        description="CognitoCallback custom resource handler (runs at deploy time only)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["cognito-idp:DescribeUserPoolClient", "cognito-idp:UpdateUserPoolClient"],
            resources=[user_pool_arn],
        )
    )
    role.add_to_policy(_log_statement(log_group))
    return role


# Q06 (07 14, D-124 / D-125): Textract reads `_ocr/scan.pdf` and writes OutputConfig files under
# `_ocr/out/` with the caller's (the state machine's) S3 rights. TODO(확인 필요): Textract's use of
# the caller's rights and KMS for OutputConfig (H-102).
OCR_PREFIXES = ("parsed/*/_ocr/*",)
TEXTRACT_ACTIONS = ("textract:StartDocumentAnalysis", "textract:GetDocumentAnalysis")


def grant_ocr(role: iam.Role, bucket: s3.IBucket) -> None:
    """The Textract branch of `rqa-ingest`: the 2 async actions (no resource-level ARN in
    Textract, so `*`) and Get / Put on the `_ocr/` objects only."""
    role.add_to_policy(iam.PolicyStatement(actions=list(TEXTRACT_ACTIONS), resources=["*"]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject", "s3:PutObject"],
            resources=[bucket.arn_for_objects(p) for p in OCR_PREFIXES],
        )
    )
