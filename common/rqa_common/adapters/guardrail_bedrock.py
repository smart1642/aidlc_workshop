"""`Guardrail` port on Bedrock `ApplyGuardrail` (09-retrieval-agent.md 11.1, Q14, D-142).

- Guardrails G1 `rqa-input-guard` (source INPUT) and G2 `rqa-output-guard` (source OUTPUT). The
  identifiers and versions come from `RQA_GUARDRAIL_{INPUT,OUTPUT}_{ID,VERSION}` (CDK fills them,
  03-architecture.md 4.3). No identifier in code.
- G2 sends three content blocks: the grounding source (cited clause texts), the query and the
  answer (`guard_content`), the shape of contextual grounding checks.
- The answer is reduced to `GuardResult`: masking (`ANONYMIZED`) and the grounding / relevance
  scores never count as a block; the agent compares the scores with `guardrails.grounding_min`
  (record first, block later, 09 11.1).
- No retries in the client (`max_attempts = 1`); the read timeout is `guardrails.timeout_s`.
  AWS errors become rqa errors (`from_boto`). The response shape is checked at the first deploy
  (HANDOFF H-135).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Optional

from rqa_common.config import settings
from rqa_common.errors import InvalidError, from_boto
from rqa_common.ports import GUARDS, GuardResult

INTERVENED = "GUARDRAIL_INTERVENED"
# Assessment actions that block (DETECTED / NONE / ANONYMIZED do not).
BLOCK_ACTIONS = ("BLOCKED",)


def guard_request(
    guard: str,
    text: str,
    *,
    identifier: str,
    version: str,
    grounding_source: Optional[str] = None,
    query: Optional[str] = None,
) -> dict[str, Any]:
    """The `bedrock-runtime` ApplyGuardrail request of one check."""
    if guard not in GUARDS:
        raise InvalidError("guard must be input or output", hint=guard)
    content: list[dict[str, Any]] = []
    if guard == "output" and grounding_source:
        content.append({"text": {"text": grounding_source, "qualifiers": ["grounding_source"]}})
    if guard == "output" and query:
        content.append({"text": {"text": query, "qualifiers": ["query"]}})
    block: dict[str, Any] = {"text": text}
    if guard == "output" and (grounding_source or query):
        block["qualifiers"] = ["guard_content"]
    content.append({"text": block})
    return {
        "guardrailIdentifier": identifier,
        "guardrailVersion": version,
        "source": "INPUT" if guard == "input" else "OUTPUT",
        "content": content,
        "outputScope": "INTERVENTIONS",
    }


def _blocked(items: Any, kind: str, out: list[str]) -> None:
    for item in items or []:
        if isinstance(item, Mapping) and item.get("action") in BLOCK_ACTIONS and kind not in out:
            out.append(kind)


def parse_response(response: Mapping[str, Any], text: str) -> GuardResult:
    """ApplyGuardrail response -> GuardResult (unknown parts are ignored)."""
    blocked: list[str] = []
    grounding: Optional[float] = None
    relevance: Optional[float] = None
    for a in response.get("assessments") or []:
        content = (a.get("contentPolicy") or {}).get("filters") or []
        attack = [f for f in content if f.get("type") == "PROMPT_ATTACK"]
        _blocked(attack, "prompt_attack", blocked)
        _blocked([f for f in content if f.get("type") != "PROMPT_ATTACK"], "content", blocked)
        _blocked((a.get("topicPolicy") or {}).get("topics"), "topic", blocked)
        words = a.get("wordPolicy") or {}
        _blocked(
            list(words.get("customWords") or []) + list(words.get("managedWordLists") or []),
            "word",
            blocked,
        )
        pii = a.get("sensitiveInformationPolicy") or {}
        _blocked(
            list(pii.get("piiEntities") or []) + list(pii.get("regexes") or []), "pii", blocked
        )
        for f in (a.get("contextualGroundingPolicy") or {}).get("filters") or []:
            score = f.get("score")
            if score is None:
                continue
            if f.get("type") == "GROUNDING":
                grounding = float(score)
            elif f.get("type") == "RELEVANCE":
                relevance = float(score)
    intervened = response.get("action") == INTERVENED
    masked: Optional[str] = None
    outputs = [o.get("text") for o in response.get("outputs") or [] if o.get("text") is not None]
    if intervened and not blocked and outputs and outputs[0] != text:
        masked = str(outputs[0])
    return GuardResult(
        intervened=intervened,
        blocked_by=tuple(blocked),
        masked_text=masked,
        grounding=grounding,
        relevance=relevance,
    )


class BedrockGuardrail:
    """Built by `runtime("aws")`; identifiers and client are needed only on `apply`."""

    def __init__(
        self,
        guards: Optional[Mapping[str, tuple[str, str]]] = None,
        region: Optional[str] = None,
        client: Any = None,
    ) -> None:
        self._guards = dict(guards) if guards else None
        self.region = region
        self._client = client

    def _get_client(self) -> Any:
        if self._client is None:  # pragma: no cover - boto3
            import boto3
            from botocore.config import Config

            from rqa_common.config import thresholds

            config = Config(
                retries={"max_attempts": 1, "mode": "standard"},
                read_timeout=max(1, int(thresholds().get_float("guardrails.timeout_s"))),
                connect_timeout=2,
            )
            self._client = boto3.client(
                "bedrock-runtime", region_name=self.region or settings().region, config=config
            )
        return self._client

    def _guard(self, guard: str) -> tuple[str, str]:
        if self._guards is not None:
            if guard not in self._guards:
                raise InvalidError("guard must be input or output", hint=guard)
            return self._guards[guard]
        s = settings()
        if guard == "input":
            return s.guardrail_input_id, s.guardrail_input_version  # ConfigError when unset
        if guard == "output":
            return s.guardrail_output_id, s.guardrail_output_version
        raise InvalidError("guard must be input or output", hint=guard)

    def apply(
        self,
        guard: str,
        text: str,
        *,
        grounding_source: Optional[str] = None,
        query: Optional[str] = None,
    ) -> GuardResult:
        identifier, version = self._guard(guard)
        request = guard_request(
            guard,
            text,
            identifier=identifier,
            version=version,
            grounding_source=grounding_source,
            query=query,
        )
        try:
            response = self._get_client().apply_guardrail(**request)
        except Exception as e:
            raise from_boto(e) from e
        return parse_response(response, text)
