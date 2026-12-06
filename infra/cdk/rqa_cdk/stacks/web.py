"""RqaWeb, phase 1 (13-infra-security-ops.md 3.6, 11-web.md 1 · 6, P07).

S3 SPA bucket `rqa-web-{account}` (OAC only, TLS) -> FastAPI container Lambda `rqa-web-api`
(arm64, LWA, 120 s, reserved concurrency `web_reserved_concurrency`, role `rqa-web-api`, no
`RQA_AUTH_MODE`) -> Function URL (AWS_IAM, RESPONSE_STREAM) -> CloudFront: default S3 (OAC) with
the SPA fallback CloudFront Function, `/api/*` to the Function URL (OAC, CachingDisabled,
AllViewerExceptHostHeader, every method, no compression), one response headers policy (CSP with
the Cognito hosts, HSTS, nosniff), no custom error responses, no WAF -> resource policy of the
function: `lambda:InvokeFunctionUrl` AND `lambda:InvokeFunction` for cloudfront.amazonaws.com
with the distribution ARN (both added by `FunctionUrlOrigin.with_origin_access_control` in
aws-cdk-lib 2.278; the synth test checks them) -> `BucketDeployment` of the SPA build (when
web/spa/dist exists) and `/config.json` from `Source.jsonData` (no-cache) -> CognitoCallback
-> SSM `/rqa/infra/web_url`. Cognito lives in RqaData (D-100); the Runtime ARN comes from RqaAgent.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.constructs.cognito_callback import CognitoCallback
from rqa_cdk.models import REPO_ROOT
from rqa_cdk.nag import acknowledge
from rqa_cdk.stacks.agent import AgentStack
from rqa_cdk.stacks.data import DataStack

WEB_DOCKERFILE = "web/api/Dockerfile"
SPA_DIST = REPO_ROOT / "web" / "spa" / "dist"
CONFIG_FILE = "config.json"
API_PATH = "/api/*"
WEB_API_TIMEOUT_S = 120
WEB_API_MEMORY_MB = 1024
# SPA fallback (11-web.md 6): a path without a file extension -> /index.html (viewer-request).
SPA_FALLBACK_JS = """function handler(event) {
  var request = event.request;
  var uri = request.uri;
  var last = uri.substring(uri.lastIndexOf('/') + 1);
  if (last.indexOf('.') === -1) {
    request.uri = '/index.html';
  }
  return request;
}
"""


def content_security_policy(cognito_domain: str, region: str) -> str:
    """CSP of 11-web.md 6: the Hosted UI domain and cognito-idp (Amplify token refresh)."""
    return (
        "default-src 'self'; connect-src 'self' https://"
        + cognito_domain
        + " https://cognito-idp."
        + region
        + ".amazonaws.com; frame-ancestors 'none'"
    )


class WebStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        data: DataStack,
        agent: AgentStack | None,
        spa_dist: Path | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.ctx = ctx
        if data.user_pool is None or data.spa_client is None or data.cognito_domain is None:
            raise ContextError("layer web needs feature cognito (RqaData)")
        removal = RemovalPolicy.RETAIN if ctx.prodlike else RemovalPolicy.DESTROY
        self.bucket: s3.Bucket | None = None
        self.function: lambda_.DockerImageFunction | None = None
        self.function_url: lambda_.FunctionUrl | None = None
        headers = self._headers(data.cognito_domain)

        api_behavior: cloudfront.BehaviorOptions | None = None
        if ctx.feature("web_api"):
            api_behavior = self._api(ctx, data, agent, removal, headers)
        default_behavior = (
            self._spa_behavior(removal, headers) if ctx.feature("spa") else api_behavior
        )
        if default_behavior is None:
            raise ContextError("layer web needs feature spa or web_api")
        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            comment="rqa web (11-web.md)",
            default_behavior=default_behavior,
            additional_behaviors={API_PATH: api_behavior}
            if api_behavior is not None and default_behavior is not api_behavior
            else None,
            default_root_object="index.html",
            price_class=cloudfront.PriceClass.PRICE_CLASS_200,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
        )
        acknowledge(
            self.distribution,
            "Phase 1 has one Cognito user: no WAF, geo restriction or access logs (11-web.md 6, "
            "13 12); the default CloudFront certificate (no custom domain) fixes the TLS policy.",
            "AwsSolutions-CFR1",
            "AwsSolutions-CFR2",
            "AwsSolutions-CFR3",
            "AwsSolutions-CFR4",
        )
        self.url = "https://" + self.distribution.distribution_domain_name
        if self.bucket is not None:
            self._deploy_spa(ctx, data, spa_dist or SPA_DIST)
        self.callback = CognitoCallback(
            self,
            "CognitoCallback",
            ctx=ctx,
            user_pool_id=data.user_pool.user_pool_id,
            user_pool_arn=data.user_pool.user_pool_arn,
            client_id=data.spa_client.user_pool_client_id,
            url=self.url + "/",
            config_hash=data.spa_client_config_hash or "",
            removal=removal,
        )
        ssm.StringParameter(
            self,
            "Param-web_url",
            parameter_name=naming.ssm_infra("RQA_WEB_URL"),
            string_value=self.url,
            description="rqa infra value (03-architecture.md 4.4)",
        )

    def _headers(self, cognito_domain: str) -> cloudfront.ResponseHeadersPolicy:
        return cloudfront.ResponseHeadersPolicy(
            self,
            "SecurityHeaders",
            comment="rqa CSP, HSTS, nosniff (11-web.md 6 · 8)",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_security_policy=cloudfront.ResponseHeadersContentSecurityPolicy(
                    content_security_policy=content_security_policy(
                        cognito_domain, self.ctx.region
                    ),
                    override=True,
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.days(365),
                    include_subdomains=True,
                    override=True,
                ),
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(override=True),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY, override=True
                ),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True,
                ),
            ),
        )

    def _spa_behavior(
        self, removal: RemovalPolicy, headers: cloudfront.ResponseHeadersPolicy
    ) -> cloudfront.BehaviorOptions:
        bucket = s3.Bucket(
            self,
            "SpaBucket",
            bucket_name=naming.bucket(self.ctx, "web"),
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            removal_policy=removal,
            auto_delete_objects=removal == RemovalPolicy.DESTROY,
        )
        acknowledge(
            bucket,
            "Static SPA files rebuilt at every deploy: no access log bucket (single user, 13 12).",
            "AwsSolutions-S1",
        )
        self.bucket = bucket
        fallback = cloudfront.Function(
            self,
            "SpaFallback",
            code=cloudfront.FunctionCode.from_inline(SPA_FALLBACK_JS),
            runtime=cloudfront.FunctionRuntime.JS_2_0,
            comment="paths without an extension -> /index.html (11-web.md 6)",
        )
        return cloudfront.BehaviorOptions(
            origin=origins.S3BucketOrigin.with_origin_access_control(bucket),
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
            compress=True,
            response_headers_policy=headers,
            function_associations=[
                cloudfront.FunctionAssociation(
                    function=fallback, event_type=cloudfront.FunctionEventType.VIEWER_REQUEST
                )
            ],
        )

    def _api(
        self,
        ctx: Ctx,
        data: DataStack,
        agent: AgentStack | None,
        removal: RemovalPolicy,
        headers: cloudfront.ResponseHeadersPolicy,
    ) -> cloudfront.BehaviorOptions:
        if data.cluster is None:
            raise ContextError("feature web_api needs Aurora (layer aurora)")
        if agent is None or agent.runtime_arn is None:
            raise ContextError("feature web_api needs the Runtime (layer agent, feature runtime)")
        pool, client = data.user_pool, data.spa_client
        if pool is None or client is None:  # pragma: no cover - checked in __init__
            raise ContextError("layer web needs feature cognito (RqaData)")
        app_secret = data.user_secrets["rqa_app"]
        log_group = logs.LogGroup(
            self,
            "WebApiLogs",
            log_group_name="/aws/lambda/" + naming.WEB_API_FUNCTION,
            retention=ctx.log_retention,
            removal_policy=removal,
        )
        role = roles.web_api_role(
            self,
            cluster_arn=data.cluster.cluster_arn,
            app_secret_arn=app_secret.secret_arn,
            table_arn=data.registry.table_arn,
            key=data.key,
            log_group=log_group,
        )
        acknowledge(
            role,
            "ARN tails only: registry indexes `/index/*` (GSI2 for the result CSV), "
            "`/rqa/models/*` and the log streams `:*` of this function's log group.",
            "AwsSolutions-IAM5",
        )
        function = lambda_.DockerImageFunction(
            self,
            "WebApi",
            function_name=naming.WEB_API_FUNCTION,
            code=lambda_.DockerImageCode.from_image_asset(
                str(REPO_ROOT),
                file=WEB_DOCKERFILE,
                platform=ecr_assets.Platform.LINUX_ARM64,
            ),
            architecture=lambda_.Architecture.ARM_64,
            role=role,
            timeout=Duration.seconds(WEB_API_TIMEOUT_S),
            memory_size=WEB_API_MEMORY_MB,
            reserved_concurrent_executions=ctx.web_reserved_concurrency,
            log_group=log_group,
            description="rqa web API (FastAPI + LWA, 11-web.md)",
            environment={
                "RQA_ENV": ctx.env,
                "RQA_REGION": ctx.region,
                "RQA_RUNTIME_PROFILE": "aws",
                "RQA_RUNTIME_ARN": agent.runtime_arn,
                "RQA_COGNITO_USER_POOL_ID": pool.user_pool_id,
                "RQA_COGNITO_CLIENT_ID": client.user_pool_client_id,
                "RQA_COGNITO_DOMAIN": data.cognito_domain or "",
                "RQA_REGISTRY_TABLE": data.registry.table_name,
                "RQA_AURORA_CLUSTER_ARN": data.cluster.cluster_arn,
                "RQA_AURORA_SECRET_ARN": app_secret.secret_arn,
                "RQA_AURORA_DATABASE": naming.AURORA_DATABASE,
                "RQA_LOG_LEVEL": "INFO",
            },
        )
        self.function = function
        self.function_url = function.add_function_url(
            auth_type=lambda_.FunctionUrlAuthType.AWS_IAM,
            invoke_mode=lambda_.InvokeMode.RESPONSE_STREAM,
        )
        return cloudfront.BehaviorOptions(
            origin=origins.FunctionUrlOrigin.with_origin_access_control(
                self.function_url, read_timeout=Duration.seconds(60)
            ),
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            compress=False,
            response_headers_policy=headers,
        )

    def _deploy_spa(self, ctx: Ctx, data: DataStack, spa_dist: Path) -> None:
        """SPA build (when it exists, so synth never needs Node) + `/config.json` (no-cache)."""
        bucket, pool, client = self.bucket, data.user_pool, data.spa_client
        if bucket is None or pool is None or client is None:  # pragma: no cover - see __init__
            raise ContextError("SPA deployment needs the bucket and Cognito")
        config = s3deploy.BucketDeployment(
            self,
            "SpaConfig",
            destination_bucket=bucket,
            sources=[
                s3deploy.Source.json_data(
                    CONFIG_FILE,
                    {
                        "region": ctx.region,
                        "userPoolId": pool.user_pool_id,
                        "clientId": client.user_pool_client_id,
                        "cognitoDomain": data.cognito_domain,
                    },
                )
            ],
            prune=False,
            cache_control=[s3deploy.CacheControl.no_cache()],
            distribution=self.distribution,
            distribution_paths=["/" + CONFIG_FILE],
        )
        if (spa_dist / "index.html").is_file():
            assets = s3deploy.BucketDeployment(
                self,
                "SpaAssets",
                destination_bucket=bucket,
                sources=[s3deploy.Source.asset(str(spa_dist), exclude=[CONFIG_FILE])],
                exclude=[CONFIG_FILE],
                prune=True,
                distribution=self.distribution,
                distribution_paths=["/*"],
            )
            config.node.add_dependency(assets)
        # The handler is a stack-level singleton (`Custom::CDKBucketDeployment...`), not a child.
        for child in self.node.children:
            if isinstance(child, Construct) and child.node.id.startswith(
                "Custom::CDKBucketDeployment"
            ):
                acknowledge(
                    child,
                    "BucketDeployment is CDK's own handler (13 5: internal role, excluded from the "
                    "IAM test); it copies the SPA build and /config.json into rqa-web-{account}.",
                    "AwsSolutions-IAM4",
                    "AwsSolutions-IAM5",
                    "AwsSolutions-L1",
                )
