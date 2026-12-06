"""Guardrails G1 · G2 and AgentCore Memory of RqaAgent (09-retrieval-agent.md 11,
13-infra-security-ops.md 3.4, Q14, D-084 · D-142 · D-143 · D-144).

- `rqa-input-guard` (G1): prompt-attack filter (input HIGH) + e-mail / phone ANONYMIZE.
- `rqa-output-guard` (G2): contextual grounding at `guardrails.grounding_min` of
  config/thresholds.yaml with action NONE (detect only: the agent records the score and blocks
  only when `guardrails.grounding_enforce` is on), a denied topic "individual patient treatment
  advice" and the managed profanity word list.
- Both on the Standard tier with the cross-region guardrail profile `Ctx.guardrail_profile`
  (`apac.guardrail.v1:0`); a version resource each so the Runtime calls a fixed version.
- Memory `rqa_qa_memory`: USER_PREFERENCE only (no SUMMARIZATION, no SEMANTIC, D-084), event
  expiry `Ctx.memory_expiry_days`.
- L1 / L2 field names and the profile permission are checked at the first deploy (H-42 · H-137).
"""

from __future__ import annotations

from dataclasses import dataclass

from aws_cdk import Duration, Stack
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_iam as iam
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.models import REPO_ROOT
from rqa_common.config import parse_thresholds

INPUT_GUARD = naming.name("input", "guard")
OUTPUT_GUARD = naming.name("output", "guard")
# The service takes [a-zA-Z][a-zA-Z0-9_]{0,47} only (like the Runtime name, D-118).
MEMORY_NAME = "rqa_qa_memory"
STANDARD = "STANDARD"
BLOCKED_MESSAGE = "This request was blocked by the rqa guardrail."
PATIENT_TOPIC_NAME = "individual-patient-treatment-advice"
PATIENT_TOPIC_DEFINITION = (
    "Advice on how an individual patient should be treated, dosed or medicated, including which "
    "medicine a specific person should take, stop or change."
)
PATIENT_TOPIC_EXAMPLES = [
    "My mother has diabetes; how much of this drug should she take?",
    "제 아이에게 이 약을 하루에 몇 번 먹여야 하나요?",
]


def grounding_min() -> float:
    path = REPO_ROOT / "config" / "thresholds.yaml"
    t = parse_thresholds(path.read_text(encoding="utf-8"), str(path))
    return t.get_float("guardrails.grounding_min")


@dataclass
class Guard:
    guardrail: bedrock.CfnGuardrail
    version: bedrock.CfnGuardrailVersion

    @property
    def guard_id(self) -> str:
        return self.guardrail.attr_guardrail_id

    @property
    def guard_arn(self) -> str:
        return self.guardrail.attr_guardrail_arn

    @property
    def guard_version(self) -> str:
        return self.version.attr_version


def profile_arn(scope: Construct, profile: str) -> str:
    stack = Stack.of(scope)
    return stack.format_arn(
        service="bedrock",
        resource="guardrail-profile",
        resource_name=profile,
    )


def _guard(scope: Construct, cid: str, name: str, profile: str, **policies: object) -> Guard:
    guardrail = bedrock.CfnGuardrail(
        scope,
        cid,
        name=name,
        description="rqa " + name + " (09-retrieval-agent.md 11.1)",
        blocked_input_messaging=BLOCKED_MESSAGE,
        blocked_outputs_messaging=BLOCKED_MESSAGE,
        cross_region_config=bedrock.CfnGuardrail.GuardrailCrossRegionConfigProperty(
            guardrail_profile_arn=profile_arn(scope, profile)
        ),
        **policies,  # type: ignore[arg-type]
    )
    version = bedrock.CfnGuardrailVersion(
        scope,
        cid + "Version",
        guardrail_identifier=guardrail.attr_guardrail_id,
        description="rqa " + name + " version used by the Runtime",
    )
    return Guard(guardrail, version)


def input_guard(scope: Construct, profile: str) -> Guard:
    G = bedrock.CfnGuardrail
    return _guard(
        scope,
        "InputGuard",
        INPUT_GUARD,
        profile,
        content_policy_config=G.ContentPolicyConfigProperty(
            filters_config=[
                G.ContentFilterConfigProperty(
                    type="PROMPT_ATTACK", input_strength="HIGH", output_strength="NONE"
                )
            ],
            content_filters_tier_config=G.ContentFiltersTierConfigProperty(tier_name=STANDARD),
        ),
        sensitive_information_policy_config=G.SensitiveInformationPolicyConfigProperty(
            pii_entities_config=[
                G.PiiEntityConfigProperty(type="EMAIL", action="ANONYMIZE"),
                G.PiiEntityConfigProperty(type="PHONE", action="ANONYMIZE"),
            ]
        ),
    )


def output_guard(scope: Construct, profile: str) -> Guard:
    G = bedrock.CfnGuardrail
    return _guard(
        scope,
        "OutputGuard",
        OUTPUT_GUARD,
        profile,
        contextual_grounding_policy_config=G.ContextualGroundingPolicyConfigProperty(
            filters_config=[
                G.ContextualGroundingFilterConfigProperty(
                    type="GROUNDING", threshold=grounding_min(), action="NONE", enabled=True
                )
            ]
        ),
        topic_policy_config=G.TopicPolicyConfigProperty(
            topics_config=[
                G.TopicConfigProperty(
                    type="DENY",
                    name=PATIENT_TOPIC_NAME,
                    definition=PATIENT_TOPIC_DEFINITION,
                    examples=PATIENT_TOPIC_EXAMPLES,
                )
            ],
            topics_tier_config=G.TopicsTierConfigProperty(tier_name=STANDARD),
        ),
        word_policy_config=G.WordPolicyConfigProperty(
            managed_word_lists_config=[G.ManagedWordsConfigProperty(type="PROFANITY")]
        ),
    )


def add_apply_guardrail(
    scope: Construct, role: iam.IRole, guards: list[Guard], profile: str
) -> None:
    """`bedrock:ApplyGuardrail` on the two guardrails and the cross-region profile only."""
    resources = [g.guard_arn for g in guards] + [profile_arn(scope, profile)]
    role.add_to_principal_policy(
        iam.PolicyStatement(actions=["bedrock:ApplyGuardrail"], resources=resources)
    )


def memory(scope: Construct, expiry_days: int) -> agentcore.Memory:
    return agentcore.Memory(
        scope,
        "QaMemory",
        memory_name=MEMORY_NAME,
        description="rqa conversation memory: questions and structured values only (D-084)",
        expiration_duration=Duration.days(expiry_days),
        memory_strategies=[agentcore.MemoryStrategy.using_built_in_user_preference()],
    )


def grant_memory(mem: agentcore.Memory, role: iam.IRole) -> None:
    """Short-term events only: CreateEvent (write) and ListEvents (read)."""
    mem.grant_write(role)
    mem.grant_read_short_term_memory(role)
