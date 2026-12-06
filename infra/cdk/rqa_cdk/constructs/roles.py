"""Every IAM role of the app is defined here (13-infra-security-ops.md 5, AGENTS.md 2).

Rules: one service principal + aws:SourceAccount in the trust policy, actions listed one by one
(no `*` in an action), resources named (no bare `*`; ARN tails `/*` and `:*` are fine). The synth
test in infra/cdk/tests/test_iam.py checks every role made here. P01: `rqa-ddl-lambda` (AuroraDdl
custom resource handler). P02: `rqa-collect-lambda` (4 collect Lambdas) and `rqa-sfn-collect`
(state machine `rqa-collect`). P05: `rqa-manifest-lambda`, `rqa-parse-lambda`, `rqa-glue`,
`rqa-sfn-ingest` and `rqa-kb-main` (13 5.1). P06: `rqa-qa-runtime` (AgentCore Runtime). P07:
`rqa-web-api` (FastAPI Lambda) and `rqa-webcfg-lambda` (CognitoCallback). Q08: Map B
`rqa-compare-lambda` runs on `rqa-parse-lambda` (13 3.5) with `add_compare_permissions`.
Q05: `rqa-collect-runtime` (Harness rqa_collect_harness: model + AgentCore Browser, no data
access) and InvokeHarness on `rqa-sfn-collect`. Later cards add theirs.
"""

from __future__ import annotations

from collections.abc import Sequence

from aws_cdk import ArnFormat, Duration, Stack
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
SCHEDULER_ROLE = naming.name("scheduler")  # Q04 (06 14.1): rqa-collect-daily
MANIFEST_LAMBDA_ROLE = naming.name("manifest", "lambda")
PARSE_LAMBDA_ROLE = naming.name("parse", "lambda")
GLUE_ROLE = naming.name("glue")
INGEST_SFN_ROLE = naming.name("sfn", "ingest")
KB_MAIN_ROLE = naming.name("kb", "main")
QA_RUNTIME_ROLE = naming.name("qa", "runtime")
# Q05 (06 14.4, 13 3.4): the Harness's execution role. Candidates only: no S3, DynamoDB, secret.
COLLECT_RUNTIME_ROLE = naming.name("collect", "runtime")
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
# Resource "*" actions of `rqa-collect-runtime` (AgentCore harness security guide, public network):
# X-Ray, the ECR Public token + service bearer token of the managed image pull and PutMetricData
# (namespace condition bedrock-agentcore).
COLLECT_RUNTIME_STAR_ACTIONS = (
    "xray:PutTraceSegments",
    "xray:PutTelemetryRecords",
    "xray:GetSamplingRules",
    "xray:GetSamplingTargets",
    "ecr-public:GetAuthorizationToken",
    "sts:GetServiceBearerToken",
    "cloudwatch:PutMetricData",
)
AGENTCORE_METRIC_NAMESPACE = "bedrock-agentcore"
# AgentCore Browser session actions on the AWS managed browser (live view is not granted).
BROWSER_ACTIONS = (
    "bedrock-agentcore:StartBrowserSession",
    "bedrock-agentcore:StopBrowserSession",
    "bedrock-agentcore:GetBrowserSession",
    "bedrock-agentcore:ListBrowserSessions",
    "bedrock-agentcore:UpdateBrowserStream",
    "bedrock-agentcore:ConnectBrowserAutomationStream",
)
# The two actions InvokeHarness needs on the harness ARN (the harness runs on AgentCore Runtime).
# InvokeAgentRuntimeCommand is never granted (it runs commands without the model).
INVOKE_HARNESS_ACTIONS = ("bedrock-agentcore:InvokeHarness", "bedrock-agentcore:InvokeAgentRuntime")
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
# files in staging/change/; from Q15 the collect review lines in staging/crawl/ (D-170).
GLUE_LIST_PREFIXES = (
    "curated/kb/*",
    "staging/review/*",
    "parsed/*",
    "staging/change/*",
    "kg/staging/*",
    "staging/crawl/*",
)
RDS_DATA_ACTIONS = (
    "rds-data:ExecuteStatement",
    "rds-data:BatchExecuteStatement",
    "rds-data:BeginTransaction",
    "rds-data:CommitTransaction",
    "rds-data:RollbackTransaction",
)


def ops_topic_arn(stack: Stack) -> str:
    """`rqa-ops` by its name-rule ARN (RqaObservability, Q18, is deployed later; 13 5 rule 5)."""
    return stack.format_arn(service="sns", resource=naming.OPS_TOPIC)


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
    scope: Construct,
    *,
    function_arns: Sequence[str],
    ingest_state_machine: str,
    collect_state_machine: str,
    bucket: s3.IBucket,
    key: kms.IKey,
    harness_arn: str | None = None,
) -> iam.Role:
    """`rqa-sfn-collect`: invoke the collect Lambdas, run `rqa-ingest` with .sync:2 (13 5.2).
    Q04 (06 14.1): start its own executions (Distributed Map children, the scheduled hand-off),
    read and write staging/crawl/ (ItemReader, ResultWriter) and publish to `rqa-ops`. Q05 (06
    14.4): with a Harness, InvokeHarness + InvokeAgentRuntime on that one harness."""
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
    own_arn = stack.format_arn(
        service="states",
        resource="stateMachine",
        resource_name=collect_state_machine,
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )
    own_executions = stack.format_arn(
        service="states",
        resource="execution",
        resource_name=collect_state_machine + ":*",
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )
    role.add_to_policy(iam.PolicyStatement(actions=["states:StartExecution"], resources=[own_arn]))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["states:DescribeExecution", "states:StopExecution"],
            resources=[own_executions],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=[
                "s3:GetObject",
                "s3:PutObject",
                "s3:ListMultipartUploadParts",
                "s3:AbortMultipartUpload",
            ],
            resources=[bucket.arn_for_objects("staging/crawl/*")],
        )
    )
    role.add_to_policy(_kms_via(stack, key, ["s3"], "kms:Decrypt", "kms:GenerateDataKey"))
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["sns:Publish"],
            resources=[ops_topic_arn(stack)],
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
    if harness_arn:
        role.add_to_policy(
            iam.PolicyStatement(actions=list(INVOKE_HARNESS_ACTIONS), resources=[harness_arn])
        )
    return role


def collect_runtime_role(
    scope: Construct, *, model_arns: Sequence[str], harness_name: str
) -> iam.Role:
    """`rqa-collect-runtime` (Q05, 06 14.4, 13 3.4): the Harness rqa_collect_harness. The model,
    the AWS managed AgentCore Browser, its own logs / traces / metrics, the managed image pull and
    its workload identity. No S3, DynamoDB, secret or KMS: the Harness only proposes candidates
    (writes 0, received decision 수집-R11). Statements follow the AgentCore harness security guide
    (sample execution role policy, public network); memory and code interpreter are not used."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "CollectRuntimeRole",
        role_name=COLLECT_RUNTIME_ROLE,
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
        description="Harness rqa_collect_harness (06-collect-dates.md 14.4)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=list(model_arns),
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=list(BROWSER_ACTIONS),
            resources=[
                stack.format_arn(
                    service="bedrock-agentcore",
                    account="aws",
                    resource="browser",
                    resource_name="*",
                    arn_format=ArnFormat.SLASH_RESOURCE_NAME,
                )
            ],
        )
    )
    runtime_logs = stack.format_arn(
        service="logs",
        resource="log-group",
        resource_name="/aws/bedrock-agentcore/runtimes/*",
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["logs:CreateLogGroup", "logs:DescribeLogStreams"], resources=[runtime_logs]
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["logs:CreateLogStream", "logs:PutLogEvents"],
            resources=[runtime_logs + ":log-stream:*"],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["logs:DescribeLogGroups"],
            resources=[
                stack.format_arn(
                    service="logs",
                    resource="log-group",
                    resource_name="*",
                    arn_format=ArnFormat.COLON_RESOURCE_NAME,
                )
            ],
        )
    )
    directory = stack.format_arn(
        service="bedrock-agentcore",
        resource="workload-identity-directory",
        resource_name="default",
        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=[
                "bedrock-agentcore:GetWorkloadAccessToken",
                "bedrock-agentcore:GetWorkloadAccessTokenForJWT",
            ],
            resources=[
                directory,
                directory + "/workload-identity/harness_" + harness_name + "-*",
            ],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=[a for a in COLLECT_RUNTIME_STAR_ACTIONS if a != "cloudwatch:PutMetricData"],
            resources=["*"],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["cloudwatch:PutMetricData"],
            resources=["*"],
            conditions={"StringEquals": {"cloudwatch:namespace": AGENTCORE_METRIC_NAMESPACE}},
        )
    )
    return role


def scheduler_role(scope: Construct, *, schedule_arn: str, state_machine_arn: str) -> iam.Role:
    """`rqa-scheduler` (Q04, 13 5.2): the schedule `rqa-collect-daily` starts `rqa-collect` only."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "SchedulerRole",
        role_name=SCHEDULER_ROLE,
        assumed_by=iam.PrincipalWithConditions(
            iam.ServicePrincipal("scheduler.amazonaws.com"),
            {
                "StringEquals": {"aws:SourceAccount": stack.account},
                "ArnEquals": {"aws:SourceArn": schedule_arn},
            },
        ),
        description="EventBridge Scheduler rqa-collect-daily (06-collect-dates.md 14.1)",
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["states:StartExecution"], resources=[state_machine_arn])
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
    scope: Construct,
    *,
    bucket: s3.IBucket,
    key: kms.IKey,
    log_group: logs.ILogGroup,
    table_arn: str | None = None,
) -> iam.Role:
    """`rqa-manifest-lambda`: read manifests/ (13 5.1); Q09: registry GetItem / Query to resolve
    an `action = invalidate` item to its VER item (`table_arn`)."""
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
    if table_arn:
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["dynamodb:GetItem", "dynamodb:Query"], resources=[table_arn]
            )
        )
    services = ["s3", "dynamodb"] if table_arn else ["s3"]
    role.add_to_policy(_kms_via(stack, key, services, "kms:Decrypt"))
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


def add_guard_permissions(
    role: iam.Role,
    *,
    bucket: s3.IBucket,
    guardrail_arns: Sequence[str],
    log_group: logs.ILogGroup,
) -> None:
    """Q09: what `rqa-guard-lambda` (Guardrails G3) needs beyond the parse role (07 17.3, 13 5.1):
    Map A results (staging/parse/), `bedrock:ApplyGuardrail` on `rqa-ingest-guard` (and the
    cross-region guardrail profile it routes through) and its own log group. The review lines go
    to staging/review/ (already a parse write prefix). No Aurora, no registry writes."""
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject"], resources=[bucket.arn_for_objects("staging/parse/*")]
        )
    )
    if guardrail_arns:
        role.add_to_policy(
            iam.PolicyStatement(actions=["bedrock:ApplyGuardrail"], resources=list(guardrail_arns))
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
    topic_arns: Sequence[str] = (),
) -> iam.Role:
    """`rqa-sfn-ingest`: the Lambdas (manifest, parse, compare, Q09 guard), the Glue jobs .sync
    (Q08: abox-load, curated-build), KB ingestion, manifests/ +
    staging/, the lock and registry finishing items (13 5.1). Q09: `sns:Publish` on the revision
    topic `rqa-revision` and the ops topic `rqa-ops` (`topic_arns`; the only publisher of
    `rqa-revision`, 07 17.3)."""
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
    if topic_arns:
        role.add_to_policy(iam.PolicyStatement(actions=["sns:Publish"], resources=list(topic_arns)))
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


# --- Q17: GitHub OIDC roles (13 5.2 · 9.1, D-102 · D-103 · D-168) ---------------------------------
# RqaSecurity holds them, before RqaData exists, so the resources are naming-rule ARNs (no props).
CI_GITHUB_ROLE = naming.name("ci", "github")
CD_GITHUB_ROLE = naming.name("cd", "github")
GITHUB_OIDC_HOST = "token.actions.githubusercontent.com"
GITHUB_AUDIENCE = "sts.amazonaws.com"
OIDC_SESSION_SECONDS = 3600
# Secrets the eval job reads (12-eval.md 4.1: check_gold and retrieval with readonly, results with
# logwriter, the M2M client of `--target runtime`). `-??????` is the random suffix Secrets Manager
# adds to every secret ARN.
CI_SECRETS = (
    naming.DB_USERS["rqa_readonly"],
    naming.DB_USERS["rqa_logwriter"],
    naming.CI_COGNITO_SECRET,
)
# CDK bootstrap roles `cdk deploy` assumes (default qualifier, 13 6.1: default bootstrap).
CDK_QUALIFIER = "hnb659fds"
CDK_BOOTSTRAP_ROLES = ("deploy-role", "file-publishing-role", "image-publishing-role")


def github_principal(provider_arn: str, sub: str) -> iam.IPrincipal:
    """Web identity of the GitHub OIDC provider: audience and the whole `sub` string must match
    (StringEquals, no wildcard, 13 5.2)."""
    return iam.WebIdentityPrincipal(
        provider_arn,
        {
            "StringEquals": {
                GITHUB_OIDC_HOST + ":aud": GITHUB_AUDIENCE,
                GITHUB_OIDC_HOST + ":sub": sub,
            }
        },
    )


def github_sub_main(repo: str) -> str:
    return "repo:" + repo + ":ref:refs/heads/main"


def github_sub_environment(repo: str, environment: str) -> str:
    return "repo:" + repo + ":environment:" + environment


def _secret_arn(stack: Stack, secret_name: str) -> str:
    return stack.format_arn(
        service="secretsmanager",
        resource="secret",
        resource_name=secret_name + "-??????",
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )


def _data_key_via(stack: Stack, services: Sequence[str], *actions: str) -> iam.PolicyStatement:
    """KMS through the data key `alias/rqa-data` of RqaData, by alias (its ARN is unknown here)."""
    return iam.PolicyStatement(
        actions=list(actions),
        resources=[stack.format_arn(service="kms", resource="key", resource_name="*")],
        conditions={
            "StringEquals": {
                "kms:ViaService": [svc + "." + stack.region + ".amazonaws.com" for svc in services]
            },
            "ForAnyValue:StringEquals": {"kms:ResourceAliases": naming.DATA_KEY_ALIAS},
        },
    )


def ci_github_role(
    scope: Construct,
    *,
    provider_arn: str,
    repo: str,
    data_bucket: str,
    model_arns: Sequence[str],
    rerank_region: str | None = None,
    rerank_model_arn: str | None = None,
) -> iam.Role:
    """`rqa-ci-github` (13 5.2): the manual eval job of `main` (no environment, so the `sub` is the
    branch). It runs 12-eval.md 4.1 in the job: check_gold on Aurora + raw files, retrieval (KB,
    Data API with readonly, rerank), the query node and the grader, results to Aurora (logwriter)
    and S3 `eval/*`, and reads the job environment (SSM `/rqa/infra/*`, secret ARNs, D-166)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "CiGithubRole",
        role_name=CI_GITHUB_ROLE,
        assumed_by=github_principal(provider_arn, github_sub_main(repo)),
        max_session_duration=Duration.seconds(OIDC_SESSION_SECONDS),
        description="GitHub Actions eval.yml (main only, 12-eval.md 9.3)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"],
            resources=[_secret_arn(stack, name) for name in CI_SECRETS],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["rds-data:ExecuteStatement", "rds-data:BatchExecuteStatement"],
            resources=[
                stack.format_arn(
                    service="rds",
                    resource="cluster",
                    resource_name=naming.AURORA_CLUSTER,
                    arn_format=ArnFormat.COLON_RESOURCE_NAME,
                )
            ],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["bedrock:Retrieve"],
            resources=[stack.format_arn(service="bedrock", resource="knowledge-base/*")],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["bedrock:InvokeModel"], resources=list(model_arns))
    )
    if rerank_region and rerank_model_arn:
        # the same Rerank grant as `rqa-tool-lambda` (the retrieval pass runs the search tool here)
        add_rerank(role, region=rerank_region, model_arn=rerank_model_arn)
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath"],
            resources=[
                stack.format_arn(service="ssm", resource="parameter", resource_name=path)
                for path in ("rqa/models/*", "rqa/infra", "rqa/infra/*")
            ],
        )
    )
    bucket_arn = "arn:" + stack.partition + ":s3:::" + data_bucket
    role.add_to_policy(
        iam.PolicyStatement(actions=["s3:PutObject"], resources=[bucket_arn + "/eval/*"])
    )
    role.add_to_policy(
        iam.PolicyStatement(actions=["s3:GetObject"], resources=[bucket_arn + "/raw/*"])
    )
    role.add_to_policy(
        _data_key_via(stack, ["s3", "secretsmanager"], "kms:Decrypt", "kms:GenerateDataKey")
    )
    return role


def bootstrap_role_arn(stack: Stack, kind: str) -> str:
    """`cdk-{qualifier}-{kind}-{account}-{region}` of the default bootstrap."""
    suffix = "-".join(("cdk", CDK_QUALIFIER, kind, stack.account, stack.region))
    return stack.format_arn(service="iam", region="", resource="role", resource_name=suffix)


def cd_github_role(scope: Construct, *, provider_arn: str, repo: str, environment: str) -> iam.Role:
    """`rqa-cd-github` (13 5.2): the manual deploy job in the approval environment. It only
    assumes the CDK bootstrap roles (deploy, file and image publishing; the SPA upload and the
    CloudFront invalidation run inside `cdk deploy`) and reads `/rqa/infra/*` (D-102)."""
    stack = Stack.of(scope)
    role = iam.Role(
        scope,
        "CdGithubRole",
        role_name=CD_GITHUB_ROLE,
        assumed_by=github_principal(provider_arn, github_sub_environment(repo, environment)),
        max_session_duration=Duration.seconds(OIDC_SESSION_SECONDS),
        description="GitHub Actions cd.yml (approval environment, 13 9.1)",
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["sts:AssumeRole", "sts:TagSession"],
            resources=[bootstrap_role_arn(stack, kind) for kind in CDK_BOOTSTRAP_ROLES],
        )
    )
    role.add_to_policy(
        iam.PolicyStatement(
            actions=["ssm:GetParametersByPath", "ssm:GetParameter"],
            resources=[
                stack.format_arn(service="ssm", resource="parameter", resource_name=path)
                for path in ("rqa/infra", "rqa/infra/*")
            ],
        )
    )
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


# Q18 (13 3.5 · D-112): state machine logs to CloudWatch Logs and X-Ray traces. The log delivery
# actions and X-Ray take Resource "*" only (Step Functions docs); no other action is added.
SFN_OBSERVE_ACTIONS = (
    "logs:CreateLogDelivery",
    "logs:GetLogDelivery",
    "logs:UpdateLogDelivery",
    "logs:DeleteLogDelivery",
    "logs:ListLogDeliveries",
    "logs:PutResourcePolicy",
    "logs:DescribeResourcePolicies",
    "logs:DescribeLogGroups",
    "xray:PutTraceSegments",
    "xray:PutTelemetryRecords",
    "xray:GetSamplingRules",
    "xray:GetSamplingTargets",
)


def grant_sfn_observe(role: iam.Role) -> None:
    """`rqa-sfn-collect` / `rqa-sfn-ingest`: deliver execution logs and send traces (Q18)."""
    role.add_to_policy(iam.PolicyStatement(actions=list(SFN_OBSERVE_ACTIONS), resources=["*"]))
