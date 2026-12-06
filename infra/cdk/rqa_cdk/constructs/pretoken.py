"""Pre token generation trigger `rqa-pretoken` of the User Pool (Q13, feature `pretoken_lambda`,
13 2.2, H-42). The zip is assembled at synth time into build/lambda/pretoken/ (rqa_cdk/pretoken/
only, no dependencies), like the CognitoCallback handler."""

from __future__ import annotations

import shutil
from pathlib import Path

from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.nag import acknowledge

REPO_ROOT = Path(__file__).resolve().parents[4]
BUNDLE_DIR = REPO_ROOT / "build" / "lambda" / "pretoken"
HANDLER = "rqa_cdk.pretoken.handler.handler"


def build_bundle(target: Path = BUNDLE_DIR, repo: Path = REPO_ROOT) -> Path:
    if target.exists():
        shutil.rmtree(target)
    (target / "rqa_cdk" / "pretoken").mkdir(parents=True)
    shutil.copy2(repo / "infra/cdk/rqa_cdk/__init__.py", target / "rqa_cdk" / "__init__.py")
    for path in sorted((repo / "infra/cdk/rqa_cdk/pretoken").glob("*.py")):
        shutil.copy2(path, target / "rqa_cdk" / "pretoken" / path.name)
    return target


class PreTokenTrigger(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        pool: cognito.UserPool,
        removal: RemovalPolicy,
    ) -> None:
        super().__init__(scope, construct_id)
        group = logs.LogGroup(
            self,
            "Logs",
            log_group_name="/aws/lambda/" + naming.PRETOKEN_FUNCTION,
            retention=ctx.log_retention,
            removal_policy=removal,
        )
        role = roles.pretoken_lambda_role(self, log_group=group)
        self.function = lambda_.Function(
            self,
            "Handler",
            function_name=naming.PRETOKEN_FUNCTION,
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.ARM_64,
            handler=HANDLER,
            code=lambda_.Code.from_asset(str(build_bundle())),
            role=role,
            timeout=Duration.seconds(5),
            memory_size=128,
            log_group=group,
            description="rqa_role claim from the Cognito groups (09-retrieval-agent.md 10)",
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
        pool.add_trigger(
            cognito.UserPoolOperation.PRE_TOKEN_GENERATION_CONFIG,
            self.function,
            lambda_version=cognito.LambdaVersion.V2_0,
        )
