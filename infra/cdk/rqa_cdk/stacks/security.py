"""RqaSecurity: kept across daily teardown (13-infra-security-ops.md 3.1).

CloudTrail management-event trail + its log bucket (SSE-S3, 90-day expiry, never auto-emptied) and
the account-level IAM Access Analyzer. `make down` / `make down-all` leave this stack alone.
Q17 (feature `oidc_ci`, 13 3.1 · 5.2): the GitHub OIDC provider (or the account's existing one,
context `github_oidc_provider_arn`) and the two roles `rqa-ci-github` (eval, `main` only) and
`rqa-cd-github` (deploy, approval environment). No permission boundary (D-103).
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_accessanalyzer as accessanalyzer
from aws_cdk import aws_cloudtrail as cloudtrail
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.models import eval_model_ids, invoke_arns, rerank_model_arn
from rqa_cdk.nag import acknowledge

TRAIL_LOG_DAYS = 90


class SecurityStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, ctx: Ctx, **kwargs: Any) -> None:
        super().__init__(scope, construct_id, **kwargs)
        removal = RemovalPolicy.RETAIN if ctx.prodlike else RemovalPolicy.DESTROY
        self.trail_bucket = s3.Bucket(
            self,
            "TrailBucket",
            bucket_name=naming.bucket(ctx, "trail"),
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            lifecycle_rules=[
                s3.LifecycleRule(id="expire", expiration=Duration.days(TRAIL_LOG_DAYS))
            ],
            removal_policy=removal,
            # No auto_delete_objects: the trail is never emptied by accident (6.4).
        )
        acknowledge(
            self.trail_bucket,
            "The trail log bucket would log into itself; CloudTrail records the API calls.",
            "AwsSolutions-S1",
        )
        self.trail = cloudtrail.Trail(
            self,
            "Trail",
            trail_name=naming.name("trail"),
            bucket=self.trail_bucket,
            management_events=cloudtrail.ReadWriteType.ALL,
            include_global_service_events=True,
            is_multi_region_trail=True,
            enable_file_validation=True,
            send_to_cloud_watch_logs=False,
        )
        self.analyzer = accessanalyzer.CfnAnalyzer(
            self, "AccessAnalyzer", type="ACCOUNT", analyzer_name=naming.name("access-analyzer")
        )
        self.ci_role: iam.Role | None = None
        self.cd_role: iam.Role | None = None
        if ctx.feature("oidc_ci"):
            self._github(ctx, removal)

    def _github(self, ctx: Ctx, removal: RemovalPolicy) -> None:
        """GitHub OIDC provider + `rqa-ci-github` · `rqa-cd-github` (13 5.2, D-168)."""
        if ctx.github_oidc_provider_arn:
            provider: iam.IOidcProvider = iam.OidcProviderNative.from_oidc_provider_arn(
                self, "GithubOidc", ctx.github_oidc_provider_arn
            )
        else:
            provider = iam.OidcProviderNative(
                self,
                "GithubOidc",
                url="https://" + roles.GITHUB_OIDC_HOST,
                client_ids=[roles.GITHUB_AUDIENCE],
                removal_policy=removal,
            )
        rerank = ctx.feature("rerank")
        self.ci_role = roles.ci_github_role(
            self,
            provider_arn=provider.oidc_provider_arn,
            repo=ctx.github_repo,
            data_bucket=naming.bucket(ctx, "data"),
            model_arns=invoke_arns(self, eval_model_ids()),
            rerank_region=ctx.rerank_region if rerank else None,
            rerank_model_arn=rerank_model_arn(self, ctx.rerank_region) if rerank else None,
        )
        acknowledge(
            self.ci_role,
            "Rerank takes Resource * only (region condition); the other wildcards are ARN tails: "
            "secret suffixes, knowledge-base/* (the KB id is made later in RqaData), "
            "/rqa/models/* and /rqa/infra/*, the data bucket prefixes eval/* and raw/*, KMS keys "
            "limited to alias/rqa-data by condition, and the foundation models a global "
            "inference profile routes to.",
            "AwsSolutions-IAM5",
        )
        self.cd_role = roles.cd_github_role(
            self,
            provider_arn=provider.oidc_provider_arn,
            repo=ctx.github_repo,
            environment=ctx.github_env,
        )
        acknowledge(
            self.cd_role,
            "The only wildcard is the ARN tail /rqa/infra/* (the outputs the deploy job reads).",
            "AwsSolutions-IAM5",
        )
