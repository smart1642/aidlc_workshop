"""Guardrails G3 `rqa-ingest-guard` (07-parse-ingest-kb.md 17.3, 13-infra-security-ops.md 3.4, Q09).

The ingest load uses it, but the resource lives in RqaAgent (03-architecture.md, 13 3.4): only
the prompt attack filter, on input (the load sends clause texts as INPUT to ApplyGuardrail),
Standard tier. The Standard tier needs a cross-region guardrail profile: `DEFAULT_PROFILE`
(`apac.guardrail.v1:0`, TODO(확인 필요): the profile id offered in the Seoul region, H-148). A
published version is pinned for the Lambda.
"""

from __future__ import annotations

from aws_cdk import Stack
from aws_cdk import aws_bedrock as bedrock
from constructs import Construct

from rqa_cdk import naming

GUARDRAIL_NAME = naming.name("ingest", "guard")
DEFAULT_PROFILE = "apac.guardrail.v1:0"
BLOCKED = "rqa ingest guard: prompt attack detected"


def profile_arn(stack: Stack, profile: str) -> str:
    """The guardrail profile ARN of this account and region."""
    return stack.format_arn(service="bedrock", resource="guardrail-profile", resource_name=profile)


class IngestGuardrail(Construct):
    def __init__(self, scope: Construct, construct_id: str, *, profile: str = DEFAULT_PROFILE):
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        self.profile_arn = profile_arn(stack, profile)
        self.guardrail = bedrock.CfnGuardrail(
            self,
            "Guardrail",
            name=GUARDRAIL_NAME,
            description="rqa load Guardrails G3: prompt attack filter only (07 17.3)",
            blocked_input_messaging=BLOCKED,
            blocked_outputs_messaging=BLOCKED,
            content_policy_config=bedrock.CfnGuardrail.ContentPolicyConfigProperty(
                filters_config=[
                    bedrock.CfnGuardrail.ContentFilterConfigProperty(
                        type="PROMPT_ATTACK", input_strength="HIGH", output_strength="NONE"
                    )
                ],
                content_filters_tier_config=bedrock.CfnGuardrail.ContentFiltersTierConfigProperty(
                    tier_name="STANDARD"
                ),
            ),
            cross_region_config=bedrock.CfnGuardrail.GuardrailCrossRegionConfigProperty(
                guardrail_profile_arn=self.profile_arn
            ),
        )
        self.version = bedrock.CfnGuardrailVersion(
            self,
            "Version",
            guardrail_identifier=self.guardrail.attr_guardrail_id,
            description="rqa-ingest-guard pinned for rqa-guard-lambda",
        )
        self.guardrail_id = self.guardrail.attr_guardrail_id
        self.guardrail_arn = self.guardrail.attr_guardrail_arn
        self.version_number = self.version.attr_version

    def apply_arns(self) -> list[str]:
        """Resources of `bedrock:ApplyGuardrail`: the guardrail and its cross-region profile
        (TODO(확인 필요): whether the profile ARN of every destination region is needed, H-148)."""
        return [self.guardrail_arn, self.profile_arn]
