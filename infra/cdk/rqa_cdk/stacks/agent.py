"""RqaAgent, phase 1 (13-infra-security-ops.md 3.4, 09-retrieval-agent.md 6 · 7 · 8, P06).

Runtime container image (agent/Dockerfile, arm64, built by cdk-assets at deploy) -> role
`rqa-qa-runtime` -> AgentCore Runtime `rqa_qa_runtime` (public network, JWT inbound with the
Cognito User Pool of RqaData and the SPA client, Authorization header passed to the code, idle /
max lifetime from context) -> SSM `/rqa/models/{node}` from config/models.yaml (D-100) and
`/rqa/infra/runtime_arn`. Cognito itself lives in RqaData (D-100).

Phase 2 (Q13, 09-retrieval-agent.md 3.5 · 10, 13 3.4): feature `tool_lambdas` -> `rqa-tools-search`
· `rqa-tools-graph` (zip build/lambda/tools, role `rqa-tool-lambda`: KB, readonly Data API,
registry reads, `kg/presence.json`, Rerank); `gateway` -> `rqa-gw` (MCP, Cognito JWT inbound
with the SPA client = the same token, semantic tool search off D-103, two Lambda targets named
after the Lambdas, tool schemas from tools/gateway_tools.json) and the Runtime then calls tools
through it (`RQA_GATEWAY_URL`; no KB, readonly secret or Rerank on its role, D-079); `policy` ->
the policy engine with Cedar P1~P5 (rqa_cdk/cedar.py), mode ENFORCE.
Q11 rerank (on the tool Lambdas behind the Gateway), Q14 Guardrails G1 · G2 (feature
`guardrails`) and Memory (feature `memory`) in `constructs/guard_memory.py`, Q09 Guardrails G3
`rqa-ingest-guard` (feature `ingest_guard`, used by RqaIngest), Q05 the Harness
`rqa_collect_harness` of the collect AI assist (layer + feature `harness`, off until a person
deploys it once, H-42; RqaIngest reads `harness_arn`). Q17: the CI M2M client `rqa-ci-m2m` is
allowed by the Runtime and the Gateway (Cedar P2; Memory skips it) and the rerank values go to
`/rqa/infra/*` for the eval job.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from rqa_cdk import cedar, naming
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
TOOLS_BUNDLE = REPO_ROOT / "build" / "lambda" / "tools"
TOOL_TARGETS = ("rqa-tools-search", "rqa-tools-graph")  # = Lambda names = Gateway target names
TOOL_MEMORY_MB = 512
TOOL_TIMEOUT_S = (
    20  # KB 5 + SQL 5 + rerank 2 + Aurora resume; the client waits agent.tool_timeout_s
)
GATEWAY_NAME = naming.name("gw")
POLICY_ENGINE_NAME = "rqa_gw_policies"  # TODO(확인 필요, H-42): AgentCore name rules
AGENTCORE_PRINCIPAL = "bedrock-agentcore.amazonaws.com"
_SCHEMA_KEYS = ("type", "description", "items", "properties", "required")


def check_tools_bundle(path: Path) -> Path:
    if not (path / "tools" / "search" / "handler.py").is_file():
        raise ContextError(
            "tools Lambda bundle missing in " + str(path) + ": run `make build-lambdas`"
        )
    return path


def schema_definition(schema: Mapping[str, Any]) -> dict[str, Any]:
    """A JSON Schema reduced to what a Gateway tool schema holds (type · description · items ·
    properties · required). Enums, bounds and patterns stay in the tool's own check (3.5)."""
    out: dict[str, Any] = {}
    for key in _SCHEMA_KEYS:
        if key not in schema:
            continue
        value = schema[key]
        if key == "type" and isinstance(value, list):
            value = next((v for v in value if v != "null"), "string")
        elif key == "items":
            value = schema_definition(value)
        elif key == "properties":
            value = {k: schema_definition(v) for k, v in value.items()}
        out[key] = value
    if "type" not in out:  # an enum-only property: the type of its values
        values = schema.get("enum") or [""]
        kinds = {type(v) for v in values}
        out["type"] = "boolean" if kinds == {bool} else "integer" if kinds == {int} else "string"
    return out


def gateway_url(gateway: agentcore.Gateway) -> str:
    url = gateway.gateway_url
    if not url:  # pragma: no cover - the L2 always has the GetAtt token
        raise ContextError("the Gateway has no URL attribute")
    return url


def _definition(schema: Mapping[str, Any]) -> agentcore.SchemaDefinition:
    reduced = schema_definition(schema)
    return agentcore.SchemaDefinition(
        type=getattr(agentcore.SchemaDefinitionType, str(reduced["type"]).upper()),
        description=reduced.get("description"),
        items=_definition(schema["items"]) if "items" in reduced else None,
        properties=(
            {k: _definition(v) for k, v in schema["properties"].items()}
            if "properties" in reduced
            else None
        ),
        required=reduced.get("required"),
    )


def tool_definitions(target: str) -> list[agentcore.ToolDefinition]:
    """The Gateway tool schema of one target, from tools/gateway_tools.json (file order)."""
    import json

    data = json.loads(cedar.TOOLS_FILE.read_text(encoding="utf-8"))
    return [
        agentcore.ToolDefinition(
            name=t["name"], description=t["description"], input_schema=_definition(t["inputSchema"])
        )
        for t in data["tools"]
        if t["target"] == target
    ]


class AgentStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, ctx: Ctx, data: DataStack, **kwargs: Any
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.ctx = ctx
        self.runtime: agentcore.Runtime | None = None
        self.runtime_arn: str | None = None
        self.harness_arn: str | None = None
        self.tool_functions: dict[str, lambda_.Function] = {}
        self.tool_role: iam.Role | None = None
        self.gateway: agentcore.Gateway | None = None
        self.policy_engine: agentcore.PolicyEngine | None = None
        # Q09: Guardrails G3 used by the ingest load (RqaIngest `rqa-guard-lambda`)
        self.ingest_guard: IngestGuardrail | None = None
        if ctx.feature("ingest_guard"):
            self.ingest_guard = IngestGuardrail(self, "IngestGuard")
        if ctx.feature("ssm_models"):
            self._models()
        if ctx.feature("tool_lambdas"):
            self._tool_lambdas(ctx, data)
        if ctx.feature("policy"):
            self.policy_engine = agentcore.PolicyEngine(
                self,
                "PolicyEngine",
                policy_engine_name=POLICY_ENGINE_NAME,
                description="Cedar P1~P5 of rqa-gw (09-retrieval-agent.md 10)",
            )
        if ctx.feature("gateway"):
            self._gateway(ctx, data)
        if ctx.feature("policy"):
            self._policies(data)
        if ctx.feature("runtime"):
            self._runtime(ctx, data)
        if ctx.feature("rerank"):
            self._rerank_infra(ctx)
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

    def _tool_lambdas(self, ctx: Ctx, data: DataStack) -> None:
        """`rqa-tools-search` · `rqa-tools-graph` on one role and one zip (13 3.4, 5.1)."""
        if data.cluster is None or data.kb is None:
            raise ContextError("feature tool_lambdas needs Aurora and the KB (layers aurora, kb)")
        removal = RemovalPolicy.RETAIN if ctx.prodlike else RemovalPolicy.DESTROY
        groups = {
            t: logs.LogGroup(
                self,
                "Logs-" + t,
                log_group_name="/aws/lambda/" + t,
                retention=ctx.log_retention,
                removal_policy=removal,
            )
            for t in TOOL_TARGETS
        }
        role = roles.tool_lambda_role(
            self,
            kb_arn=data.kb.kb_arn,
            cluster_arn=data.cluster.cluster_arn,
            readonly_secret_arn=data.user_secrets["rqa_readonly"].secret_arn,
            bucket=data.bucket,
            table_arn=data.registry.table_arn,
            key=data.key,
            log_groups=list(groups.values()),
        )
        env = {
            "RQA_ENV": ctx.env,
            "RQA_RUNTIME_PROFILE": "aws",
            "RQA_REGION": ctx.region,
            "RQA_KB_ID": data.kb.kb_id,
            "RQA_DATA_BUCKET": data.bucket.bucket_name,
            "RQA_REGISTRY_TABLE": data.registry.table_name,
            "RQA_AURORA_CLUSTER_ARN": data.cluster.cluster_arn,
            "RQA_AURORA_READONLY_SECRET_ARN": data.user_secrets["rqa_readonly"].secret_arn,
            "RQA_AURORA_DATABASE": naming.AURORA_DATABASE,
            "RQA_LOG_LEVEL": "INFO",
        }
        if ctx.feature("rerank"):  # Q11 moves with the search tool (D-130 ②)
            rerank_arn = rerank_model_arn(self, ctx.rerank_region)
            roles.add_rerank(role, region=ctx.rerank_region, model_arn=rerank_arn)
            env |= {"RQA_RERANK_REGION": ctx.rerank_region, "RQA_RERANK_MODEL_ARN": rerank_arn}
        acknowledge(
            role,
            "Rerank takes Resource * only (region condition); the other wildcards are the log "
            "groups' `:*` streams.",
            "AwsSolutions-IAM5",
        )
        code = lambda_.Code.from_asset(str(check_tools_bundle(TOOLS_BUNDLE)))
        for target in TOOL_TARGETS:
            kind = target.rsplit("-", 1)[-1]
            fn = lambda_.Function(
                self,
                "Tool-" + kind,
                function_name=target,
                runtime=lambda_.Runtime.PYTHON_3_12,
                architecture=lambda_.Architecture.ARM_64,
                handler="tools." + kind + ".handler.handler",
                code=code,
                role=role,
                memory_size=TOOL_MEMORY_MB,
                timeout=Duration.seconds(TOOL_TIMEOUT_S),
                log_group=groups[target],
                environment=env,
                description="rqa " + kind + " tools behind rqa-gw (09-retrieval-agent.md 3.5)",
            )
            acknowledge(
                fn,
                "Python 3.12 is the pinned Lambda runtime of the stack (03-architecture.md 2.1).",
                "AwsSolutions-L1",
            )
            self.tool_functions[target] = fn
        self.tool_role = role

    def _gateway(self, ctx: Ctx, data: DataStack) -> None:
        """`rqa-gw`: MCP, the SPA client's JWT (the user's own token), no semantic search."""
        if data.user_pool is None or data.spa_client is None:
            raise ContextError("feature gateway needs feature cognito (JWT inbound)")
        engine = (
            agentcore.GatewayPolicyEngineConfig(
                policy_engine=self.policy_engine, mode=agentcore.PolicyEngineMode.ENFORCE
            )
            if self.policy_engine is not None
            else None
        )
        gateway = agentcore.Gateway(
            self,
            "Gateway",
            gateway_name=GATEWAY_NAME,
            description="rqa read tools (09-retrieval-agent.md 10)",
            protocol_configuration=agentcore.GatewayProtocol.mcp(),
            authorizer_configuration=agentcore.GatewayAuthorizer.using_cognito(
                user_pool=data.user_pool, allowed_clients=self._jwt_clients(data)
            ),
            policy_engine_configuration=engine,
        )
        for target, fn in self.tool_functions.items():
            gateway.add_lambda_target(
                "Target-" + target.rsplit("-", 1)[-1],
                gateway_target_name=target,
                lambda_function=fn,
                tool_schema=agentcore.ToolSchema.from_inline(tool_definitions(target)),
                description=target + " tools",
            )
            fn.add_permission(
                "GatewayInvoke",
                principal=iam.ServicePrincipal(AGENTCORE_PRINCIPAL),
                source_arn=gateway.gateway_arn,
            )
        role_construct = gateway.node.try_find_child("ServiceRole")
        acknowledge(
            role_construct if isinstance(role_construct, Construct) else gateway,
            "The Gateway L2 grants lambda:InvokeFunction on the two tool functions and their "
            "versions (`<function arn>:*`); no other resource.",
            "AwsSolutions-IAM5",
        )
        self.gateway = gateway
        ssm.StringParameter(
            self,
            "Param-gateway_url",
            parameter_name=naming.ssm_infra("RQA_GATEWAY_URL"),
            string_value=gateway_url(gateway),
            description="rqa infra value (03-architecture.md 4.4)",
        )

    @staticmethod
    def _jwt_clients(data: DataStack) -> list[cognito.IUserPoolClient]:
        """The SPA client, plus the eval job's M2M client `rqa-ci-m2m` when feature oidc_ci made
        it (Q17, D-168): `run_qa --target runtime` calls the Runtime with the M2M token and the
        Runtime calls the Gateway with that same token (`Wiring.for_token`)."""
        return [c for c in (data.spa_client, data.ci_client) if c is not None]

    def _rerank_infra(self, ctx: Ctx) -> None:
        """Q17 (D-166): the eval job reranks its in-process retrieval pass the same way as the
        tools (eval.ci_env reads these), wherever the tools run (Runtime or tool Lambdas)."""
        values = {
            "RQA_RERANK_REGION": ctx.rerank_region,
            "RQA_RERANK_MODEL_ARN": rerank_model_arn(self, ctx.rerank_region),
        }
        for var, value in values.items():
            ssm.StringParameter(
                self,
                "Param-" + var[len("RQA_") :].lower(),
                parameter_name=naming.ssm_infra(var),
                string_value=value,
                description="rqa infra value (03-architecture.md 4.4)",
            )

    def _policies(self, data: DataStack) -> None:
        if self.policy_engine is None or self.gateway is None:
            raise ContextError("feature policy needs feature gateway")
        # Q17: P2 permits the eval M2M client (and P5 lets it through) when it exists
        machine = [data.ci_client.user_pool_client_id] if data.ci_client is not None else []
        for key, statement in cedar.policies(self.gateway.gateway_arn, machine).items():
            agentcore.Policy(
                self,
                "Policy-" + key,
                policy_engine=self.policy_engine,
                policy_name="rqa_gw_" + key.lower(),
                statement=agentcore.PolicyStatement.from_cedar(statement),
                validation_mode=agentcore.PolicyValidationMode.FAIL_ON_ANY_FINDINGS,
                description="Cedar " + key + " (09-retrieval-agent.md 10)",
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
        via_gateway = self.gateway is not None  # Q13: tools behind rqa-gw (D-079)
        role = roles.qa_runtime_role(
            self,
            model_arns=invoke_arns(self, runtime_model_ids()),
            kb_arn=None if via_gateway else data.kb.kb_arn,
            cluster_arn=data.cluster.cluster_arn,
            logwriter_secret_arn=data.user_secrets["rqa_logwriter"].secret_arn,
            readonly_secret_arn=None
            if via_gateway
            else data.user_secrets["rqa_readonly"].secret_arn,
            key=data.key,
            repository_arn=image.repository.repository_arn,
        )
        tool_env: dict[str, str] = {
            "RQA_KB_ID": data.kb.kb_id,
            "RQA_AURORA_READONLY_SECRET_ARN": data.user_secrets["rqa_readonly"].secret_arn,
        }
        if self.gateway is not None:
            tool_env = {"RQA_GATEWAY_URL": gateway_url(self.gateway)}
        elif ctx.feature("rerank"):  # Q11: Rerank in the rerank region (D-130)
            rerank_arn = rerank_model_arn(self, ctx.rerank_region)
            roles.add_rerank(role, region=ctx.rerank_region, model_arn=rerank_arn)
            tool_env |= {
                "RQA_RERANK_REGION": ctx.rerank_region,
                "RQA_RERANK_MODEL_ARN": rerank_arn,
            }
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
                data.user_pool, self._jwt_clients(data)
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
                "RQA_AURORA_CLUSTER_ARN": data.cluster.cluster_arn,
                "RQA_AURORA_SECRET_ARN": data.user_secrets["rqa_logwriter"].secret_arn,
                "RQA_AURORA_DATABASE": naming.AURORA_DATABASE,
                "RQA_LOG_LEVEL": "INFO",
                **tool_env,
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
