"""RqaAgent, phase 1 (13-infra-security-ops.md 3.4, 09-retrieval-agent.md 6 · 7 · 8, P06).

Runtime container image (agent/Dockerfile, arm64, built by cdk-assets at deploy) -> role
`rqa-qa-runtime` -> AgentCore Runtime `rqa_qa_runtime` (public network, JWT inbound with the
Cognito User Pool of RqaData and the SPA client, Authorization header passed to the code, idle /
max lifetime from context) -> SSM `/rqa/models/{node}` from config/models.yaml (D-100) and
`/rqa/infra/runtime_arn`. Cognito itself lives in RqaData (D-100). Phase 2: Q11 rerank, Q14
Guardrails G1 · G2 (feature `guardrails`) and Memory (feature `memory`) in
`constructs/guard_memory.py`, Q09 Guardrails G3 `rqa-ingest-guard` (feature `ingest_guard`, used
by RqaIngest), Q05 the Harness `rqa_collect_harness` of the collect AI assist (layer + feature
`harness`, off until a person deploys it once, H-42; RqaIngest reads `harness_arn`); gateway,
policy and tool Lambdas are added by Q13. Q17 adds the CI M2M client to the JWT inbound (Memory
skips it) and the rerank values to `/rqa/infra/*`.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Duration, Stack
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.constructs import guard_memory, roles
from rqa_cdk.constructs.harness import CollectHarness
from rqa_cdk.constructs.ingest_guard import IngestGuardrail
from rqa_cdk.models import (
    REPO_ROOT,
    harness_model,
    invoke_arns,
    rerank_model_arn,
    runtime_model_ids,
)
from rqa_cdk.nag import acknowledge
from rqa_cdk.stacks.data import DataStack
from rqa_common.models import ssm_parameter_values

AGENT_DOCKERFILE = "agent/Dockerfile"
AUTH_HEADER = "Authorization"


class AgentStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, ctx: Ctx, data: DataStack, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.ctx = ctx
        self.runtime: agentcore.Runtime | None = None
        self.runtime_arn: str | None = None
        self.harness_arn: str | None = None
        # Q09: Guardrails G3 used by the ingest load (RqaIngest `rqa-guard-lambda`)
        self.ingest_guard: IngestGuardrail | None = None
        if ctx.feature("ingest_guard"):
            self.ingest_guard = IngestGuardrail(self, "IngestGuard")
        if ctx.feature("ssm_models"):
            self._models()
        if ctx.feature("runtime"):
            self._runtime(ctx, data)
        if ctx.feature("harness"):
            self._harness(ctx)

    def _harness(self, ctx: Ctx) -> None:
        """Harness `rqa_collect_harness` + role `rqa-collect-runtime` (Q05, 06 14.4)."""
        model_id, max_tokens = harness_model()
        harness = CollectHarness(
            self,
            "CollectHarness",
            ctx=ctx,
            model_id=model_id,
            max_tokens=max_tokens,
            model_arns=invoke_arns(self, [model_id]),
        )
        acknowledge(
            harness.role,
            "X-Ray, the ECR Public token, the service bearer token and PutMetricData (namespace "
            "condition) take Resource * only; the other wildcards are ARN tails (the AWS managed "
            "browsers, runtime log groups, the harness workload identity, the foundation models a "
            "global inference profile routes to).",
            "AwsSolutions-IAM5",
        )
        self.harness_arn = harness.harness_arn

    def _models(self) -> None:
        """`/rqa/models/{node}` = the config/models.yaml value at every deploy (D-100)."""
        for name, value in ssm_parameter_values(REPO_ROOT / "config" / "models.yaml").items():
            ssm.StringParameter(
                self,
                "Model-" + name.rsplit("/", 1)[-1],
                parameter_name=name,
                string_value=value,
                description="rqa model setting from config/models.yaml (09 7, D-100)",
            )

    def _runtime(self, ctx: Ctx, data: DataStack) -> None:
        if data.cluster is None or data.kb is None:
            raise ContextError("feature runtime needs Aurora and the KB (layers aurora, kb)")
        if data.user_pool is None or data.spa_client is None:
            raise ContextError("feature runtime needs feature cognito (JWT inbound)")
        image = ecr_assets.DockerImageAsset(
            self,
            "RuntimeImage",
            directory=str(REPO_ROOT),
            file=AGENT_DOCKERFILE,
            platform=ecr_assets.Platform.LINUX_ARM64,
        )
        role = roles.qa_runtime_role(
            self,
            model_arns=invoke_arns(self, runtime_model_ids()),
            kb_arn=data.kb.kb_arn,
            cluster_arn=data.cluster.cluster_arn,
            logwriter_secret_arn=data.user_secrets["rqa_logwriter"].secret_arn,
            readonly_secret_arn=data.user_secrets["rqa_readonly"].secret_arn,
            key=data.key,
            repository_arn=image.repository.repository_arn,
        )
        rerank_env: dict[str, str] = {}
        if ctx.feature("rerank"):  # Q11: Rerank in the rerank region (D-130)
            rerank_arn = rerank_model_arn(self, ctx.rerank_region)
            roles.add_rerank(role, region=ctx.rerank_region, model_arn=rerank_arn)
            rerank_env = {
                "RQA_RERANK_REGION": ctx.rerank_region,
                "RQA_RERANK_MODEL_ARN": rerank_arn,
            }
            # Q17 (D-166): the eval job reranks its retrieval pass the same way (eval.ci_env)
            for var, value in rerank_env.items():
                ssm.StringParameter(
                    self,
                    "Param-" + var[len("RQA_") :].lower(),
                    parameter_name=naming.ssm_infra(var),
                    string_value=value,
                    description="rqa infra value (03-architecture.md 4.4)",
                )
        q14_env = self._guard_memory(ctx, data, role)
        acknowledge(
            role,
            "X-Ray, the ECR login token, Rerank (region condition) and PutMetricData (namespace "
            "condition) take Resource * "
            "only; the other wildcards are ARN tails (log groups `:*`, `/rqa/models/*`, the "
            "foundation models a global inference profile routes to).",
            "AwsSolutions-IAM5",
        )
        runtime = agentcore.Runtime(
            self,
            "QaRuntime",
            runtime_name=naming.RUNTIME_NAME,
            description="rqa Q&A agent (09-retrieval-agent.md)",
            agent_runtime_artifact=agentcore.AgentRuntimeArtifact.from_image_uri(image.image_uri),
            execution_role=role,
            network_configuration=agentcore.RuntimeNetworkConfiguration.using_public_network(),
            protocol_configuration=agentcore.ProtocolType.HTTP,
            # Q17: the eval job's M2M client too (Memory skips it, D-084 · D-168)
            authorizer_configuration=agentcore.RuntimeAuthorizerConfiguration.using_cognito(
                data.user_pool, [c for c in (data.spa_client, data.ci_client) if c is not None]
            ),
            request_header_configuration=agentcore.RequestHeaderConfiguration(
                allowlisted_headers=[AUTH_HEADER]
            ),
            lifecycle_configuration=agentcore.LifecycleConfiguration(
                idle_runtime_session_timeout=Duration.seconds(ctx.runtime_idle_seconds),
                max_lifetime=Duration.seconds(ctx.runtime_max_lifetime_seconds),
            ),
            environment_variables={
                "RQA_ENV": ctx.env,
                "RQA_RUNTIME_PROFILE": "aws",
                "RQA_REGION": ctx.region,
                "RQA_KB_ID": data.kb.kb_id,
                "RQA_AURORA_CLUSTER_ARN": data.cluster.cluster_arn,
                "RQA_AURORA_SECRET_ARN": data.user_secrets["rqa_logwriter"].secret_arn,
                "RQA_AURORA_READONLY_SECRET_ARN": data.user_secrets["rqa_readonly"].secret_arn,
                "RQA_AURORA_DATABASE": naming.AURORA_DATABASE,
                "RQA_LOG_LEVEL": "INFO",
                **rerank_env,
                **q14_env,
            },
        )
        self.runtime = runtime
        self.runtime_arn = runtime.agent_runtime_arn
        ssm.StringParameter(
            self,
            "Param-runtime_arn",
            parameter_name=naming.ssm_infra("RQA_RUNTIME_ARN"),
            string_value=runtime.agent_runtime_arn,
            description="rqa infra value (03-architecture.md 4.4)",
        )

    def _guard_memory(self, ctx: Ctx, data: DataStack, role: Any) -> dict[str, str]:
        """Q14: Guardrails G1 · G2 and Memory with the Runtime permissions and variables."""
        env: dict[str, str] = {}
        if ctx.feature("guardrails"):
            g1 = guard_memory.input_guard(self, ctx.guardrail_profile)
            g2 = guard_memory.output_guard(self, ctx.guardrail_profile)
            guard_memory.add_apply_guardrail(self, role, [g1, g2], ctx.guardrail_profile)
            env.update(
                {
                    "RQA_GUARDRAIL_INPUT_ID": g1.guard_id,
                    "RQA_GUARDRAIL_INPUT_VERSION": g1.guard_version,
                    "RQA_GUARDRAIL_OUTPUT_ID": g2.guard_id,
                    "RQA_GUARDRAIL_OUTPUT_VERSION": g2.guard_version,
                }
            )
        if ctx.feature("memory"):
            if data.spa_client is None:  # pragma: no cover - checked by _runtime first
                raise ContextError("feature memory needs feature cognito (SPA client)")
            mem = guard_memory.memory(self, ctx.memory_expiry_days)
            guard_memory.grant_memory(mem, role)
            env.update(
                {
                    "RQA_MEMORY_ID": mem.memory_id,
                    # Memory only for the SPA client; M2M and evaluation clients skip it (D-084)
                    "RQA_MEMORY_CLIENT_IDS": data.spa_client.user_pool_client_id,
                }
            )
        return env
