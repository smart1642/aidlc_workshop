"""RqaIngest (13-infra-security-ops.md 3.5, 06-collect-dates.md 5 · 6, 07-parse-ingest-kb.md 8 · 9).

Collect part (P02, feature `collect_sfn`): 4 collect Lambdas (Python 3.12 zip, arm64, role
`rqa-collect-lambda`) on the bundle that `make build-lambdas` puts in build/lambda/collect ->
state machine `rqa-collect` (role `rqa-sfn-collect`) -> SSM `/rqa/infra/collect_sfn_arn`. The
User-Agent contact comes only from context `collector_contact` (D-028). Q01 adds
`rqa-collect-reason`; Q03 (feature `playwright`, 06 14.3) adds the container Lambda
`rqa-collect-browser` (Chromium + Korean fonts, ingest/collect/browser/Dockerfile, built by
cdk-assets at deploy, role `rqa-collect-lambda`, memory from context `browser_memory_mb`), the
browser states of the state machine and `RQA_COLLECT_BROWSER=on` on the collect Lambdas. Q05
(prop `harness_arn` from RqaAgent, feature harness): the AI assist states of the state machine,
InvokeHarness on its role and `RQA_COLLECT_HARNESS=on` on the collect Lambdas (06 14.4).

Ingest part (P05):
- feature `glue_load`: build/glue (`make build-lambdas`) -> data bucket `glue-assets/` (13 5.1:
  not the CDK asset bucket) -> Glue Python Shell job `rqa-load` (role `rqa-glue`, Python 3.9,
  1 DPU or less, 1 concurrent run, 60 min, 07 9).
- feature `ingest_sfn`: `rqa-manifest-lambda` (zip, build/lambda/manifest), `rqa-parse-lambda`
  (container image from ingest/parse/Dockerfile, built by cdk-assets at deploy) -> state machine
  `rqa-ingest` (role `rqa-sfn-ingest`) -> SSM `/rqa/infra/ingest_sfn_arn`. Needs `glue_load` and
  the KB (`kb_main`) of RqaData.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aws_cdk import Duration, RemovalPolicy, Size, Stack
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_glue as glue
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3_deployment as s3deploy
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.constructs.sfn_collect import INGEST_STATE_MACHINE, CollectStateMachine
from rqa_cdk.constructs.sfn_ingest import IngestStateMachine
from rqa_cdk.models import invoke_arns, runtime_model_ids
from rqa_cdk.nag import acknowledge
from rqa_cdk.stacks.data import DataStack

REPO_ROOT = Path(__file__).resolve().parents[4]
COLLECT_BUNDLE = REPO_ROOT / "build" / "lambda" / "collect"
MANIFEST_BUNDLE = REPO_ROOT / "build" / "lambda" / "manifest"
GLUE_BUNDLE = REPO_ROOT / "build" / "glue"
PARSE_DOCKERFILE = "ingest/parse/Dockerfile"
GLUE_JOB = naming.name("load")
GLUE_ASSETS_PREFIX = "glue-assets/load/"
MANIFEST_FUNCTION = naming.name("manifest", "lambda")
PARSE_FUNCTION = naming.name("parse", "lambda")
# (memory MB, timeout s, ephemeral MB) of the parse container (03 3.3, 07 8.2 Lambda Task limits)
PARSE_SIZE = (3008, 900, 4096)
MANIFEST_SIZE = (512, 60)
# name -> (memory MB, timeout s); handler = ingest.collect.handlers.<name>.handler (03 3.3)
COLLECT_FUNCTIONS: dict[str, tuple[int, int]] = {
    "targets": (512, 120),
    "discover": (512, 300),
    "download": (1024, 300),
    "finalize": (512, 300),
}
# Q01 (06 14.5): reason summary, own role; shorter than the state machine task timeout (150 s)
REASON_FUNCTION = "reason"
REASON_SIZE = (1024, 120)
# Q03 (06 14.3): browser container; timeout under the RenderPage task timeout (150 s)
BROWSER_FUNCTION = "browser"
BROWSER_DOCKERFILE = "ingest/collect/browser/Dockerfile"
BROWSER_TIMEOUT_S = 120
BROWSER_EPHEMERAL_MB = 1024


def check_bundle(path: Path) -> Path:
    for name in [*COLLECT_FUNCTIONS, REASON_FUNCTION]:
        if not (path / "ingest" / "collect" / "handlers" / (name + ".py")).is_file():
            raise ContextError(
                "collect Lambda bundle missing in " + str(path) + ": run `make build-lambdas`"
            )
    return path


def check_manifest_bundle(path: Path) -> Path:
    if not (path / "ingest" / "manifest" / "handler.py").is_file():
        raise ContextError(
            "manifest Lambda bundle missing in " + str(path) + ": run `make build-lambdas`"
        )
    return path


def read_glue_bundle(path: Path) -> dict[str, Any]:
    """build/glue/glue.json, checked: every file it names exists next to it."""
    manifest_file = path / "glue.json"
    if not manifest_file.is_file():
        raise ContextError("Glue bundle missing in " + str(path) + ": run `make build-lambdas`")
    data: dict[str, Any] = json.loads(manifest_file.read_text(encoding="utf-8"))
    for name in [data["script"], *data["extra_py_files"]]:
        if "/" in name or not (path / name).is_file():
            raise ContextError("Glue bundle file missing: " + str(path / name))
    return data


class IngestStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        data: DataStack,
        bundle: Path | None = None,
        harness_arn: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.ctx = ctx
        self.harness_arn = harness_arn
        self.functions: dict[str, lambda_.Function] = {}
        self.glue_job: glue.CfnJob | None = None
        if ctx.feature("collect_sfn"):
            self._collect(ctx, data, check_bundle(bundle or COLLECT_BUNDLE))
        if ctx.feature("glue_load"):
            self.glue_job = self._glue(ctx, data, GLUE_BUNDLE)
        if ctx.feature("ingest_sfn"):
            self._ingest(ctx, data)

    def _collect(self, ctx: Ctx, data: DataStack, bundle: Path) -> None:
        removal = RemovalPolicy.RETAIN if ctx.prodlike else RemovalPolicy.DESTROY
        groups = {
            name: logs.LogGroup(
                self,
                "Logs-" + name,
                log_group_name="/aws/lambda/" + naming.name("collect", name),
                retention=ctx.log_retention,
                removal_policy=removal,
            )
            for name in COLLECT_FUNCTIONS
        }
        browser = ctx.feature("playwright")
        if browser:
            groups[BROWSER_FUNCTION] = logs.LogGroup(
                self,
                "Logs-" + BROWSER_FUNCTION,
                log_group_name="/aws/lambda/" + naming.name("collect", BROWSER_FUNCTION),
                retention=ctx.log_retention,
                removal_policy=removal,
            )
        role = roles.collect_lambda_role(
            self,
            bucket=data.bucket,
            table_arn=data.registry.table_arn,
            key=data.key,
            law_secret_arn=data.law_api_secret.secret_arn,
            log_groups=list(groups.values()),
        )
        code = lambda_.Code.from_asset(str(bundle))
        env = {
            "RQA_ENV": ctx.env,
            "RQA_RUNTIME_PROFILE": "aws",
            "RQA_BUNDLE_ROOT": "/var/task",
            "RQA_DATA_BUCKET": data.bucket.bucket_name,
            "RQA_REGISTRY_TABLE": data.registry.table_name,
            "RQA_LOG_LEVEL": "INFO",
        }
        if ctx.collector_contact:
            env["RQA_COLLECTOR_CONTACT"] = ctx.collector_contact
        if browser:
            env["RQA_COLLECT_BROWSER"] = "on"  # targets: browser rows go to rqa-collect-browser
        if self.harness_arn:
            env["RQA_COLLECT_HARNESS"] = "on"  # download: rule failures go to the Harness (Q05)
        for name, (memory, timeout) in COLLECT_FUNCTIONS.items():
            fn = lambda_.Function(
                self,
                "Collect-" + name,
                function_name=naming.name("collect", name),
                runtime=lambda_.Runtime.PYTHON_3_12,
                architecture=lambda_.Architecture.ARM_64,
                handler="ingest.collect.handlers." + name + ".handler",
                code=code,
                role=role,
                memory_size=memory,
                timeout=Duration.seconds(timeout),
                log_group=groups[name],
                environment=env,
                description="rqa collect " + name + " (06-collect-dates.md 6)",
            )
            acknowledge(
                fn,
                "Python 3.12 is the pinned Lambda runtime of the stack (03-architecture.md 2.1).",
                "AwsSolutions-L1",
            )
            self.functions[name] = fn
        acknowledge(
            role,
            "Object ARNs end in a prefix `/*` (raw/, staging/crawl/, manifests/), the table's "
            "`/index/*` and the log groups' `:*` streams; no action wildcard.",
            "AwsSolutions-IAM5",
        )
        self.functions[REASON_FUNCTION] = self._reason(ctx, data, code, env, removal)
        if browser:
            self.functions[BROWSER_FUNCTION] = self._browser(ctx, role, env, groups)
        sfn_role = roles.collect_sfn_role(
            self,
            function_arns=[f.function_arn for f in self.functions.values()],
            ingest_state_machine=INGEST_STATE_MACHINE,
            harness_arn=self.harness_arn,
        )
        acknowledge(
            sfn_role,
            "Lambda version tails `:*` of the collect functions and `rqa-ingest:*` executions.",
            "AwsSolutions-IAM5",
        )
        machine = CollectStateMachine(
            self,
            "CollectSfn",
            function_arns={k: f.function_arn for k, f in self.functions.items()},
            role=sfn_role,
            map_concurrency=ctx.map_concurrency,
            harness_arn=self.harness_arn,
        )
        self.collect_sfn = machine.state_machine
        acknowledge(
            self.collect_sfn,
            "Execution history and the run summary in S3 are the 1st-phase record; state machine "
            "logs and X-Ray come with the observability stack (Q18).",
            "AwsSolutions-SF1",
            "AwsSolutions-SF2",
        )
        acknowledge(
            self.collect_sfn,
            "The ${...} names in the definition are DefinitionSubstitutions, filled by "
            "CloudFormation (ingest/sfn/collect.asl.json keeps them as the source of truth).",
            "CloudFormation-Validate::E1029",
        )
        name = naming.ssm_infra("RQA_COLLECT_SFN_ARN")
        ssm.StringParameter(
            self,
            "Param-collect_sfn_arn",
            parameter_name=name,
            string_value=self.collect_sfn.state_machine_arn,
            description="rqa infra value (03-architecture.md 4.4)",
        )

    def _reason(
        self,
        ctx: Ctx,
        data: DataStack,
        code: lambda_.Code,
        env: dict[str, str],
        removal: RemovalPolicy,
    ) -> lambda_.Function:
        """`rqa-collect-reason` (Q01, 06 14.5): one step after the date step, own role."""
        name = naming.name("collect", REASON_FUNCTION)
        group = logs.LogGroup(
            self,
            "Logs-" + REASON_FUNCTION,
            log_group_name="/aws/lambda/" + name,
            retention=ctx.log_retention,
            removal_policy=removal,
        )
        role = roles.collect_reason_role(
            self,
            bucket=data.bucket,
            table_arn=data.registry.table_arn,
            key=data.key,
            model_arns=invoke_arns(self, runtime_model_ids()),
            log_group=group,
        )
        acknowledge(
            role,
            "raw/* objects, the log group's `:*` streams and the foundation models behind the "
            "inference profile in any region (the profile routes the call); no action wildcard.",
            "AwsSolutions-IAM5",
        )
        memory, timeout = REASON_SIZE
        fn = lambda_.Function(
            self,
            "Collect-" + REASON_FUNCTION,
            function_name=name,
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler="ingest.collect.handlers." + REASON_FUNCTION + ".handler",
            code=code,
            role=role,
            memory_size=memory,
            timeout=Duration.seconds(timeout),
            log_group=group,
            environment={k: v for k, v in env.items() if k != "RQA_COLLECTOR_CONTACT"}
            | {"RQA_REGION": self.region},
            description="rqa collect reason summary (06-collect-dates.md 14.5)",
        )
        acknowledge(
            fn,
            "Python 3.12 is the pinned Lambda runtime of the stack (03-architecture.md 2.1).",
            "AwsSolutions-L1",
        )
        return fn

    def _browser(
        self,
        ctx: Ctx,
        role: iam.IRole,
        env: dict[str, str],
        groups: dict[str, logs.LogGroup],
    ) -> lambda_.Function:
        """`rqa-collect-browser` (Q03, 06 14.3): renders, writes nothing; same role (13 3.5)."""
        return lambda_.DockerImageFunction(
            self,
            "Collect-" + BROWSER_FUNCTION,
            function_name=naming.name("collect", BROWSER_FUNCTION),
            code=lambda_.DockerImageCode.from_image_asset(
                str(REPO_ROOT),
                file=BROWSER_DOCKERFILE,
                platform=ecr_assets.Platform.LINUX_ARM64,
            ),
            architecture=lambda_.Architecture.ARM_64,
            role=role,
            memory_size=ctx.browser_memory_mb,
            timeout=Duration.seconds(BROWSER_TIMEOUT_S),
            ephemeral_storage_size=Size.mebibytes(BROWSER_EPHEMERAL_MB),
            log_group=groups[BROWSER_FUNCTION],
            environment={
                k: v
                for k, v in env.items()
                if k in ("RQA_ENV", "RQA_LOG_LEVEL", "RQA_COLLECTOR_CONTACT")
            },
            description="rqa collect browser: Playwright render (06-collect-dates.md 14.3)",
        )

    def _log_group(self, ctx: Ctx, construct_id: str, name: str) -> logs.LogGroup:
        return logs.LogGroup(
            self,
            construct_id,
            log_group_name=name,
            retention=ctx.log_retention,
            removal_policy=RemovalPolicy.RETAIN if ctx.prodlike else RemovalPolicy.DESTROY,
        )

    def _glue(self, ctx: Ctx, data: DataStack, path: Path) -> glue.CfnJob:
        """`glue-assets/load/` + Glue job `rqa-load` (07 9, 13 3.5 · 5.1)."""
        if data.cluster is None:
            raise ContextError("feature glue_load needs Aurora (layer aurora) in RqaData")
        bundle = read_glue_bundle(path)
        deployment = s3deploy.BucketDeployment(
            self,
            "GlueAssets",
            sources=[s3deploy.Source.asset(str(path))],
            destination_bucket=data.bucket,
            destination_key_prefix=GLUE_ASSETS_PREFIX,
            server_side_encryption_aws_kms_key_id=data.key.key_id,
            server_side_encryption=s3deploy.ServerSideEncryption.AWS_KMS,
            prune=True,
            retain_on_delete=False,
            memory_limit=512,
        )
        # The handler is a stack-level singleton (`Custom::CDKBucketDeployment...`), not a child.
        for child in self.node.children:
            if isinstance(child, Construct) and child.node.id.startswith(
                "Custom::CDKBucketDeployment"
            ):
                acknowledge(
                    child,
                    "BucketDeployment is CDK's own handler (13 5: internal role, excluded from the "
                    "IAM test); it copies the CDK asset into glue-assets/load/ only.",
                    "AwsSolutions-IAM4",
                    "AwsSolutions-IAM5",
                    "AwsSolutions-L1",
                )
        role = roles.glue_role(
            self,
            bucket=data.bucket,
            table_arn=data.registry.table_arn,
            key=data.key,
            cluster_arn=data.cluster.cluster_arn,
            etl_secret_arn=data.user_secrets["rqa_etl"].secret_arn,
        )
        acknowledge(
            role,
            "Object ARNs end in a prefix `/*` (parsed/, staging/, glue-assets/, curated/kb/, kg/) "
            "and the log ARN in `/aws-glue/*`; no action wildcard, no AWSGlueServiceRole.",
            "AwsSolutions-IAM5",
        )
        s3_base = "s3://" + data.bucket.bucket_name + "/" + GLUE_ASSETS_PREFIX
        job = glue.CfnJob(
            self,
            "LoadJob",
            name=GLUE_JOB,
            description="rqa-load: meta.clause, kg, review.item, curated/kb/, registry (07 9)",
            role=role.role_arn,
            command=glue.CfnJob.JobCommandProperty(
                name="pythonshell",
                python_version="3.9",
                script_location=s3_base + bundle["script"],
            ),
            glue_version="3.0",
            max_capacity=1.0,
            max_retries=0,
            timeout=60,
            execution_property=glue.CfnJob.ExecutionPropertyProperty(max_concurrent_runs=1),
            default_arguments={
                "--extra-py-files": ",".join(s3_base + f for f in bundle["extra_py_files"]),
                "--additional-python-modules": ",".join(bundle["additional_python_modules"]),
                "--data_bucket": data.bucket.bucket_name,
                "--registry_table": data.registry.table_name,
                "--cluster_arn": data.cluster.cluster_arn,
                "--secret_arn": data.user_secrets["rqa_etl"].secret_arn,
                "--kb_prefix": "curated/kb/",
                "--dry_run": "false",
            },
        )
        job.node.add_dependency(deployment)
        acknowledge(
            job,
            "Python Shell job without bookmarks; its logs hold run ids and counts only (no "
            "secrets). A Glue security configuration comes with the observability stack (Q18).",
            "AwsSolutions-GL1",
            "AwsSolutions-GL3",
        )
        return job

    def _ingest(self, ctx: Ctx, data: DataStack) -> None:
        """`rqa-manifest-lambda` + `rqa-parse-lambda` -> `rqa-ingest` -> SSM (07 8)."""
        if self.glue_job is None:
            raise ContextError("feature ingest_sfn needs feature glue_load")
        if data.kb is None:
            raise ContextError("feature ingest_sfn needs the KB (feature kb_main) in RqaData")
        env = {
            "RQA_ENV": ctx.env,
            "RQA_RUNTIME_PROFILE": "aws",
            "RQA_BUNDLE_ROOT": "/var/task",
            "RQA_DATA_BUCKET": data.bucket.bucket_name,
            "RQA_REGISTRY_TABLE": data.registry.table_name,
            "RQA_LOG_LEVEL": "INFO",
        }
        manifest_logs = self._log_group(ctx, "Logs-manifest", "/aws/lambda/" + MANIFEST_FUNCTION)
        manifest_role = roles.manifest_lambda_role(
            self, bucket=data.bucket, key=data.key, log_group=manifest_logs
        )
        memory, timeout = MANIFEST_SIZE
        manifest_fn = lambda_.Function(
            self,
            "Manifest",
            function_name=MANIFEST_FUNCTION,
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler="ingest.manifest.handler.handler",
            code=lambda_.Code.from_asset(str(check_manifest_bundle(MANIFEST_BUNDLE))),
            role=manifest_role,
            memory_size=memory,
            timeout=Duration.seconds(timeout),
            log_group=manifest_logs,
            environment=env,
            description="rqa ValidateManifest (07 8.2)",
        )
        acknowledge(
            manifest_fn,
            "Python 3.12 is the pinned Lambda runtime of the stack (03-architecture.md 2.1).",
            "AwsSolutions-L1",
        )
        parse_logs = self._log_group(ctx, "Logs-parse", "/aws/lambda/" + PARSE_FUNCTION)
        parse_role = roles.parse_lambda_role(
            self,
            bucket=data.bucket,
            table_arn=data.registry.table_arn,
            key=data.key,
            log_group=parse_logs,
        )
        memory, timeout, ephemeral = PARSE_SIZE
        parse_fn = lambda_.DockerImageFunction(
            self,
            "Parse",
            function_name=PARSE_FUNCTION,
            code=lambda_.DockerImageCode.from_image_asset(
                str(REPO_ROOT),
                file=PARSE_DOCKERFILE,
                platform=ecr_assets.Platform.LINUX_ARM64,
            ),
            architecture=lambda_.Architecture.ARM_64,
            role=parse_role,
            memory_size=memory,
            timeout=Duration.seconds(timeout),
            ephemeral_storage_size=Size.mebibytes(ephemeral),
            log_group=parse_logs,
            environment={k: v for k, v in env.items() if k != "RQA_BUNDLE_ROOT"},
            description="rqa parse: adapter -> blocks -> clauses (07 3 · 4)",
        )
        self.functions["manifest"] = manifest_fn
        self.functions["parse"] = parse_fn
        for role in (manifest_role, parse_role):
            acknowledge(
                role,
                "Object ARNs end in a prefix `/*` and the log group in `:*`; no action wildcard.",
                "AwsSolutions-IAM5",
            )
        sfn_role = roles.ingest_sfn_role(
            self,
            function_arns=[manifest_fn.function_arn, parse_fn.function_arn],
            glue_job_name=GLUE_JOB,
            kb_arn=data.kb.kb_arn,
            bucket=data.bucket,
            table_arn=data.registry.table_arn,
            key=data.key,
        )
        acknowledge(
            sfn_role,
            "Lambda version tails `:*` of the 2 functions and object ARNs ending in manifests/* "
            "and staging/*; no action wildcard.",
            "AwsSolutions-IAM5",
        )
        machine = IngestStateMachine(
            self,
            "IngestSfn",
            substitutions={
                "ManifestFunctionArn": manifest_fn.function_arn,
                "ParseFunctionArn": parse_fn.function_arn,
                "RegistryTableName": data.registry.table_name,
                "DataBucketName": data.bucket.bucket_name,
                "GlueJobName": GLUE_JOB,
                "KbId": data.kb.kb_id,
                "KbDataSourceId": data.kb.data_source_id,
            },
            role=sfn_role,
            map_concurrency=ctx.map_concurrency,
        )
        machine.state_machine.node.add_dependency(self.glue_job)
        self.ingest_sfn = machine.state_machine
        acknowledge(
            self.ingest_sfn,
            "Execution history and the run summary in S3 are the 1st-phase record; state machine "
            "logs and X-Ray come with the observability stack (Q18).",
            "AwsSolutions-SF1",
            "AwsSolutions-SF2",
        )
        acknowledge(
            self.ingest_sfn,
            "The ${...} names in the definition are DefinitionSubstitutions, filled by "
            "CloudFormation (ingest/sfn/ingest.asl.json keeps them as the source of truth).",
            "CloudFormation-Validate::E1029",
        )
        ssm.StringParameter(
            self,
            "Param-ingest_sfn_arn",
            parameter_name=naming.ssm_infra("RQA_INGEST_SFN_ARN"),
            string_value=self.ingest_sfn.state_machine_arn,
            description="rqa infra value (03-architecture.md 4.4)",
        )
