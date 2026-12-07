"""Harness `rqa_collect_harness` (Q05, 06-collect-dates.md 14.4, 13-infra-security-ops.md 3.4).

The collect state machine asks it (`invokeHarness`, Request Response) to find the body address of
a document the rules could not fetch. It answers with candidates only (JSON); the download Lambda
checks and fetches them. Values:

- model: the top-level `harness` entry of config/models.yaml (D-100: model IDs live there only);
- system prompt: ingest/collect/prompts/harness.md, checked against versions.lock (`harness@n`);
- one tool, the AWS managed AgentCore Browser (`agentcore_browser`, name `browser`), and
  `allowedTools: ["@browser"]` so no built-in tool (shell, files, web_fetch) is offered;
- limits from context: `harness_timeout_seconds` (<= 900, the invokeHarness Task stops at 15
  minutes) and `harness_max_iterations`; public network (no VPC), no memory, no inbound JWT (only
  IAM callers: the state machine role).

Shapes follow the CloudFormation reference of AWS::BedrockAgentCore::Harness (CDK 2.278.0 L1).
TODO(확인 필요): a deploy in Seoul has not been tried — harness availability in the region, the
global inference profile as model ID and the managed browser ARN pattern are checked by a person
(H-42 · H-171). If it does not deploy, turn feature harness off (received judgement C8).
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Sequence
from typing import Any

from aws_cdk import aws_bedrockagentcore as agentcore
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import ContextError, Ctx
from rqa_cdk.constructs import roles
from rqa_cdk.models import REPO_ROOT

PROMPTS_INIT = REPO_ROOT / "ingest" / "collect" / "prompts" / "__init__.py"
PROMPT_NAME = "harness"
BROWSER_TOOL = "browser"
TOOL_TYPE_BROWSER = "agentcore_browser"


def system_prompt() -> tuple[str, str]:
    """(text, version) of prompts/harness.md through the collect prompt loader (versions.lock).

    The loader is read from its file: the CDK app runs from infra/cdk without the `ingest` package
    on the path, and the loader imports rqa_common only."""
    spec = importlib.util.spec_from_file_location("rqa_collect_prompts", PROMPTS_INIT)
    if spec is None or spec.loader is None:
        raise ContextError("cannot load " + str(PROMPTS_INIT))
    module: Any = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up
    spec.loader.exec_module(module)
    try:
        prompt = module.load_from(PROMPTS_INIT.parent, PROMPT_NAME)
    except Exception as e:  # rqa_common ConfigError: a changed file without a new version
        raise ContextError("collect prompt harness.md: " + str(e)) from None
    return str(prompt.text), str(prompt.version)


class CollectHarness(Construct):
    """Role `rqa-collect-runtime` + `AWS::BedrockAgentCore::Harness` `rqa_collect_harness`."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        ctx: Ctx,
        model_id: str,
        max_tokens: int,
        model_arns: Sequence[str],
    ) -> None:
        super().__init__(scope, construct_id)
        text, version = system_prompt()
        self.role = roles.collect_runtime_role(
            self, model_arns=model_arns, harness_name=naming.HARNESS_NAME
        )
        self.prompt_version = version
        self.harness = agentcore.CfnHarness(
            self,
            "Harness",
            harness_name=naming.HARNESS_NAME,
            execution_role_arn=self.role.role_arn,
            model=agentcore.CfnHarness.HarnessModelConfigurationProperty(
                bedrock_model_config=agentcore.CfnHarness.HarnessBedrockModelConfigProperty(
                    model_id=model_id
                )
            ),
            system_prompt=[agentcore.CfnHarness.HarnessSystemContentBlockProperty(text=text)],
            tools=[
                agentcore.CfnHarness.HarnessToolProperty(type=TOOL_TYPE_BROWSER, name=BROWSER_TOOL)
            ],
            allowed_tools=["@" + BROWSER_TOOL],
            timeout_seconds=ctx.harness_timeout_seconds,
            max_iterations=ctx.harness_max_iterations,
            max_tokens=max_tokens,
        )
        self.harness.node.add_dependency(self.role)  # the policy exists before the Harness
        self.harness_arn = self.harness.attr_arn
