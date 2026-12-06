"""AuroraDdl custom resource (13-infra-security-ops.md 3.3, 03-architecture.md 3.3).

A Python 3.12 arm64 Lambda (`rqa-aurora-ddl`, role `rqa-ddl-lambda`) behind the CDK Provider
framework. The Lambda bundle is assembled at synth time without Docker into
build/lambda/aurora-ddl/ with repository paths kept: rqa_cdk/ddl/, the rqa_common modules the
handler imports (no pydantic), and db/migrations/. The resource runs again when the migrations
folder hash changes; Delete does nothing.
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from pathlib import Path

from aws_cdk import CustomResource, Duration, RemovalPolicy
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_rds as rds
from aws_cdk import aws_secretsmanager as sm
from aws_cdk import custom_resources as cr
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.ddl.migrate import folder_hash, load_migrations
from rqa_cdk.nag import acknowledge

REPO_ROOT = Path(__file__).resolve().parents[4]
MIGRATIONS = REPO_ROOT / "db" / "migrations"
BUNDLE_DIR = REPO_ROOT / "build" / "lambda" / "aurora-ddl"
FUNCTION_NAME = naming.name("aurora", "ddl")
HANDLER = "rqa_cdk.ddl.handler.on_event"
# rqa_common modules the handler imports (aurora -> errors -> enums). Kept short on purpose.
RQA_COMMON_FILES = ("__init__.py", "aurora.py", "errors.py", "enums.py")


def build_bundle(target: Path = BUNDLE_DIR, repo: Path = REPO_ROOT) -> Path:
    """Copy the handler, its rqa_common modules and db/migrations into `target` (fresh)."""
    load_migrations(repo / "db" / "migrations")  # a broken migration set fails synth here
    if target.exists():
        shutil.rmtree(target)
    (target / "rqa_cdk" / "ddl").mkdir(parents=True)
    shutil.copy2(repo / "infra/cdk/rqa_cdk/__init__.py", target / "rqa_cdk" / "__init__.py")
    for path in sorted((repo / "infra/cdk/rqa_cdk/ddl").glob("*.py")):
        shutil.copy2(path, target / "rqa_cdk" / "ddl" / path.name)
    (target / "rqa_common").mkdir()
    for name in RQA_COMMON_FILES:
        shutil.copy2(repo / "common/rqa_common" / name, target / "rqa_common" / name)
    shutil.copytree(repo / "db" / "migrations", target / "db" / "migrations")
    return target


class AuroraDdl(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        cluster: rds.DatabaseCluster,
        user_secrets: Mapping[str, sm.ISecret],
        key: kms.IKey,
        removal: RemovalPolicy,
    ) -> None:
        super().__init__(scope, construct_id)
        if cluster.secret is None:
            raise ValueError("the cluster needs a master secret (manage_master_user_password)")
        master_arn = cluster.secret.secret_arn
        retention = ctx.log_retention
        handler_logs = logs.LogGroup(
            self,
            "HandlerLogs",
            log_group_name="/aws/lambda/" + FUNCTION_NAME,
            retention=retention,
            removal_policy=removal,
        )
        role = roles.ddl_lambda_role(
            self,
            cluster_arn=cluster.cluster_arn,
            secret_arns=[master_arn, *(s.secret_arn for s in user_secrets.values())],
            key=key,
            log_group=handler_logs,
        )
        self.function = lambda_.Function(
            self,
            "Handler",
            function_name=FUNCTION_NAME,
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler=HANDLER,
            code=lambda_.Code.from_asset(str(build_bundle())),
            role=role,
            timeout=Duration.seconds(900),
            memory_size=256,
            log_group=handler_logs,
            environment={"RQA_BUNDLE_ROOT": "/var/task", "RQA_LOG_LEVEL": "INFO"},
            description="Applies db/migrations and DB users at deploy time (AuroraDdl)",
        )
        acknowledge(
            self.function,
            "Python 3.12 is the pinned Lambda runtime of the stack (03-architecture.md 2.1).",
            "AwsSolutions-L1",
        )
        acknowledge(
            role,
            "Only the ARN tail `:*` of this function's own log group (log streams).",
            "AwsSolutions-IAM5",
        )
        provider_logs = logs.LogGroup(
            self, "ProviderLogs", retention=retention, removal_policy=removal
        )
        provider = cr.Provider(
            self, "Provider", on_event_handler=self.function, log_group=provider_logs
        )
        acknowledge(
            provider,
            "CDK Provider framework internals (managed policy, runtime, invoke ARN tail).",
            "AwsSolutions-IAM4",
            "AwsSolutions-IAM5",
            "AwsSolutions-L1",
        )
        self.resource = CustomResource(
            self,
            "Resource",
            service_token=provider.service_token,
            resource_type="Custom::AuroraDdl",
            properties={
                "ClusterArn": cluster.cluster_arn,
                "MasterSecretArn": master_arn,
                "Database": naming.AURORA_DATABASE,
                "UserSecrets": {user: s.secret_arn for user, s in sorted(user_secrets.items())},
                "MigrationsHash": folder_hash(MIGRATIONS),
            },
        )
        # The writer instance must exist before the handler talks to the cluster.
        self.resource.node.add_dependency(cluster)
        for secret in user_secrets.values():
            self.resource.node.add_dependency(secret)
