"""CognitoCallback custom resource (13-infra-security-ops.md 3.6, D-096 · D-100).

A Python 3.12 arm64 Lambda (`rqa-web-cfg`, role `rqa-webcfg-lambda`) behind the CDK Provider
framework. The bundle is assembled at synth time without Docker into
build/lambda/web-cfg/ (rqa_cdk/webcfg/ only; boto3 is the Lambda runtime's). The resource runs
again when the CloudFront URL or RqaData's SPA client settings hash changes.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from aws_cdk import CustomResource, Duration, RemovalPolicy
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import custom_resources as cr
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.nag import acknowledge

REPO_ROOT = Path(__file__).resolve().parents[4]
BUNDLE_DIR = REPO_ROOT / "build" / "lambda" / "web-cfg"
HANDLER = "rqa_cdk.webcfg.handler.on_event"


def build_bundle(target: Path = BUNDLE_DIR, repo: Path = REPO_ROOT) -> Path:
    if target.exists():
        shutil.rmtree(target)
    (target / "rqa_cdk" / "webcfg").mkdir(parents=True)
    shutil.copy2(repo / "infra/cdk/rqa_cdk/__init__.py", target / "rqa_cdk" / "__init__.py")
    for path in sorted((repo / "infra/cdk/rqa_cdk/webcfg").glob("*.py")):
        shutil.copy2(path, target / "rqa_cdk" / "webcfg" / path.name)
    return target


class CognitoCallback(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        user_pool_id: str,
        user_pool_arn: str,
        client_id: str,
        url: str,
        config_hash: str,
        removal: RemovalPolicy,
    ) -> None:
        super().__init__(scope, construct_id)
        handler_logs = logs.LogGroup(
            self,
            "HandlerLogs",
            log_group_name="/aws/lambda/" + naming.WEB_CFG_FUNCTION,
            retention=ctx.log_retention,
            removal_policy=removal,
        )
        role = roles.webcfg_lambda_role(self, user_pool_arn=user_pool_arn, log_group=handler_logs)
        self.function = lambda_.Function(
            self,
            "Handler",
            function_name=naming.WEB_CFG_FUNCTION,
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler=HANDLER,
            code=lambda_.Code.from_asset(str(build_bundle())),
            role=role,
            timeout=Duration.seconds(60),
            memory_size=128,
            log_group=handler_logs,
            environment={"RQA_LOG_LEVEL": "INFO"},
            description="Adds the CloudFront root to the SPA client's callback URLs",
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
            self, "ProviderLogs", retention=ctx.log_retention, removal_policy=removal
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
            resource_type="Custom::CognitoCallback",
            properties={
                "UserPoolId": user_pool_id,
                "ClientId": client_id,
                "Url": url,
                "ConfigHash": config_hash,
            },
        )
