"""RqaIngest, P02 collect part (13-infra-security-ops.md 3.5, 06-collect-dates.md 5 · 6).

4 collect Lambdas (Python 3.12 zip, arm64, role `rqa-collect-lambda`) on the bundle that
`make build-lambdas` puts in build/lambda/collect -> state machine `rqa-collect` (role
`rqa-sfn-collect`) -> SSM `/rqa/infra/collect_sfn_arn`. The User-Agent contact comes only from
context `collector_contact` (D-028). The ingest part (`rqa-ingest`, Glue) is P05.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.constructs.sfn_collect import INGEST_STATE_MACHINE, CollectStateMachine
from rqa_cdk.nag import acknowledge
from rqa_cdk.stacks.data import DataStack

REPO_ROOT = Path(__file__).resolve().parents[4]
COLLECT_BUNDLE = REPO_ROOT / "build" / "lambda" / "collect"
# name -> (memory MB, timeout s); handler = ingest.collect.handlers.<name>.handler (03 3.3)
COLLECT_FUNCTIONS: dict[str, tuple[int, int]] = {
    "targets": (512, 120),
    "discover": (512, 300),
    "download": (1024, 300),
    "finalize": (512, 300),
}


def check_bundle(path: Path) -> Path:
    for name in COLLECT_FUNCTIONS:
        if not (path / "ingest" / "collect" / "handlers" / (name + ".py")).is_file():
            raise ContextError(
                "collect Lambda bundle missing in " + str(path) + ": run `make build-lambdas`"
            )
    return path


class IngestStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        data: DataStack,
        bundle: Path | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.ctx = ctx
        self.functions: dict[str, lambda_.Function] = {}
        if ctx.feature("collect_sfn"):
            self._collect(ctx, data, check_bundle(bundle or COLLECT_BUNDLE))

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
        sfn_role = roles.collect_sfn_role(
            self,
            function_arns=[f.function_arn for f in self.functions.values()],
            ingest_state_machine=INGEST_STATE_MACHINE,
        )
        acknowledge(
            sfn_role,
            "Lambda version tails `:*` of the 4 collect functions and `rqa-ingest:*` executions.",
            "AwsSolutions-IAM5",
        )
        machine = CollectStateMachine(
            self,
            "CollectSfn",
            function_arns={k: f.function_arn for k, f in self.functions.items()},
            role=sfn_role,
            map_concurrency=ctx.map_concurrency,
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
